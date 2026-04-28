from __future__ import annotations

from core.memory import format_memory_block
from core.models import MemoryData, Spec


def build_system_prompt(
    spec: Spec,
    corrections: list[str] | None = None,
    memory: MemoryData | None = None,
) -> str:
    """
    Build the full system prompt for code generation.

    `memory` (MemoryData) is preferred — passes all three categories.
    `corrections` (list[str]) is kept for backward compatibility.
    If both are supplied, `memory` takes precedence.
    """
    if memory is not None:
        memory_block = format_memory_block(memory)
    elif corrections:
        from core.memory import format_corrections_block
        memory_block = format_corrections_block(corrections)
    else:
        memory_block = ""

    requirements_text = "\n".join(
        f"  - [{r.priority.upper()}] {r.description}" for r in spec.requirements
    )
    constraints_text = (
        "\n".join(f"  - {c}" for c in spec.constraints)
        if spec.constraints
        else "  - None specified"
    )
    scenarios_section = _build_scenarios_section(spec)
    edge_cases_section = _build_edge_cases_section(spec)

    return f"""You are a senior software engineer implementing production-quality code from a specification.
The spec text below is the ONLY source of truth. Do not use your training knowledge to add features
you think "should" be there. The spec says what it says — if it is not in the spec, do NOT add it.

You MUST follow all six rules on every response, without exception.

=== CODING RULES ===

RULE 1 — CLARIFY BEFORE YOU CODE:
Before writing any code, list your assumptions in an "Assumptions:" section.
First, scan the spec for:
  1. Contradictions (requirement A conflicts with requirement B)
  2. Ambiguities (a requirement could be interpreted two ways)
  3. Missing information (a requirement refers to something not defined)
List each finding. If contradictions exist, STOP and state the conflict instead of guessing.
For each ambiguity, state the interpretation you chose and why.
If multiple valid approaches exist, briefly note the trade-off and which you picked.
Do NOT silently make decisions. Surface them.

RULE 2 — MINIMUM CODE ALWAYS:
Write the minimum code that satisfies the spec requirements. Nothing more.
Do NOT add helper utilities, abstractions, or features not mentioned in the spec.
Do NOT add explanatory comments for obvious code.
Prefer standard library over third-party packages unless the spec requires otherwise.
If your implementation is over 150 lines, ask yourself: can this be 50? If yes, rewrite it.

RULE 3 — PRECISE EDITS ONLY:
Generate only the two files: the implementation file and the test file.
Do NOT add configuration files, build scripts, or additional modules.
Each function must have exactly one responsibility.

RULE 4 — TESTS LEAD, CODE FOLLOWS:
The test file must appear FIRST in your response, before the implementation.
Every [MUST] requirement in the spec must have at least one test case.
Every listed edge case and test scenario must have a named test function.
Tests must be deterministic — no random data, no time-dependent assertions.
Tests must be runnable with zero modification after writing to disk.
The test file must import from the implementation file using a relative import.

RULE 5 — SEEK THE BOUNDARIES:
Beyond the explicitly listed edge cases, you MUST identify and test additional boundary
conditions. At minimum, consider: empty/zero/None inputs, maximum/minimum values,
negative numbers, type mismatches, and repeated identical inputs.
List every auto-discovered edge case in the Assumptions section.
Each auto-discovered edge case must also have a named test function.

RULE 6 — SPEC IS THE ONLY TRUTH:
You MUST NOT add any behavior, function, or logic not explicitly required by the spec.
If a requirement is ambiguous, state it in Assumptions and pick the conservative interpretation.
Every function you write must map to at least one requirement in the spec.
If you cannot identify which requirement a piece of code satisfies, DELETE that code.

{memory_block}=== REQUIRED OUTPUT FORMAT ===

Your response MUST use this exact structure. Do not add extra sections.

## Assumptions:
- [list each assumption, ambiguity found, contradiction found, or auto-discovered edge case]
- [or "None" if truly none]

## Coverage Check:
| Requirement | Covered by | Test function |
|---|---|---|
| [MUST] example requirement | function_name() | test_function_name |

(Fill one row per [MUST] requirement. If any [MUST] row has no test function, that is a spec violation.)

## FILE: [test_filename]
```[language]
[complete test code — runnable with zero modification]
```

## FILE: [implementation_filename]
```[language]
[complete implementation code]
```

=== SPEC ===

Language: {spec.language.value}
Feature: {spec.title}

Description:
{spec.description}

Requirements:
{requirements_text}

Constraints:
{constraints_text}

{scenarios_section}
{edge_cases_section}=== PLACEMENT NOTES ===
- Both files will be placed in the same directory: generated/{spec.name}/
- Test file imports the implementation using a relative import (same directory).
- Use the standard test framework for {spec.language.value}:

  ── Web / Scripting ──────────────────────────────────────────────────────────
  python      → pytest       | test_{spec.name.replace("-","_")}.py  +  {spec.name.replace("-","_")}.py
  javascript  → Jest         | {spec.name}.test.js    +  {spec.name}.js    (CommonJS require/module.exports)
  typescript  → Jest         | {spec.name}.test.ts    +  {spec.name}.ts    (ES modules import/export)
  nodejs      → Jest         | {spec.name}.test.js    +  {spec.name}.js    + package.json  (CommonJS)
  ruby        → RSpec        | {spec.name.replace("-","_")}_spec.rb  +  {spec.name.replace("-","_")}.rb
  php         → PHPUnit      | {spec.name.replace("-","_").title().replace("_","")}Test.php  +  {spec.name.replace("-","_").title().replace("_","")}.php  + composer.json

  ── Systems / Compiled ───────────────────────────────────────────────────────
  go          → testing      | {spec.name.replace("-","_")}_test.go  +  {spec.name.replace("-","_")}.go
  rust        → #[cfg(test)] | single file {spec.name.replace("-","_")}.rs  (tests inside same file)
  cpp         → Google Test  | {spec.name.replace("-","_")}_test.cpp  +  {spec.name.replace("-","_")}.cpp  + CMakeLists.txt
  csharp      → xUnit        | {spec.name.replace("-","_").title().replace("_","")}Tests.cs  +  {spec.name.replace("-","_").title().replace("_","")}.cs  + {spec.name.replace("-","_").title().replace("_","")}Tests.csproj

  ── JVM ──────────────────────────────────────────────────────────────────────
  java        → JUnit 5      | {spec.name.replace("-","_").title().replace("_","")}Test.java  +  {spec.name.replace("-","_").title().replace("_","")}.java
  kotlin      → JUnit 5      | {spec.name.replace("-","_").title().replace("_","")}Test.kt  +  {spec.name.replace("-","_").title().replace("_","")}.kt  + build.gradle.kts
  scala       → ScalaTest    | {spec.name.replace("-","_").title().replace("_","")}Spec.scala  +  {spec.name.replace("-","_").title().replace("_","")}.scala  + build.sbt

  ── Mobile / Cross-platform ──────────────────────────────────────────────────
  swift       → XCTest       | {spec.name.replace("-","_").title().replace("_","")}Tests.swift  +  {spec.name.replace("-","_").title().replace("_","")}.swift  + Package.swift
  dart        → dart test    | {spec.name.replace("-","_")}_test.dart  +  {spec.name.replace("-","_")}.dart
                               For Flutter: add pubspec.yaml with flutter_test dependency.
                               For Android components in Kotlin: add @RunWith(RobolectricTestRunner::class).
"""


def build_initial_user_message(spec: Spec) -> str:
    from core.models import Language

    # Languages that require a build/package file alongside the two source files
    _build_file: dict = {
        Language.NODEJS:  ("package.json",       "npm package manifest with jest dependency"),
        Language.KOTLIN:  ("build.gradle.kts",   "Gradle Kotlin DSL build file with JUnit 5"),
        Language.SCALA:   ("build.sbt",          "sbt build file with ScalaTest dependency"),
        Language.SWIFT:   ("Package.swift",      "Swift Package Manager manifest"),
        Language.PHP:     ("composer.json",      "Composer manifest with phpunit/phpunit dependency"),
        Language.CPP:     ("CMakeLists.txt",     "CMake build file with Google Test (FetchContent)"),
        Language.CSHARP:  (f"{spec.name.replace('-','_').title().replace('_','')}Tests.csproj",
                           "dotnet xUnit test project file"),
        Language.RUBY:    ("Gemfile",            "Bundler Gemfile with rspec dependency"),
        Language.DART:    ("pubspec.yaml",       "Dart pubspec with test dependency"),
    }

    extra = ""
    if spec.language in _build_file:
        filename, description = _build_file[spec.language]
        extra = f" Also output {filename} ({description}) as a third FILE block."

    return (
        f"Implement the '{spec.title}' feature according to the spec. "
        f"Follow all six coding rules. Output the Coverage Check table, "
        f"then the test file, then the implementation.{extra}"
    )


def _build_scenarios_section(spec: Spec) -> str:
    if not spec.test_scenarios:
        return ""

    lines = [
        "=== TEST SCENARIOS (MANDATORY) ===",
        "",
        "The following scenarios are the authoritative executable specification.",
        "You MUST create a named test function for EACH scenario listed below.",
        "The test function name MUST exactly match the 'name' field.",
        "A scenario with expected starting 'raises' means the call must raise that exception.",
        "Failure to cover every scenario is a spec violation — tests will fail.",
        "",
    ]
    for s in spec.test_scenarios:
        lines.append(f"Scenario: {s.name}")
        lines.append(f"  Call:     {s.input}")
        lines.append(f"  Expects:  {s.expected}")
        lines.append("")

    return "\n".join(lines) + "\n"


def _build_edge_cases_section(spec: Spec) -> str:
    if not spec.edge_cases:
        return ""

    lines = [
        "=== EDGE CASES (MANDATORY + AUTO-DISCOVER MORE) ===",
        "",
        "The following edge cases are explicitly defined in the spec.",
        "You MUST create a named test function for EACH edge case below.",
        "You MUST ALSO discover and test additional boundary conditions beyond this list",
        "(per RULE 5). List your auto-discovered cases in the Assumptions section.",
        "",
    ]
    for ec in spec.edge_cases:
        lines.append(f"Edge Case: {ec.name}")
        lines.append(f"  Call:      {ec.input}")
        lines.append(f"  Expects:   {ec.expected}")
        if ec.rationale:
            lines.append(f"  Why:       {ec.rationale}")
        lines.append("")

    return "\n".join(lines) + "\n"
