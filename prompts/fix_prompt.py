from __future__ import annotations

from core.models import GeneratedOutput, RunResult, Spec


def build_fix_message(
    spec: Spec,
    previous_output: GeneratedOutput,
    run_result: RunResult,
    iteration: int,
) -> str:
    failure_info = run_result.failure_summary or (run_result.stdout + run_result.stderr)[-2000:]

    return f"""The tests failed on iteration {iteration - 1}. This is fix attempt {iteration}.

=== FAILED TEST OUTPUT ===
Command: {run_result.command_run}
Return code: {run_result.return_code}
Tests passed: {run_result.tests_passed} / failed: {run_result.tests_failed}

--- Failure Details ---
{failure_info}

=== PREVIOUS IMPLEMENTATION ({previous_output.implementation_filename}) ===
```{spec.language.value}
{previous_output.implementation_code}
```

=== PREVIOUS TESTS ({previous_output.test_filename}) ===
```{spec.language.value}
{previous_output.test_code}
```

=== FIX INSTRUCTIONS ===
Apply RULE 3 (Precise Edits Only): fix ONLY what is broken. Do not rewrite working code.
State the root cause you identified in the Assumptions section.
Output the complete corrected files using the same ## FILE: format.
If the tests themselves are wrong (not the implementation), fix the tests — but explain why in Assumptions.
"""
