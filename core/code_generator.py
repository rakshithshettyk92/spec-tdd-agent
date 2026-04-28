from __future__ import annotations

import re

from core.models import AgentConfig, GeneratedOutput, Language, MemoryData, RunResult, Spec
from core.providers import get_provider
from prompts.fix_prompt import build_fix_message
from prompts.system_prompt import build_initial_user_message, build_system_prompt


def generate_code(
    spec: Spec,
    config: AgentConfig,
    iteration: int = 1,
    previous_output: GeneratedOutput | None = None,
    run_result: RunResult | None = None,
    corrections: list[str] | None = None,
    memory: MemoryData | None = None,
) -> GeneratedOutput:
    """
    Call the configured LLM provider with spec context.
    - iteration=1: initial generation
    - iteration>1: fix prompt with previous code + test failure output
    Returns GeneratedOutput with parsed code blocks.
    `memory` (MemoryData) is preferred; `corrections` kept for backward compatibility.
    """
    provider = get_provider(config.llm)
    system = build_system_prompt(spec, corrections=corrections, memory=memory)

    if iteration == 1:
        user_message = build_initial_user_message(spec)
    else:
        if previous_output is None or run_result is None:
            raise ValueError("previous_output and run_result are required for fix iterations")
        user_message = build_fix_message(spec, previous_output, run_result, iteration)

    raw_response = provider.complete(system, user_message)

    if config.verbose:
        provider_label = f"{config.llm.provider}/{config.llm.model}"
        print(f"\n--- LLM response [{provider_label}] (iteration {iteration}) ---\n{raw_response}\n---\n")

    code_blocks = _extract_code_blocks(raw_response, spec.language)
    assumptions = _extract_assumptions(raw_response)

    return GeneratedOutput(
        iteration=iteration,
        implementation_code=code_blocks["implementation_code"],
        test_code=code_blocks["test_code"],
        implementation_filename=code_blocks["implementation_filename"],
        test_filename=code_blocks["test_filename"],
        language=spec.language,
        model_used=config.llm.model,
        raw_response=raw_response,
        assumptions=assumptions,
    )


def _extract_code_blocks(response: str, language: Language) -> dict[str, str]:
    """
    Parse Claude's response for ## FILE: blocks.
    Expected format:
        ## FILE: filename.py
        ```python
        ...code...
        ```
    Returns dict with implementation and test file details.
    Raises ValueError if expected blocks are not found.
    """
    pattern = re.compile(
        r"##\s+FILE:\s+(\S+)\s*\n```[^\n]*\n(.*?)```",
        re.DOTALL,
    )
    matches = pattern.findall(response)

    if len(matches) < 2:
        raise ValueError(
            f"Expected 2 '## FILE:' blocks in LLM response, found {len(matches)}.\n"
            "Response preview:\n" + response[:500]
        )

    files: dict[str, str] = {}
    for filename, code in matches:
        files[filename.strip()] = code.strip()

    # Identify test file vs implementation file
    test_filename = None
    impl_filename = None
    for fname in files:
        if _is_test_file(fname):
            test_filename = fname
        else:
            impl_filename = fname

    if test_filename is None or impl_filename is None:
        # Fallback: per prompt, first file is test, second is implementation
        filenames = list(files.keys())
        test_filename = filenames[0]
        impl_filename = filenames[1]

    return {
        "test_filename": test_filename,
        "test_code": files[test_filename],
        "implementation_filename": impl_filename,
        "implementation_code": files[impl_filename],
    }


def _is_test_file(filename: str) -> bool:
    """Return True if the filename looks like a test file."""
    name = filename.lower()
    return (
        name.startswith("test_")
        or ".test." in name
        or "_test." in name
        or name.endswith("test.py")
        or name.endswith("test.ts")
        or name.endswith("test.js")
        or name.endswith("_test.go")
    )


def _extract_assumptions(response: str) -> list[str]:
    """Extract bullet items from the Assumptions: section of the LLM response."""
    match = re.search(r"##\s+Assumptions:\s*\n(.*?)(?=\n##|\Z)", response, re.DOTALL)
    if not match:
        return []

    assumptions = []
    for line in match.group(1).splitlines():
        stripped = line.strip()
        if stripped.startswith("- "):
            assumptions.append(stripped[2:].strip())
        elif stripped and stripped.lower() != "none":
            assumptions.append(stripped)
    return assumptions
