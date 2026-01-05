"""Tests for PromptRenderer service."""

import tempfile
from pathlib import Path

import pytest

from lumby.models import Config
from lumby.services import PromptRenderer


class TestPromptRendererDefaultTemplate:
    """Tests for rendering with default template."""

    def test_renders_default_template(self, tmp_path: Path) -> None:
        default_template = tmp_path / "default.md"
        default_template.write_text(
            "Command: {command}\nExit: {exit_code}\n{output}\n{response_guide}"
        )

        renderer = PromptRenderer(default_template)
        result = renderer.render(
            command="echo hello",
            exit_code=1,
            output="error output",
            response_guide="Be brief",
            config=Config.default(),
        )

        assert "Command: echo hello" in result
        assert "Exit: 1" in result
        assert "error output" in result
        assert "Be brief" in result

    def test_caches_default_template(self, tmp_path: Path) -> None:
        default_template = tmp_path / "default.md"
        default_template.write_text("Original: {command}")

        renderer = PromptRenderer(default_template)

        # First render
        result1 = renderer.render(
            command="cmd1",
            exit_code=0,
            output="",
            response_guide="",
            config=Config.default(),
        )

        # Modify file (shouldn't affect cached template)
        default_template.write_text("Modified: {command}")

        # Second render should use cached version
        result2 = renderer.render(
            command="cmd2",
            exit_code=0,
            output="",
            response_guide="",
            config=Config.default(),
        )

        assert "Original: cmd1" in result1
        assert "Original: cmd2" in result2


class TestPromptRendererCustomTemplateFile:
    """Tests for rendering with custom template file from config."""

    def test_uses_prompt_file_from_config(self, tmp_path: Path) -> None:
        default_template = tmp_path / "default.md"
        default_template.write_text("Default: {command}")

        custom_template = tmp_path / "custom.md"
        custom_template.write_text("Custom: {command} failed with {exit_code}")

        renderer = PromptRenderer(default_template)
        config = Config(prompt_file=custom_template)

        result = renderer.render(
            command="test-cmd",
            exit_code=42,
            output="",
            response_guide="",
            config=config,
        )

        assert "Custom: test-cmd failed with 42" in result
        assert "Default" not in result

    def test_raises_for_missing_custom_template(self, tmp_path: Path) -> None:
        default_template = tmp_path / "default.md"
        default_template.write_text("Default")

        renderer = PromptRenderer(default_template)
        config = Config(prompt_file=Path("/nonexistent/custom.md"))

        with pytest.raises(FileNotFoundError):
            renderer.render(
                command="cmd",
                exit_code=0,
                output="",
                response_guide="",
                config=config,
            )


class TestPromptRendererInlineTemplate:
    """Tests for rendering with inline template from config."""

    def test_uses_inline_template_from_config(self, tmp_path: Path) -> None:
        default_template = tmp_path / "default.md"
        default_template.write_text("Default: {command}")

        renderer = PromptRenderer(default_template)
        config = Config(prompt_template="Inline: {command} => {exit_code}")

        result = renderer.render(
            command="my-command",
            exit_code=127,
            output="not found",
            response_guide="",
            config=config,
        )

        assert "Inline: my-command => 127" in result
        assert "Default" not in result

    def test_inline_template_takes_priority_over_prompt_file(self, tmp_path: Path) -> None:
        default_template = tmp_path / "default.md"
        default_template.write_text("Default")

        custom_file = tmp_path / "custom.md"
        custom_file.write_text("Custom file")

        renderer = PromptRenderer(default_template)
        config = Config(
            prompt_template="Inline wins",
            prompt_file=custom_file,
        )

        result = renderer.render(
            command="cmd",
            exit_code=0,
            output="",
            response_guide="",
            config=config,
        )

        assert "Inline wins" in result
        assert "Default" not in result
        assert "Custom file" not in result


class TestPromptRendererVariableSubstitution:
    """Tests for variable substitution."""

    def test_substitutes_all_variables(self, tmp_path: Path) -> None:
        template = tmp_path / "template.md"
        template.write_text(
            """Command: {command}
Exit Code: {exit_code}
Output: {output}
Guide: {response_guide}"""
        )

        renderer = PromptRenderer(template)
        result = renderer.render(
            command="php artisan test",
            exit_code=1,
            output="FAIL: TestCase::test_something",
            response_guide="Be concise",
            config=Config.default(),
        )

        assert "Command: php artisan test" in result
        assert "Exit Code: 1" in result
        assert "Output: FAIL: TestCase::test_something" in result
        assert "Guide: Be concise" in result

    def test_handles_empty_output(self, tmp_path: Path) -> None:
        template = tmp_path / "template.md"
        template.write_text("Output: [{output}]")

        renderer = PromptRenderer(template)
        result = renderer.render(
            command="cmd",
            exit_code=0,
            output="",
            response_guide="",
            config=Config.default(),
        )

        assert "Output: []" in result

    def test_handles_multiline_output(self, tmp_path: Path) -> None:
        template = tmp_path / "template.md"
        template.write_text("Output:\n{output}")

        renderer = PromptRenderer(template)
        multiline_output = "Line 1\nLine 2\nLine 3"
        result = renderer.render(
            command="cmd",
            exit_code=0,
            output=multiline_output,
            response_guide="",
            config=Config.default(),
        )

        assert "Line 1\nLine 2\nLine 3" in result

    def test_handles_special_characters_in_output(self, tmp_path: Path) -> None:
        template = tmp_path / "template.md"
        template.write_text("{output}")

        renderer = PromptRenderer(template)
        special_output = "Error: $var is {undefined} [1/3]"
        result = renderer.render(
            command="cmd",
            exit_code=1,
            output=special_output,
            response_guide="",
            config=Config.default(),
        )

        assert special_output in result
