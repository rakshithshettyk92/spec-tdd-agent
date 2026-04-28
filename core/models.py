from __future__ import annotations

import re
from enum import Enum
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class Language(str, Enum):
    # Web / scripting
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    NODEJS = "nodejs"
    RUBY = "ruby"
    PHP = "php"
    # Systems / compiled
    GO = "go"
    RUST = "rust"
    CPP = "cpp"
    CSHARP = "csharp"
    # JVM
    JAVA = "java"
    KOTLIN = "kotlin"
    SCALA = "scala"
    # Mobile / cross-platform
    SWIFT = "swift"
    DART = "dart"
    UNKNOWN = "unknown"


class PRMethod(str, Enum):
    GH_CLI = "gh_cli"
    API_TOKEN = "api_token"


class RunStatus(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"  # runner itself crashed


class LLMConfig(BaseModel):
    """LLM provider and model configuration."""
    provider: str = "anthropic"  # anthropic | openai | gemini
    model: str = "claude-sonnet-4-6"
    base_url: str = ""  # optional: overrides provider default endpoint
    # When set, API key becomes optional (covers Ollama, LM Studio, etc.)


class SpecRequirement(BaseModel):
    description: str
    priority: str = "must"  # must / should / could


class TestScenario(BaseModel):
    """
    An executable test scenario that maps 1:1 to a named test function.
    name     — exact test function name (e.g. test_add_two_integers)
    input    — expression showing the call (e.g. "add(2, 3)")
    expected — expected output (e.g. "5") or "raises ValueError"
    """
    name: str
    input: str
    expected: str


class EdgeCase(BaseModel):
    """
    A boundary or error condition that must be explicitly tested.
    name      — exact test function name (e.g. test_add_overflow)
    input     — expression showing the boundary call
    expected  — expected output or "raises ExceptionType"
    rationale — why this edge case matters (optional, shown in prompt)
    """
    name: str
    input: str
    expected: str
    rationale: str = ""


class Spec(BaseModel):
    name: str  # slug used for directory + branch name
    title: str
    language: Language
    description: str
    requirements: list[SpecRequirement]
    constraints: list[str] = Field(default_factory=list)
    test_scenarios: list[TestScenario] = Field(default_factory=list)
    edge_cases: list[EdgeCase] = Field(default_factory=list)
    source_file: Path
    raw_content: str

    @model_validator(mode="after")
    def name_must_be_slug(self) -> "Spec":
        if not re.match(r"^[a-z0-9_-]+$", self.name):
            raise ValueError(
                f"Spec name '{self.name}' must be a slug (lowercase letters, digits, hyphens, underscores only)"
            )
        return self


class GeneratedOutput(BaseModel):
    iteration: int
    implementation_code: str
    test_code: str
    implementation_filename: str
    test_filename: str
    language: Language
    model_used: str
    raw_response: str
    assumptions: list[str] = Field(default_factory=list)


class RunResult(BaseModel):
    iteration: int
    status: RunStatus
    command_run: str
    stdout: str
    stderr: str
    return_code: int
    tests_passed: int = 0
    tests_failed: int = 0
    tests_total: int = 0
    failure_summary: Optional[str] = None


class GitHubConfig(BaseModel):
    repo: str  # "owner/repo-name"
    base_branch: str = "main"
    pr_method: PRMethod
    token: Optional[str] = None  # required if pr_method == api_token
    labels: list[str] = Field(default_factory=lambda: ["tdd-agent", "auto-generated"])

    @model_validator(mode="after")
    def validate_repo_format(self) -> "GitHubConfig":
        if not re.match(r"^[^/]+/[^/]+$", self.repo):
            raise ValueError(f"github.repo must be in 'owner/repo' format, got: '{self.repo}'")
        return self


class AgentConfig(BaseModel):
    llm: LLMConfig = Field(default_factory=LLMConfig)
    max_iterations: int = 3
    output_dir: Path = Path("./generated")
    github: GitHubConfig
    timeout_seconds: int = 60
    verbose: bool = False

    @model_validator(mode="after")
    def validate_token_when_api_method(self) -> "AgentConfig":
        if self.github.pr_method == PRMethod.API_TOKEN and not self.github.token:
            raise ValueError(
                "github.token (or GITHUB_TOKEN env var) is required when pr_method is 'api_token'"
            )
        return self


class MemoryData(BaseModel):
    corrections: list[str] = Field(default_factory=list)   # hard rules
    patterns: list[str] = Field(default_factory=list)       # behavioral guidance
    project_context: list[str] = Field(default_factory=list)  # grounding facts


class PRResult(BaseModel):
    pr_url: str
    branch_name: str
    pr_number: Optional[int] = None  # available when using api_token method
    method_used: PRMethod


class AgentRun(BaseModel):
    spec: Spec
    iterations: list[tuple[GeneratedOutput, RunResult]] = Field(default_factory=list)
    final_status: Optional[RunStatus] = None
    pr_result: Optional[PRResult] = None
    total_iterations_used: int = 0
    success: bool = False
