from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

from core.models import AgentConfig, Language, RunResult, RunStatus

# Maps Language → (command template, test binary to check)
# {test_file} is replaced with the actual test file path
# {output_dir} is replaced with the generated output directory
RUNNER_CONFIG: dict[Language, dict] = {
    # ── Web / scripting ──────────────────────────────────────────────────────
    Language.PYTHON: {
        "cmd": "pytest {test_file} -v",
        "binary": "pytest",
    },
    Language.JAVASCRIPT: {
        "cmd": "npx jest {test_file} --no-coverage",
        "binary": "node",
    },
    Language.TYPESCRIPT: {
        "cmd": "npx jest {test_file} --no-coverage",
        "binary": "node",
    },
    Language.NODEJS: {
        # Server-side JS — AI also generates package.json
        "cmd": "npx jest {test_file} --no-coverage",
        "binary": "node",
    },
    Language.RUBY: {
        # RSpec — run from repo root; AI generates Gemfile if needed
        "cmd": "bundle exec rspec {test_file} --format documentation --no-color",
        "binary": "ruby",
    },
    Language.PHP: {
        # PHPUnit — AI generates composer.json with phpunit dependency
        "cmd": "php {output_dir}/vendor/bin/phpunit {test_file} --colors=never",
        "binary": "php",
    },
    # ── Systems / compiled ───────────────────────────────────────────────────
    Language.GO: {
        "cmd": "go test ./...",
        "binary": "go",
    },
    Language.RUST: {
        "cmd": "cargo test",
        "binary": "cargo",
    },
    Language.CPP: {
        # CMake + CTest — AI also generates CMakeLists.txt
        "cmd": "cmake -B build -S {output_dir} -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXPORT_COMPILE_COMMANDS=OFF && cmake --build build && ctest --test-dir build --output-on-failure",
        "binary": "cmake",
    },
    Language.CSHARP: {
        # dotnet test — AI also generates a .csproj
        "cmd": "dotnet test {output_dir} --verbosity normal --no-logo",
        "binary": "dotnet",
    },
    # ── JVM ──────────────────────────────────────────────────────────────────
    Language.JAVA: {
        "cmd": "mvn test -q",
        "binary": "mvn",
    },
    Language.KOTLIN: {
        # Gradle — AI also generates build.gradle.kts
        "cmd": "gradle test --rerun-tasks -q",
        "binary": "gradle",
    },
    Language.SCALA: {
        # sbt — AI also generates build.sbt
        "cmd": "sbt test",
        "binary": "sbt",
    },
    # ── Mobile / cross-platform ───────────────────────────────────────────────
    Language.SWIFT: {
        # Swift Package Manager — AI also generates Package.swift
        "cmd": "swift test",
        "binary": "swift",
    },
    Language.DART: {
        # dart test works for both pure Dart and Flutter unit tests
        "cmd": "dart test {test_file}",
        "binary": "dart",
    },
}


def run_tests(
    output_dir: Path,
    language: Language,
    test_filename: str,
    iteration: int,
    config: AgentConfig,
) -> RunResult:
    """
    Build and execute the test command for the given language.
    Returns a RunResult with stdout, stderr, pass/fail counts.
    """
    if language not in RUNNER_CONFIG:
        return RunResult(
            iteration=iteration,
            status=RunStatus.ERROR,
            command_run="",
            stdout="",
            stderr=f"No test runner configured for language: {language.value}",
            return_code=-1,
            failure_summary=f"Unsupported language for test runner: {language.value}",
        )

    runner = RUNNER_CONFIG[language]
    test_file = output_dir / test_filename
    command = _build_command(runner["cmd"], test_file, output_dir)

    # Build-tool-based runners must execute from the project directory
    _cwd_languages = (
        Language.GO, Language.RUST,
        Language.JAVA, Language.KOTLIN, Language.SCALA,
        Language.SWIFT, Language.CPP, Language.CSHARP,
    )
    cwd = str(output_dir) if language in _cwd_languages else None

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=config.timeout_seconds,
            cwd=cwd,
        )
    except subprocess.TimeoutExpired:
        return RunResult(
            iteration=iteration,
            status=RunStatus.ERROR,
            command_run=command,
            stdout="",
            stderr=f"Test run timed out after {config.timeout_seconds} seconds",
            return_code=-1,
            failure_summary=f"Timeout after {config.timeout_seconds}s",
        )

    passed, failed, total = _parse_test_counts(result.stdout, language)
    status = RunStatus.PASSED if result.returncode == 0 else RunStatus.FAILED
    failure_summary = (
        _extract_failure_summary(result.stdout, result.stderr, language)
        if status == RunStatus.FAILED
        else None
    )

    return RunResult(
        iteration=iteration,
        status=status,
        command_run=command,
        stdout=result.stdout,
        stderr=result.stderr,
        return_code=result.returncode,
        tests_passed=passed,
        tests_failed=failed,
        tests_total=total,
        failure_summary=failure_summary,
    )


def check_runner_available(language: Language) -> bool:
    """Return True if the test runner binary is on PATH."""
    if language not in RUNNER_CONFIG:
        return False
    binary = RUNNER_CONFIG[language]["binary"]
    return shutil.which(binary) is not None


def _build_command(template: str, test_file: Path, output_dir: Path) -> str:
    return template.format(
        test_file=str(test_file),
        output_dir=str(output_dir),
    )


def _parse_test_counts(stdout: str, language: Language) -> tuple[int, int, int]:
    """
    Extract (passed, failed, total) from test runner output.
    Returns (0, 0, 0) if parsing fails.
    """
    try:
        if language == Language.PYTHON:
            # pytest: "5 passed, 1 failed" or "6 passed"
            passed = _re_int(r"(\d+) passed", stdout)
            failed = _re_int(r"(\d+) failed", stdout)
            total = passed + failed
            return passed, failed, total

        if language in (Language.JAVASCRIPT, Language.TYPESCRIPT, Language.NODEJS):
            # jest: "Tests: 5 passed, 1 failed, 6 total"
            passed = _re_int(r"(\d+) passed", stdout)
            failed = _re_int(r"(\d+) failed", stdout)
            total = _re_int(r"(\d+) total", stdout) or (passed + failed)
            return passed, failed, total

        if language == Language.GO:
            # go test: "ok" or "FAIL", "--- FAIL: TestXxx"
            fails = len(re.findall(r"--- FAIL:", stdout))
            passes = len(re.findall(r"--- PASS:", stdout))
            return passes, fails, passes + fails

        if language == Language.RUST:
            # cargo test: "test result: ok. 5 passed; 0 failed"
            passed = _re_int(r"(\d+) passed", stdout)
            failed = _re_int(r"(\d+) failed", stdout)
            return passed, failed, passed + failed

        if language in (Language.KOTLIN, Language.JAVA):
            # Gradle/JUnit: "X tests completed, Y failed"
            # Maven/Surefire: "Tests run: N, Failures: M"
            failed = _re_int(r"(\d+) tests? failed", stdout) or _re_int(r"Failures: (\d+)", stdout)
            completed = _re_int(r"(\d+) tests? completed", stdout) or _re_int(r"Tests run: (\d+)", stdout)
            passed = completed - failed
            return max(passed, 0), failed, completed

        if language == Language.SCALA:
            # sbt/ScalaTest: "X tests passed, Y failed, Z pending"
            passed = _re_int(r"(\d+) tests? passed", stdout)
            failed = _re_int(r"(\d+) tests? failed", stdout)
            return passed, failed, passed + failed

        if language == Language.SWIFT:
            # swift test: "Executed N tests, with M failures"
            total  = _re_int(r"Executed (\d+) tests?", stdout)
            failed = _re_int(r"with (\d+) failures?", stdout)
            passed = total - failed
            return max(passed, 0), failed, total

        if language == Language.DART:
            # dart test: "+N: All tests passed" or "-M: some tests failed"
            passed = _re_int(r"\+(\d+):", stdout)
            failed = _re_int(r"-(\d+):", stdout)
            return passed, failed, passed + failed

        if language == Language.RUBY:
            # RSpec: "N examples, M failures"
            total  = _re_int(r"(\d+) examples?", stdout)
            failed = _re_int(r"(\d+) failures?", stdout)
            passed = total - failed
            return max(passed, 0), failed, total

        if language == Language.PHP:
            # PHPUnit: "OK (N tests, M assertions)" or "Tests: N, Assertions: M, Failures: K"
            total  = _re_int(r"Tests: (\d+)", stdout) or _re_int(r"OK \((\d+) tests?", stdout)
            failed = _re_int(r"Failures: (\d+)", stdout)
            passed = total - failed
            return max(passed, 0), failed, total

        if language == Language.CPP:
            # ctest: "N tests passed, M tests failed"
            passed = _re_int(r"(\d+) tests? passed", stdout)
            failed = _re_int(r"(\d+) tests? failed", stdout)
            return passed, failed, passed + failed

        if language == Language.CSHARP:
            # dotnet test: "Passed: N, Failed: M, Skipped: K"
            passed = _re_int(r"Passed:\s*(\d+)", stdout)
            failed = _re_int(r"Failed:\s*(\d+)", stdout)
            total  = _re_int(r"Total:\s*(\d+)", stdout) or (passed + failed)
            return passed, failed, total

    except Exception:
        pass

    return 0, 0, 0


def _extract_failure_summary(stdout: str, stderr: str, language: Language) -> str:
    """
    Extract the most relevant error lines. Limit to 2000 chars.
    """
    combined = stdout + "\n" + stderr

    if language == Language.PYTHON:
        relevant = [l for l in combined.splitlines()
                    if re.search(r"FAILED|Error|^\s*E\s", l)]
        summary = "\n".join(relevant)

    elif language in (Language.JAVASCRIPT, Language.TYPESCRIPT, Language.NODEJS):
        relevant = [l for l in combined.splitlines()
                    if re.search(r"●|FAIL|expect|received|Error", l)]
        summary = "\n".join(relevant)

    elif language in (Language.KOTLIN, Language.JAVA):
        relevant = [l for l in combined.splitlines()
                    if re.search(r"FAILED|FAILURE|AssertionError|expected|Exception|> Task", l)]
        summary = "\n".join(relevant)

    elif language == Language.SCALA:
        relevant = [l for l in combined.splitlines()
                    if re.search(r"FAILED|AssertionError|did not equal|Exception|was not", l)]
        summary = "\n".join(relevant)

    elif language == Language.GO:
        relevant = [l for l in combined.splitlines()
                    if re.search(r"FAIL|Error|panic", l)]
        summary = "\n".join(relevant)

    elif language == Language.RUST:
        relevant = [l for l in combined.splitlines()
                    if re.search(r"FAILED|panicked|assertion|thread .* panicked", l)]
        summary = "\n".join(relevant)

    elif language == Language.SWIFT:
        relevant = [l for l in combined.splitlines()
                    if re.search(r"error:|FAILED|XCTAssert|\.swift:\d+|failed -", l)]
        summary = "\n".join(relevant)

    elif language == Language.DART:
        relevant = [l for l in combined.splitlines()
                    if re.search(r"FAILED|Error|Expected|\.dart:\d+", l)]
        summary = "\n".join(relevant)

    elif language == Language.RUBY:
        relevant = [l for l in combined.splitlines()
                    if re.search(r"Failure|Error|expected|\.rb:\d+|rspec", l)]
        summary = "\n".join(relevant)

    elif language == Language.PHP:
        relevant = [l for l in combined.splitlines()
                    if re.search(r"FAILED|Error|Failed asserting|\.php:\d+", l)]
        summary = "\n".join(relevant)

    elif language == Language.CPP:
        relevant = [l for l in combined.splitlines()
                    if re.search(r"FAILED|error:|ASSERT|Expected|\.cpp:\d+", l)]
        summary = "\n".join(relevant)

    elif language == Language.CSHARP:
        relevant = [l for l in combined.splitlines()
                    if re.search(r"Failed|Error|Assert|\.cs\(\d+", l)]
        summary = "\n".join(relevant)

    else:
        summary = combined

    return summary[:2000] if len(summary) > 2000 else summary


def _re_int(pattern: str, text: str) -> int:
    match = re.search(pattern, text)
    return int(match.group(1)) if match else 0
