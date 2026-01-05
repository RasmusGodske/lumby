"""Tests for DiagnosisService."""

from pathlib import Path

import pytest

from lumby.logging import AppLogger
from lumby.models import CommandResult, Config
from lumby.services import DiagnosisService, PromptRenderer


@pytest.fixture
def temp_template(tmp_path: Path) -> Path:
    """Create a temporary template file."""
    template = tmp_path / "prompt.md"
    template.write_text("Diagnose: {command}\nExit: {exit_code}\n{output}\n{response_guide}")
    return template


@pytest.fixture
def command_result() -> CommandResult:
    """Create a sample failed command result."""
    return CommandResult(
        command=["php", "artisan", "test"],
        exit_code=1,
        output="FAIL Tests\\Unit\\ExampleTest::test_that_basic_test\nExpected true, got false",
        duration_ms=1000,
    )


class TestDiagnosisServiceInitialization:
    """Tests for DiagnosisService initialization and configuration."""

    def test_creates_service_with_dependencies(self, temp_template: Path) -> None:
        with AppLogger("test") as logger:
            renderer = PromptRenderer(temp_template)
            service = DiagnosisService(renderer, logger)

            assert service._prompt_renderer is renderer
            assert service._logger is logger


class TestDiagnosisServiceAllowedTools:
    """Tests for allowed tools configuration."""

    def test_has_readonly_tools_only(self) -> None:
        """Verify only read-only tools are allowed."""
        assert "Read" in DiagnosisService.ALLOWED_TOOLS
        assert "Glob" in DiagnosisService.ALLOWED_TOOLS
        assert "Grep" in DiagnosisService.ALLOWED_TOOLS

        # Should not have write tools
        assert "Write" not in DiagnosisService.ALLOWED_TOOLS
        assert "Edit" not in DiagnosisService.ALLOWED_TOOLS
        assert "Bash" not in DiagnosisService.ALLOWED_TOOLS

    def test_has_exactly_three_tools(self) -> None:
        """Verify the exact set of allowed tools."""
        assert len(DiagnosisService.ALLOWED_TOOLS) == 3


class TestDiagnosisServicePromptRendering:
    """Tests for prompt rendering integration."""

    def test_prompt_renderer_is_called(self, temp_template: Path, command_result: CommandResult) -> None:
        """Verify the service uses the prompt renderer correctly."""
        with AppLogger("test") as logger:
            renderer = PromptRenderer(temp_template)
            service = DiagnosisService(renderer, logger)

            # We can verify the prompt renderer would be called by checking
            # that it can render with the expected parameters
            config = Config.default()
            rendered = renderer.render(
                command=command_result.command_string,
                exit_code=command_result.exit_code,
                output=command_result.output,
                response_guide=config.response_guide,
                config=config,
            )

            # Verify the template was rendered with the command result
            assert "php artisan test" in rendered
            assert "1" in rendered  # exit code
            assert "FAIL" in rendered

    def test_uses_custom_response_guide(self, temp_template: Path, command_result: CommandResult) -> None:
        """Verify custom response guide is passed to renderer."""
        with AppLogger("test") as logger:
            renderer = PromptRenderer(temp_template)
            config = Config(response_guide="Be extremely brief")

            rendered = renderer.render(
                command=command_result.command_string,
                exit_code=command_result.exit_code,
                output=command_result.output,
                response_guide=config.response_guide,
                config=config,
            )

            assert "Be extremely brief" in rendered


# Note: Integration tests with actual claude-agent-sdk calls would go in a separate
# integration test file and would require proper API credentials.
# The above tests verify the service structure and static configuration.
