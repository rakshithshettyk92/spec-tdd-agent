from __future__ import annotations

import json
from pathlib import Path

from core.code_generator import generate_code
from core.memory import load_memory_structured
from core.models import AgentConfig, AgentRun, RunStatus, Spec
from core.pr_creator import create_pr
from core.test_runner import check_runner_available, run_tests


def run(
    spec: Spec,
    config: AgentConfig,
    dry_run: bool = False,
    no_pr: bool = False,
) -> AgentRun:
    """
    Main workflow: generate → test → fix loop → PR.
    Always returns AgentRun. Check agent_run.success for exit status.
    """
    output_dir = config.output_dir / spec.name
    output_dir.mkdir(parents=True, exist_ok=True)

    agent_run = AgentRun(spec=spec)

    # Verify test runner is available before making any API calls
    if not dry_run and not check_runner_available(spec.language):
        from core.test_runner import RUNNER_CONFIG
        binary = RUNNER_CONFIG.get(spec.language, {}).get("binary", "unknown")
        _print_status(
            f"Test runner '{binary}' not found on PATH. "
            f"Install it first or use --dry-run to skip tests.",
            "ERROR",
        )
        return agent_run

    # Load persistent memory (corrections + patterns + project context)
    memory = load_memory_structured()
    total = len(memory.corrections) + len(memory.patterns) + len(memory.project_context)
    if total:
        _print_status(
            f"Loaded memory: {len(memory.corrections)} correction(s), "
            f"{len(memory.patterns)} pattern(s), "
            f"{len(memory.project_context)} context item(s)"
        )

    previous_output = None
    last_run_result = None

    for iteration in range(1, config.max_iterations + 1):
        if iteration == 1:
            _print_status(f"Generating code for: {spec.title} (iteration {iteration})")
        else:
            _print_status(
                f"Fixing code (iteration {iteration}/{config.max_iterations})"
            )

        # Generate code via LLM provider
        try:
            output = generate_code(
                spec=spec,
                config=config,
                iteration=iteration,
                previous_output=previous_output,
                run_result=last_run_result,
                memory=memory,
            )
        except ValueError as e:
            _print_status(f"Code generation failed: {e}", "ERROR")
            break

        if output.assumptions:
            _print_status("LLM assumptions:")
            for assumption in output.assumptions:
                print(f"  - {assumption}")

        # Write generated files to disk
        _write_generated_files(output, output_dir)
        _print_status(
            f"Wrote: {output.implementation_filename}, {output.test_filename}"
        )

        if dry_run:
            _print_status("Dry run — skipping test execution")
            agent_run.success = True
            agent_run.total_iterations_used = iteration
            break

        # Run the tests
        run_result = run_tests(
            output_dir=output_dir,
            language=spec.language,
            test_filename=output.test_filename,
            iteration=iteration,
            config=config,
        )

        if config.verbose:
            print(f"\n--- Test output ---\n{run_result.stdout}\n{run_result.stderr}\n---\n")

        agent_run.iterations.append((output, run_result))
        agent_run.total_iterations_used = iteration
        previous_output = output
        last_run_result = run_result

        if run_result.status == RunStatus.PASSED:
            _print_status(
                f"All {run_result.tests_passed} tests passed", "PASS"
            )
            agent_run.final_status = RunStatus.PASSED
            agent_run.success = True
            break

        if run_result.status == RunStatus.ERROR:
            _print_status(
                f"Test runner crashed: {run_result.stderr[:300]}", "ERROR"
            )
            agent_run.final_status = RunStatus.ERROR
            break

        # Tests failed
        _print_status(
            f"{run_result.tests_failed} test(s) failed "
            f"({run_result.tests_passed} passed)",
            "FAIL",
        )

        if iteration == config.max_iterations:
            _print_status(
                f"Max iterations ({config.max_iterations}) reached. Giving up.",
                "ERROR",
            )
            agent_run.final_status = RunStatus.FAILED
            break

    _write_run_log(agent_run, output_dir)

    # Create PR if tests passed and PR not skipped
    if agent_run.success and not dry_run and not no_pr:
        _print_status("Creating GitHub PR...")
        try:
            pr_result = create_pr(
                spec=spec,
                output_dir=output_dir,
                config=config,
                run_result=last_run_result,
                iterations_used=agent_run.total_iterations_used,
            )
            agent_run.pr_result = pr_result
            _print_status(f"PR created: {pr_result.pr_url}", "PASS")
        except (RuntimeError, SystemExit) as e:
            _print_status(f"PR creation failed: {e}", "ERROR")
    elif not agent_run.success and not dry_run and not no_pr:
        _print_status("Skipping PR — tests did not pass")

    return agent_run


def _write_generated_files(output: "GeneratedOutput", output_dir: Path) -> None:
    (output_dir / output.implementation_filename).write_text(
        output.implementation_code, encoding="utf-8"
    )
    (output_dir / output.test_filename).write_text(
        output.test_code, encoding="utf-8"
    )


def _write_run_log(agent_run: AgentRun, output_dir: Path) -> None:
    log_path = output_dir / "run_log.json"
    log_path.write_text(
        agent_run.model_dump_json(indent=2), encoding="utf-8"
    )


def _print_status(message: str, status: str = "INFO") -> None:
    print(f"[{status}] {message}")
