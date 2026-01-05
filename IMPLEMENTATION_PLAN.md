# Lumby - Implementation Plan

### Completion Promise

When ALL tasks are complete and verified, output exactly:

```
LUMBY_IMPLEMENTATION_COMPLETE
```

This signals the Ralph Wiggum loop to end.

### Before You Start

**Read these files first to understand what you're building:**

1. `docs/why-lumby.md` - The problem we're solving and why this tool exists
2. `docs/how-it-works.md` - High-level flow of how lumby works
3. `README.md` - Usage examples and configuration options

### Critical Instructions

1. **Update the todo list as you go** - After completing each task, edit this file and change `[ ]` to `[x]` for that task
2. **Verify before marking complete** - Run the verification command for each task before marking it done
3. **Commit at the end of each phase** - After completing all tasks in a phase, commit with message: `Phase N: <description>`
4. **Work sequentially** - Complete phases in order; later phases depend on earlier ones
5. **If stuck, document it** - Add notes to this file about blockers before moving on

### Files Already Created

Some files have been created to help you get started:

- `README.md` - User documentation with usage examples
- `docs/why-lumby.md` - Why this tool exists, the problem it solves
- `docs/how-it-works.md` - High-level explanation of the flow
- `prompts/default.md` - Default prompt template for AI diagnosis

You still need to create `src/`, `tests/`, and `pyproject.toml`.

---

## Overview

**Lumby** is a CLI tool that wraps shell commands, streams output live, and provides AI-powered diagnosis when commands fail.

Named after Lumbridge in Old School RuneScape - where you respawn after death with knowledge of what killed you.

### Independent Package

**Important:** Lumby is an **independent package** that will eventually live in its own repository. It is currently being developed within this project for convenience (easy to test with real commands), but it has no dependencies on this project.

The package lives at the **project root** (`lumby/`), not in `devtools/`, to emphasize its independence.

When complete, it can be:
- Published to PyPI as `lumby`
- Moved to its own Git repository
- Used in any project via `pip install lumby`

### The Problem

When Claude Code runs tests or commands that fail, it spends significant context window tokens trying to diagnose what went wrong. This fills up the context faster than necessary.

### The Solution

`lumby` wraps any command and:
1. Streams output live (user sees progress in real-time)
2. Captures the full output
3. On failure (non-zero exit code), calls Claude via `claude-agent-sdk` to diagnose the issue
4. Returns a concise diagnosis alongside the original output
5. Returns the original exit code

This means when Claude Code uses `lumby`, it gets pre-analyzed failures, reducing the tokens needed to understand what went wrong.

### Usage Examples

```bash
# Basic usage - wraps any command
lumby -- php artisan test --parallel

# With configuration
lumby --log-level=debug -- npm run build
lumby --config=./lumby.json -- ./vendor/bin/phpstan
lumby --response-guide="Keep it under 2 sentences" -- make test

# In bash wrapper scripts
lumby -- php artisan test "$@"
```

---

## Architecture

### Package Structure

```
lumby/                          # Lives at project root (independent package)
├── pyproject.toml              # Package config, CLI entry point
├── README.md                   # Usage documentation
├── prompts/
│   └── default.md              # Default diagnosis prompt template
├── src/
│   └── lumby/                  # Package (only place branding appears)
│       ├── __init__.py
│       ├── cli.py              # CLI entry point
│       │
│       ├── models/
│       │   ├── __init__.py
│       │   ├── Config.py
│       │   ├── CommandResult.py
│       │   └── DiagnosisResult.py
│       │
│       ├── services/
│       │   ├── __init__.py
│       │   ├── CommandExecutor.py
│       │   ├── DiagnosisService.py
│       │   ├── PromptRenderer.py
│       │   └── ConfigLoader.py
│       │
│       └── logging/
│           ├── __init__.py
│           └── AppLogger.py
│
└── tests/
    ├── __init__.py
    ├── test_Config.py
    ├── test_CommandExecutor.py
    ├── test_PromptRenderer.py
    ├── test_ConfigLoader.py
    └── test_cli.py
```

### Key Design Principles

1. **Branding only at entry points** - "lumby" only appears in package name and CLI, not internal classes
2. **Dependency injection** - Services receive dependencies via constructor
3. **Dataclasses for models** - All data containers use `@dataclass`
4. **Type hints everywhere** - Full type annotations on all functions
5. **Single class per file** - Following Python conventions from `.claude/rules/python/`

---

## Models (Dataclasses)

### Config

```python
# src/lumby/models/Config.py
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

LogLevel = Literal["debug", "info", "warning", "error"]

@dataclass
class Config:
    """Configuration for the command wrapper."""

    log_file: Path | None = None
    log_level: LogLevel = "info"
    response_guide: str = "Be concise, around 2-3 sentences"
    prompt_template: str | None = None  # Inline template string
    prompt_file: Path | None = None      # Or path to template file

    @classmethod
    def default(cls) -> "Config":
        """Create default configuration."""
        return cls()

    def merge_with(self, other: "Config") -> "Config":
        """Merge with another config (other takes precedence for non-None values)."""
        return Config(
            log_file=other.log_file if other.log_file is not None else self.log_file,
            log_level=other.log_level if other.log_level != "info" else self.log_level,
            response_guide=other.response_guide if other.response_guide != "Be concise, around 2-3 sentences" else self.response_guide,
            prompt_template=other.prompt_template if other.prompt_template is not None else self.prompt_template,
            prompt_file=other.prompt_file if other.prompt_file is not None else self.prompt_file,
        )
```

### CommandResult

```python
# src/lumby/models/CommandResult.py
from dataclasses import dataclass

@dataclass
class CommandResult:
    """Result of executing a command."""

    command: list[str]
    exit_code: int
    output: str
    duration_ms: int

    @property
    def succeeded(self) -> bool:
        """Check if command succeeded (exit code 0)."""
        return self.exit_code == 0

    @property
    def failed(self) -> bool:
        """Check if command failed (non-zero exit code)."""
        return self.exit_code != 0

    @property
    def command_string(self) -> str:
        """Get command as a single string."""
        return " ".join(self.command)
```

### DiagnosisResult

```python
# src/lumby/models/DiagnosisResult.py
from dataclasses import dataclass

@dataclass
class DiagnosisResult:
    """Result of AI diagnosis."""

    diagnosis: str
    input_tokens: int
    output_tokens: int
    duration_ms: int
```

---

## Services

### CommandExecutor

Executes commands with live output streaming while capturing for later diagnosis.

**Key requirements:**
- Stream stdout/stderr to terminal in real-time
- Capture full output for diagnosis
- Handle binary output gracefully
- Measure execution duration
- Return CommandResult

```python
# src/lumby/services/CommandExecutor.py
class CommandExecutor:
    """Executes commands with live output streaming."""

    def __init__(self, logger: AppLogger) -> None:
        self._logger = logger

    def execute(self, command: list[str]) -> CommandResult:
        """
        Execute command with live streaming output.

        Streams output to terminal in real-time while capturing
        the full output for potential diagnosis.
        """
        ...
```

### DiagnosisService

Provides AI-powered diagnosis using Claude Agent SDK.

**Key requirements:**
- Use `claude-agent-sdk` for AI queries
- Allow read-only tools (Read, Glob, Grep) for context gathering
- Respect response_guide for output length
- Track token usage

```python
# src/lumby/services/DiagnosisService.py
class DiagnosisService:
    """Provides AI-powered diagnosis of command failures."""

    def __init__(
        self,
        prompt_renderer: PromptRenderer,
        logger: AppLogger,
    ) -> None:
        self._prompt_renderer = prompt_renderer
        self._logger = logger

    async def diagnose(self, result: CommandResult, config: Config) -> DiagnosisResult:
        """
        Analyze a failed command and return diagnosis.

        Uses Claude Agent SDK to analyze the failure and provide
        actionable diagnosis.
        """
        ...
```

### PromptRenderer

Renders prompt templates with variable substitution.

**Template variables:**
- `{command}` - The command that was run
- `{exit_code}` - The exit code
- `{output}` - The captured output
- `{response_guide}` - The response guideline

```python
# src/lumby/services/PromptRenderer.py
class PromptRenderer:
    """Renders prompt templates with variable substitution."""

    def __init__(self, default_template_path: Path) -> None:
        self._default_template_path = default_template_path
        self._cached_template: str | None = None

    def render(
        self,
        command: str,
        exit_code: int,
        output: str,
        response_guide: str,
        config: Config,
    ) -> str:
        """Render prompt template with command result data."""
        ...
```

### ConfigLoader

Loads configuration from multiple sources with priority: CLI > file > env > defaults.

```python
# src/lumby/services/ConfigLoader.py
class ConfigLoader:
    """Loads configuration from multiple sources."""

    def load(
        self,
        cli_config_path: Path | None = None,
        cli_overrides: dict | None = None,
    ) -> Config:
        """
        Load configuration with priority: CLI > file > env > defaults.
        """
        ...

    def _load_from_file(self, path: Path) -> Config:
        """Load config from JSON file."""
        ...

    def _load_from_env(self) -> Config:
        """Load config from environment variables."""
        ...
```

### AppLogger

Structured logging service.

```python
# src/lumby/logging/AppLogger.py
class AppLogger:
    """Structured logging service."""

    def __init__(
        self,
        name: str,
        log_file: Path | None = None,
        log_level: str = "info",
    ) -> None:
        ...

    def debug(self, message: str, **kwargs) -> None: ...
    def info(self, message: str, **kwargs) -> None: ...
    def warning(self, message: str, **kwargs) -> None: ...
    def error(self, message: str, **kwargs) -> None: ...
```

---

## CLI

The CLI uses `--` as separator between lumby flags and the wrapped command.

```python
# src/lumby/cli.py
def parse_args(argv: list[str]) -> tuple[Namespace, list[str]]:
    """
    Parse CLI arguments.

    Everything before '--' is for lumby, everything after is the command.
    """
    ...

def main() -> int:
    """Main entry point."""
    ...

# Entry point for: lumby -- command
def run() -> None:
    """CLI entry point."""
    sys.exit(main())
```

**CLI flags:**
- `--config PATH` - Path to JSON config file
- `--log-file PATH` - Path to log file
- `--log-level LEVEL` - Log level (debug, info, warning, error)
- `--response-guide TEXT` - Response guideline for AI
- `--prompt-file PATH` - Path to custom prompt template
- `--verbose` - Shortcut for detailed diagnosis

---

## Default Prompt Template

```markdown
# prompts/default.md

You are analyzing a failed command execution. Your task is to identify the root cause and suggest a fix.

## Command
```
{command}
```

## Exit Code
{exit_code}

## Output
```
{output}
```

## Response Guidelines
{response_guide}

## Instructions
1. Identify the primary error or failure from the output
2. Determine the most likely root cause
3. Suggest a specific, actionable fix

Focus on the most important issue. Do not explain what the command does - the user already knows.
```

---

## Configuration File Format

```json
{
  "log_file": "/tmp/lumby.log",
  "log_level": "info",
  "response_guide": "Keep it under 3 sentences",
  "prompt_file": "./custom-prompt.md"
}
```

Or with inline template:

```json
{
  "log_level": "debug",
  "prompt_template": "Command `{command}` failed with exit code {exit_code}.\n\nOutput:\n{output}\n\n{response_guide}"
}
```

---

## Environment Variables

- `LUMBY_LOG_FILE` - Path to log file
- `LUMBY_LOG_LEVEL` - Log level
- `LUMBY_RESPONSE_GUIDE` - Response guideline
- `LUMBY_PROMPT_FILE` - Path to prompt template

---

## pyproject.toml

```toml
[project]
name = "lumby"
version = "0.1.0"
description = "Smart command wrapper with AI-powered failure diagnosis"
requires-python = ">=3.11"
dependencies = [
    "claude-agent-sdk>=0.1.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "mypy>=1.0",
    "ruff>=0.1",
]

[project.scripts]
lumby = "lumby.cli:run"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/lumby"]

[tool.mypy]
python_version = "3.11"
strict = true
warn_return_any = true
warn_unused_configs = true

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "N", "W", "UP"]

[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"
```

---

## Verification Commands

After each task, verify your work:

```bash
# Type checking
cd lumby && mypy src/

# Linting
cd lumby && ruff check src/

# Run tests
cd lumby && pytest -v

# Test CLI manually
cd lumby && pip install -e . && lumby -- echo "hello"
cd lumby && lumby -- python -c "import sys; sys.exit(1)"
```

---

## Implementation Todo List

Mark each task as complete by changing `[ ]` to `[x]` when done.

### Phase 1: Package Foundation

- [x] **1.1** Create directory structure (`lumby/src/lumby/`, `tests/`)
- [x] **1.2** Create `pyproject.toml` with dependencies and CLI entry point
- [x] **1.3** Create `prompts/default.md` with default prompt template *(already exists)*
- [x] **1.4** Create `src/lumby/__init__.py` with version
- [x] **1.5** Verify: `cd lumby && pip install -e .` works (using uv venv)
- [x] **1.6** Commit: `git add -A && git commit -m "Phase 1: Package foundation"`

### Phase 2: Models

- [x] **2.1** Create `models/__init__.py` with exports
- [x] **2.2** Create `models/Config.py` dataclass with all fields
- [x] **2.3** Create `models/CommandResult.py` dataclass
- [x] **2.4** Create `models/DiagnosisResult.py` dataclass
- [x] **2.5** Create `tests/test_Config.py` with tests for Config
- [x] **2.6** Create `tests/test_CommandResult.py` with tests
- [x] **2.7** Verify: `cd lumby && pytest tests/test_Config.py tests/test_CommandResult.py -v`
- [x] **2.8** Verify: `cd lumby && mypy src/lumby/models/`
- [x] **2.9** Commit: `git add -A && git commit -m "Phase 2: Models"`

### Phase 3: Logging

- [x] **3.1** Create `logging/__init__.py` with exports
- [x] **3.2** Create `logging/AppLogger.py` with structured logging
- [x] **3.3** Create `tests/test_AppLogger.py` with tests
- [x] **3.4** Verify: `cd lumby && pytest tests/test_AppLogger.py -v`
- [x] **3.5** Verify: `cd lumby && mypy src/lumby/logging/`
- [x] **3.6** Commit: `git add -A && git commit -m "Phase 3: Logging"`

### Phase 4: Services - ConfigLoader

- [x] **4.1** Create `services/__init__.py` with exports
- [x] **4.2** Create `services/ConfigLoader.py`
- [x] **4.3** Create `tests/test_ConfigLoader.py` with tests for:
  - Loading from JSON file
  - Loading from environment variables
  - Merging with priority (CLI > file > env > defaults)
- [x] **4.4** Verify: `cd lumby && pytest tests/test_ConfigLoader.py -v`
- [x] **4.5** Verify: `cd lumby && mypy src/lumby/services/ConfigLoader.py`
- [x] **4.6** Commit: `git add -A && git commit -m "Phase 4: ConfigLoader service"`

### Phase 5: Services - PromptRenderer

- [x] **5.1** Create `services/PromptRenderer.py`
- [x] **5.2** Create `tests/test_PromptRenderer.py` with tests for:
  - Rendering default template
  - Rendering custom template from file
  - Rendering inline template from config
  - All template variables substituted correctly
- [x] **5.3** Verify: `cd lumby && pytest tests/test_PromptRenderer.py -v`
- [x] **5.4** Verify: `cd lumby && mypy src/lumby/services/PromptRenderer.py`
- [x] **5.5** Commit: `git add -A && git commit -m "Phase 5: PromptRenderer service"`

### Phase 6: Services - CommandExecutor

- [x] **6.1** Create `services/CommandExecutor.py` with live streaming
- [x] **6.2** Create `tests/test_CommandExecutor.py` with tests for:
  - Successful command execution
  - Failed command execution (non-zero exit)
  - Output capture while streaming
  - Duration measurement
- [x] **6.3** Verify: `cd lumby && pytest tests/test_CommandExecutor.py -v`
- [x] **6.4** Verify: `cd lumby && mypy src/lumby/services/CommandExecutor.py`
- [x] **6.5** Commit: `git add -A && git commit -m "Phase 6: CommandExecutor service"`

### Phase 7: Services - DiagnosisService

- [x] **7.1** Create `services/DiagnosisService.py` using claude-agent-sdk
- [x] **7.2** Create `tests/test_DiagnosisService.py` with tests (mock the SDK)
- [x] **7.3** Verify: `cd lumby && pytest tests/test_DiagnosisService.py -v`
- [x] **7.4** Verify: `cd lumby && mypy src/lumby/services/DiagnosisService.py`
- [x] **7.5** Commit: `git add -A && git commit -m "Phase 7: DiagnosisService"`

### Phase 8: CLI

- [x] **8.1** Create `cli.py` with argument parsing and main logic
- [x] **8.2** Create `tests/test_cli.py` with tests for:
  - Argument parsing (flags before `--`, command after)
  - Integration test with simple command
- [x] **8.3** Verify: `cd lumby && pytest tests/test_cli.py -v`
- [x] **8.4** Verify: `cd lumby && mypy src/lumby/cli.py`
- [x] **8.5** Commit: `git add -A && git commit -m "Phase 8: CLI entry point"`

### Phase 9: Integration & Polish

- [x] **9.1** Run full type checking: `cd lumby && mypy src/`
- [x] **9.2** Run full linting: `cd lumby && ruff check src/`
- [x] **9.3** Run all tests: `cd lumby && pytest -v`
- [x] **9.4** Manual test: `lumby -- echo "success"`
- [x] **9.5** Manual test: `lumby -- python -c "print('fail'); import sys; sys.exit(1)"`
- [x] **9.6** Create README.md with usage examples *(already exists)*
- [x] **9.7** Commit: `git add -A && git commit -m "Phase 9: Integration and polish"`

### Phase 10: Update Bash Wrappers

- [x] **10.1** Update `devtools/run-php-tests.sh` to use lumby
- [x] **10.2** Update `devtools/run-phpstan.sh` to use lumby
- [x] **10.3** Update `devtools/run-e2e-tests.sh` to use lumby
- [x] **10.4** Test each wrapper script works correctly
- [x] **10.5** Commit: `git add -A && git commit -m "Phase 10: Bash wrapper integration"`

---

## Notes for Implementation

### Live Streaming Output

Use subprocess with line-buffered output:

```python
import subprocess
import sys
import time

def execute_with_streaming(command: list[str]) -> tuple[int, str, int]:
    captured_lines: list[str] = []
    start_time = time.monotonic()

    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    for line in process.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
        captured_lines.append(line)

    process.wait()
    duration_ms = int((time.monotonic() - start_time) * 1000)

    return process.returncode, "".join(captured_lines), duration_ms
```

### Claude Agent SDK Usage

Reference `devtools/code-reviewer/src/services/CodeReviewService.py` for patterns:

```python
from claude_agent_sdk import ClaudeAgentOptions, query, AssistantMessage, TextBlock

async def diagnose(prompt: str) -> str:
    options = ClaudeAgentOptions(
        max_turns=3,
        allowed_tools=["Read", "Glob", "Grep"],
    )

    texts: list[str] = []
    async for message in query(prompt=prompt, options=options):
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    texts.append(block.text)

    return "\n".join(texts)
```

### Testing Async Code

Use pytest-asyncio:

```python
import pytest

@pytest.mark.asyncio
async def test_diagnosis_service():
    # Mock the claude-agent-sdk
    ...
```

---

## Success Criteria

The implementation is complete when:

1. All todo items are checked off `[x]`
2. `mypy src/` passes with no errors
3. `ruff check src/` passes with no errors
4. `pytest -v` passes all tests
5. `lumby -- echo "hello"` works and shows output
6. `lumby -- false` (a command that fails) triggers AI diagnosis
7. All three bash wrapper scripts use lumby

---

## When Complete

After verifying all success criteria, output:

```
LUMBY_IMPLEMENTATION_COMPLETE
```
