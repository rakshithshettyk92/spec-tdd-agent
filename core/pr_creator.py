from __future__ import annotations

import re
import subprocess
from datetime import datetime
from pathlib import Path

from core.models import AgentConfig, PRMethod, PRResult, RunResult, Spec

# ---------------------------------------------------------------------------
# Security: files and content patterns that must never be committed
# ---------------------------------------------------------------------------

# Filenames (or suffixes) that are always blocked regardless of content
_BLOCKED_FILENAMES: frozenset[str] = frozenset({
    ".env", ".env.local", ".env.production", ".env.staging", ".env.test",
    ".envrc",
    "secrets.yaml", "secrets.yml", "secrets.json",
    "credentials.json", "credentials.yaml", "credentials.yml",
    "service-account.json",
    "id_rsa", "id_ed25519", "id_ecdsa", "id_dsa",
})

_BLOCKED_SUFFIXES: frozenset[str] = frozenset({
    ".pem", ".key", ".p12", ".pfx", ".cer", ".crt", ".der",
    ".secret", ".secrets",
    ".keystore", ".jks",
})

# Files produced by the agent that should never be committed
_INTERNAL_FILES: frozenset[str] = frozenset({
    "run_log.json",
})

# Regex patterns that indicate a hardcoded secret inside file content.
# Each entry is (label, compiled_pattern).
_SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Anthropic API key",       re.compile(r"\bsk-ant-[A-Za-z0-9\-_]{20,}")),
    ("OpenAI API key",          re.compile(r"\bsk-[A-Za-z0-9]{20,}")),
    ("GitHub token (ghp_)",     re.compile(r"\bghp_[A-Za-z0-9]{36,}")),
    ("GitHub token (gho_)",     re.compile(r"\bgho_[A-Za-z0-9]{36,}")),
    ("GitHub token (github_pat)", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}")),
    ("AWS access key",          re.compile(r"\bAKIA[A-Z0-9]{16}\b")),
    ("AWS secret key",          re.compile(r"(?i)aws[_\-. ]?secret[_\-. ]?access[_\-. ]?key\s*[=:]\s*['\"]?[A-Za-z0-9/+=]{40}")),
    ("Google API key",          re.compile(r"\bAIza[A-Za-z0-9\-_]{35}")),
    ("Stripe secret key",       re.compile(r"\bsk_live_[A-Za-z0-9]{24,}")),
    ("Slack token",             re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]+")),
    ("Private key block",       re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----")),
    ("Generic password assign", re.compile(r"(?i)(?:password|passwd|secret|token|api_key|apikey)\s*[=:]\s*['\"][^'\"]{8,}['\"]")),
]


def _collect_files_to_commit(output_dir: Path) -> list[Path]:
    """Return source files in output_dir, excluding internal/log files."""
    return [
        f for f in output_dir.iterdir()
        if f.is_file()
        and f.name not in _INTERNAL_FILES
        and f.suffix not in {".json"}  # skip all json (run_log, build artefacts)
    ]


def _scan_for_secrets(files: list[Path]) -> list[str]:
    """
    Scan a list of files for blocked filenames and secret content patterns.
    Returns a list of human-readable violation strings (empty = clean).
    """
    violations: list[str] = []

    for file_path in files:
        # Blocked filename check
        if file_path.name.lower() in _BLOCKED_FILENAMES:
            violations.append(
                f"  BLOCKED FILE  {file_path.name}  "
                "(matches blocked filename list)"
            )
            continue  # no need to scan content too

        # Blocked suffix check
        if file_path.suffix.lower() in _BLOCKED_SUFFIXES:
            violations.append(
                f"  BLOCKED FILE  {file_path.name}  "
                f"(blocked extension: {file_path.suffix})"
            )
            continue

        # Content scan
        try:
            content = file_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        for label, pattern in _SECRET_PATTERNS:
            match = pattern.search(content)
            if match:
                # Show a redacted snippet (first 40 chars of match)
                snippet = match.group(0)[:40].replace("\n", " ")
                violations.append(
                    f"  SECRET FOUND  {file_path.name}  "
                    f"[{label}] near: '{snippet}...'"
                )
                break  # one report per file is enough

    return violations


def _abort_if_secrets(output_dir: Path, files: list[Path]) -> None:
    """Raise RuntimeError with a clear message if any security issue is found."""
    violations = _scan_for_secrets(files)
    if violations:
        lines = "\n".join(violations)
        raise RuntimeError(
            f"[SECURITY] PR aborted — potential secrets detected in generated files:\n"
            f"{lines}\n\n"
            "Review the files above before committing. "
            "Remove any hardcoded credentials and re-run the agent."
        )


def create_pr(
    spec: Spec,
    output_dir: Path,
    config: AgentConfig,
    run_result: RunResult,
    iterations_used: int,
) -> PRResult:
    """
    Create a GitHub PR using the method specified in config.
    Returns PRResult with the PR URL.
    """
    branch_name = _build_branch_name(spec)
    pr_title = f"feat: {spec.title} [tdd-agent]"
    pr_body = _build_pr_body(spec, run_result, iterations_used, output_dir)

    if config.github.pr_method == PRMethod.GH_CLI:
        return _create_pr_gh_cli(spec, output_dir, config, branch_name, pr_title, pr_body)
    else:
        return _create_pr_api_token(spec, output_dir, config, branch_name, pr_title, pr_body)


def _create_pr_gh_cli(
    spec: Spec,
    output_dir: Path,
    config: AgentConfig,
    branch_name: str,
    pr_title: str,
    pr_body: str,
) -> PRResult:
    """
    Create PR using the gh CLI tool.
    Requires: gh auth login completed, running inside a git repository.
    """
    # Security check before touching git
    files_to_commit = _collect_files_to_commit(output_dir)
    _abort_if_secrets(output_dir, files_to_commit)

    steps = [
        ("checkout branch", ["git", "checkout", "-b", branch_name]),
        ("stage files", ["git", "add"] + [str(f) for f in files_to_commit]),
        (
            "commit",
            [
                "git",
                "commit",
                "-m",
                f"feat: {spec.title} [tdd-agent]\n\nAuto-generated by spec-tdd-agent\nSpec: {spec.source_file.name}",
            ],
        ),
        ("push branch", ["git", "push", "origin", branch_name]),
    ]

    for step_name, cmd in steps:
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(
                f"PR creation failed at step '{step_name}':\n{result.stderr}"
            )

    # Create the PR
    labels_args = []
    for label in config.github.labels:
        labels_args += ["--label", label]

    result = subprocess.run(
        [
            "gh",
            "pr",
            "create",
            "--title", pr_title,
            "--body", pr_body,
            "--base", config.github.base_branch,
        ] + labels_args,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        raise RuntimeError(f"gh pr create failed:\n{result.stderr}")

    pr_url = result.stdout.strip()
    return PRResult(pr_url=pr_url, branch_name=branch_name, method_used=PRMethod.GH_CLI)


def _create_pr_api_token(
    spec: Spec,
    output_dir: Path,
    config: AgentConfig,
    branch_name: str,
    pr_title: str,
    pr_body: str,
) -> PRResult:
    """
    Create PR using PyGithub REST API.
    Does not require a local git clone — works in CI/CD.
    """
    try:
        from github import Github, GithubException
    except ImportError:
        raise SystemExit(
            "[ERROR] PyGithub is required for api_token PR method.\n"
            "Install it with: pip install PyGithub"
        )

    github_client = Github(config.github.token)
    repo = github_client.get_repo(config.github.repo)

    # Create branch from base branch HEAD
    base_sha = repo.get_branch(config.github.base_branch).commit.sha
    try:
        repo.create_git_ref(ref=f"refs/heads/{branch_name}", sha=base_sha)
    except GithubException as e:
        raise RuntimeError(f"Failed to create branch '{branch_name}': {e}") from e

    # Security check before uploading anything
    files_to_upload = _collect_files_to_commit(output_dir)
    _abort_if_secrets(output_dir, files_to_upload)

    # Upload generated files to the new branch
    for file_path in files_to_upload:
        content = file_path.read_text(encoding="utf-8")
        remote_path = f"generated/{spec.name}/{file_path.name}"
        try:
            repo.create_file(
                path=remote_path,
                message=f"feat: add {file_path.name} [tdd-agent]",
                content=content,
                branch=branch_name,
            )
        except GithubException as e:
            raise RuntimeError(f"Failed to upload {file_path.name}: {e}") from e

    # Open the pull request
    pull = repo.create_pull(
        title=pr_title,
        body=pr_body,
        head=branch_name,
        base=config.github.base_branch,
        draft=False,
    )

    # Add labels (create them if they don't exist)
    for label_name in config.github.labels:
        try:
            label = repo.get_label(label_name)
        except GithubException:
            label = repo.create_label(label_name, color="0075ca")
        pull.add_to_labels(label)

    return PRResult(
        pr_url=pull.html_url,
        branch_name=branch_name,
        pr_number=pull.number,
        method_used=PRMethod.API_TOKEN,
    )


def _build_branch_name(spec: Spec) -> str:
    date_str = datetime.now().strftime("%Y%m%d")
    return f"tdd-agent/{spec.name}-{date_str}"


def _build_pr_body(
    spec: Spec,
    run_result: RunResult,
    iterations_used: int,
    output_dir: Path,
) -> str:
    req_lines = "\n".join(
        f"- [x] [{r.priority.upper()}] {r.description}" for r in spec.requirements
    )
    files = [f.name for f in output_dir.iterdir() if f.is_file() and f.suffix != ".json"]
    file_lines = "\n".join(
        f"- `generated/{spec.name}/{f}` " for f in sorted(files)
    )

    return f"""## Auto-Generated Feature: {spec.title}

> This PR was created automatically by **spec-tdd-agent**.
> Spec file: `{spec.source_file.name}`

### Feature Description
{spec.description}

### Requirements Implemented
{req_lines}

### Test Results
- **Status:** PASSED
- **Tests passed:** {run_result.tests_passed}
- **Iterations needed:** {iterations_used}
- **Language:** {spec.language.value}
- **Runner:** `{run_result.command_run}`

### Files Changed
{file_lines}

---
*Generated by spec-tdd-agent using claude-sonnet-4-6*
"""
