#!/usr/bin/env python3
"""
spec-tdd-agent MCP Server

Exposes the agent as a set of tools that Claude Code, Cursor, or any
MCP-compatible host can call natively.

Usage:
    python mcp_server.py              # stdio transport (Claude Code default)
    python mcp_server.py --port 8000  # SSE transport (Cursor / remote)

Register in Claude Code:
    Add to ~/.claude/settings.json under "mcpServers":
    {
      "spec-tdd-agent": {
        "command": "python",
        "args": ["/path/to/spec-tdd-agent/mcp_server.py"]
      }
    }
"""
from __future__ import annotations

import sys
from pathlib import Path

# Load .env if available
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    import mcp.server.stdio
    from mcp.server import Server
    from mcp.server.sse import SseServerTransport
    from mcp.types import TextContent, Tool
except ImportError:
    print(
        "[ERROR] mcp package not found. Install it with: pip install mcp>=1.0.0",
        file=sys.stderr,
    )
    sys.exit(1)

import json
from typing import Any

server = Server("spec-tdd-agent")


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="run_spec",
            description=(
                "Run a spec file through the full TDD pipeline: "
                "generate code + tests → run tests → fix on failure → (optional) open PR. "
                "Returns a summary of the run result."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "spec_path": {
                        "type": "string",
                        "description": "Path to the spec file (.md or .yaml)",
                    },
                    "config_path": {
                        "type": "string",
                        "description": "Path to config.yaml (default: config.yaml in agent directory)",
                        "default": "",
                    },
                    "dry_run": {
                        "type": "boolean",
                        "description": "Generate code but skip tests and PR creation",
                        "default": False,
                    },
                    "no_pr": {
                        "type": "boolean",
                        "description": "Run tests but skip PR creation",
                        "default": True,
                    },
                },
                "required": ["spec_path"],
            },
        ),
        Tool(
            name="list_specs",
            description=(
                "List all spec files (.md and .yaml) in the project's "
                ".spec-tdd/specs/ directory. Walks up from the given path to find "
                "the nearest .spec-tdd/ directory."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "project_path": {
                        "type": "string",
                        "description": "Starting directory (default: current working directory)",
                        "default": ".",
                    },
                },
            },
        ),
        Tool(
            name="remember",
            description=(
                "Save a correction, pattern, or context item to project or global memory. "
                "Memory is injected into every future generation prompt automatically.\n\n"
                "Types:\n"
                "  correction — hard rule, always applied (default)\n"
                "  pattern    — behavioral guidance from past runs\n"
                "  context    — grounding fact about the project"
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": "The correction, pattern, or context to remember",
                    },
                    "memory_type": {
                        "type": "string",
                        "enum": ["correction", "pattern", "context"],
                        "description": "Category of memory entry (default: correction)",
                        "default": "correction",
                    },
                    "scope": {
                        "type": "string",
                        "enum": ["project", "global"],
                        "description": "Save to project memory (default) or global memory",
                        "default": "project",
                    },
                    "project_path": {
                        "type": "string",
                        "description": "Project root directory (default: current working directory)",
                        "default": ".",
                    },
                },
                "required": ["text"],
            },
        ),
        Tool(
            name="show_memory",
            description=(
                "Show all memory entries (corrections, patterns, project context) "
                "loaded for the project. Merges global and project-level memory."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "project_path": {
                        "type": "string",
                        "description": "Starting directory (default: current working directory)",
                        "default": ".",
                    },
                },
            },
        ),
        Tool(
            name="init_project",
            description=(
                "Create the .spec-tdd/ directory structure in the given project directory. "
                "Creates: specs/, generated/, memory.md template, config.yaml template. "
                "Safe to call on an already-initialised project (idempotent)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "project_path": {
                        "type": "string",
                        "description": "Project directory to initialise (default: current working directory)",
                        "default": ".",
                    },
                },
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    try:
        result = _dispatch(name, arguments)
        return [TextContent(type="text", text=result)]
    except Exception as e:
        return [TextContent(type="text", text=f"[ERROR] {e}")]


def _dispatch(name: str, args: dict[str, Any]) -> str:
    if name == "run_spec":
        return _run_spec(
            spec_path=args["spec_path"],
            config_path=args.get("config_path", ""),
            dry_run=args.get("dry_run", False),
            no_pr=args.get("no_pr", True),
        )
    if name == "list_specs":
        return _list_specs(args.get("project_path", "."))
    if name == "remember":
        return _remember(
            text=args["text"],
            memory_type=args.get("memory_type", "correction"),
            scope=args.get("scope", "project"),
            project_path=args.get("project_path", "."),
        )
    if name == "show_memory":
        return _show_memory(args.get("project_path", "."))
    if name == "init_project":
        return _init_project(args.get("project_path", "."))
    raise ValueError(f"Unknown tool: {name}")


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

def _run_spec(spec_path: str, config_path: str, dry_run: bool, no_pr: bool) -> str:
    from core.config_loader import load_config
    from core.spec_parser import parse_spec
    from core.orchestrator import run as orchestrate

    # Resolve config path — look next to mcp_server.py if not specified
    if not config_path:
        config_path = str(Path(__file__).parent / "config.yaml")

    cfg = load_config(Path(config_path))
    parsed_spec = parse_spec(Path(spec_path))

    lines = [
        f"Running spec: {parsed_spec.title}",
        f"Language:     {parsed_spec.language.value}",
        f"Provider:     {cfg.llm.provider}/{cfg.llm.model}",
        f"Requirements: {len(parsed_spec.requirements)}",
    ]

    agent_run = orchestrate(parsed_spec, cfg, dry_run=dry_run, no_pr=no_pr)

    lines.append("")
    if agent_run.success:
        lines.append(f"[PASS] Succeeded in {agent_run.total_iterations_used} iteration(s)")
        if agent_run.pr_result:
            lines.append(f"[PASS] PR created: {agent_run.pr_result.pr_url}")
    else:
        lines.append(f"[FAIL] Failed after {agent_run.total_iterations_used} iteration(s)")
        if agent_run.iterations:
            _, last_result = agent_run.iterations[-1]
            if last_result.failure_summary:
                lines.append(f"       Last failure: {last_result.failure_summary[:300]}")

    return "\n".join(lines)


def _list_specs(project_path: str) -> str:
    from core.project import find_project_root, list_specs

    root = find_project_root(Path(project_path).resolve())
    if root is None:
        return (
            "No .spec-tdd/ directory found. "
            "Run init_project first to set up the project structure."
        )

    specs = list_specs(root)
    if not specs:
        specs_dir = root / ".spec-tdd" / "specs"
        return f"No spec files found in {specs_dir}. Add .md or .yaml files there."

    lines = [f"Specs in {root / '.spec-tdd' / 'specs'} ({len(specs)}):"]
    for p in specs:
        lines.append(f"  {p.name}")
    return "\n".join(lines)


def _remember(text: str, memory_type: str, scope: str, project_path: str) -> str:
    from core.memory import save_correction, save_pattern, save_project_context
    from core.project import find_project_root

    if scope == "global":
        project_root = Path.home() / ".spec-tdd-agent"
        project_root.mkdir(parents=True, exist_ok=True)
    else:
        root = find_project_root(Path(project_path).resolve())
        project_root = (root / ".spec-tdd") if root else None

    if memory_type == "pattern":
        saved = save_pattern(text, project_root=project_root)
        label = "pattern"
    elif memory_type == "context":
        saved = save_project_context(text, project_root=project_root)
        label = "project context"
    else:
        saved = save_correction(text, project_root=project_root)
        label = "correction"

    return f"Saved {label} to {saved}\nEntry: {text}"


def _show_memory(project_path: str) -> str:
    from core.memory import load_memory_structured
    from core.project import find_project_root

    root = find_project_root(Path(project_path).resolve())
    project_root = (root / ".spec-tdd") if root else None
    memory = load_memory_structured(project_root)

    if not memory.corrections and not memory.patterns and not memory.project_context:
        return "No memory entries found. Use 'remember' to add corrections, patterns, or context."

    lines: list[str] = []
    if memory.corrections:
        lines.append(f"Corrections ({len(memory.corrections)}):")
        for c in memory.corrections:
            lines.append(f"  - {c}")
    if memory.patterns:
        lines.append(f"Patterns ({len(memory.patterns)}):")
        for p in memory.patterns:
            lines.append(f"  - {p}")
    if memory.project_context:
        lines.append(f"Project Context ({len(memory.project_context)}):")
        for ctx in memory.project_context:
            lines.append(f"  - {ctx}")
    return "\n".join(lines)


def _init_project(project_path: str) -> str:
    from core.project import init_project

    path = Path(project_path).resolve()
    dirs = init_project(path)
    return (
        f"Initialised .spec-tdd/ in: {path}\n"
        f"  specs/     → {dirs.specs_dir}\n"
        f"  generated/ → {dirs.generated_dir}\n"
        f"  memory.md  → {dirs.memory_path}\n"
        f"  config.yaml→ {dirs.config_path}\n\n"
        "Put spec files (.md or .yaml) in .spec-tdd/specs/\n"
        "Add .spec-tdd/generated/ to your .gitignore"
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    import argparse
    import asyncio

    parser = argparse.ArgumentParser(description="spec-tdd-agent MCP server")
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Run SSE transport on this port (omit for stdio transport)",
    )
    args = parser.parse_args()

    if args.port:
        # SSE transport — for Cursor / remote / HTTP clients
        import uvicorn
        from starlette.applications import Starlette
        from starlette.routing import Route

        sse = SseServerTransport("/messages/")

        async def handle_sse(request):
            async with sse.connect_sse(
                request.scope, request.receive, request._send
            ) as streams:
                await server.run(
                    streams[0], streams[1], server.create_initialization_options()
                )

        app = Starlette(routes=[Route("/sse", endpoint=handle_sse)])
        print(f"[INFO] MCP SSE server running on http://localhost:{args.port}/sse")
        uvicorn.run(app, host="0.0.0.0", port=args.port)
    else:
        # stdio transport — default for Claude Code
        print("[INFO] MCP stdio server running (waiting for Claude Code connection)")
        asyncio.run(
            mcp.server.stdio.stdio_server(server)
        )


if __name__ == "__main__":
    main()
