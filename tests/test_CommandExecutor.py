"""Tests for CommandExecutor service."""

from lumby.logging import AppLogger
from lumby.services import CommandExecutor


class TestCommandExecutorSuccessfulExecution:
    """Tests for successful command execution."""

    def test_executes_simple_command(self) -> None:
        with AppLogger("test") as logger:
            executor = CommandExecutor(logger)
            result = executor.execute(["echo", "hello"])

            assert result.exit_code == 0
            assert "hello" in result.output
            assert result.succeeded is True

    def test_captures_multiline_output(self) -> None:
        with AppLogger("test") as logger:
            executor = CommandExecutor(logger)
            result = executor.execute(["printf", "line1\\nline2\\nline3"])

            assert result.exit_code == 0
            assert "line1" in result.output
            assert "line2" in result.output
            assert "line3" in result.output

    def test_preserves_command_list(self) -> None:
        with AppLogger("test") as logger:
            executor = CommandExecutor(logger)
            command = ["echo", "arg1", "arg2"]
            result = executor.execute(command)

            assert result.command == ["echo", "arg1", "arg2"]
            assert result.command_string == "echo arg1 arg2"


class TestCommandExecutorFailedExecution:
    """Tests for failed command execution."""

    def test_captures_non_zero_exit_code(self) -> None:
        with AppLogger("test") as logger:
            executor = CommandExecutor(logger)
            result = executor.execute(["false"])

            assert result.exit_code == 1
            assert result.failed is True
            assert result.succeeded is False

    def test_handles_command_not_found(self) -> None:
        with AppLogger("test") as logger:
            executor = CommandExecutor(logger)
            result = executor.execute(["nonexistent-command-xyz"])

            assert result.exit_code == 127
            assert "not found" in result.output.lower()
            assert result.failed is True

    def test_captures_exit_code_from_script(self) -> None:
        with AppLogger("test") as logger:
            executor = CommandExecutor(logger)
            result = executor.execute(["bash", "-c", "exit 42"])

            assert result.exit_code == 42
            assert result.failed is True


class TestCommandExecutorOutputCapture:
    """Tests for output capture during streaming."""

    def test_captures_stdout(self) -> None:
        with AppLogger("test") as logger:
            executor = CommandExecutor(logger)
            result = executor.execute(["echo", "stdout output"])

            assert "stdout output" in result.output

    def test_captures_stderr_merged_with_stdout(self) -> None:
        with AppLogger("test") as logger:
            executor = CommandExecutor(logger)
            result = executor.execute(["bash", "-c", "echo error >&2"])

            assert "error" in result.output

    def test_captures_mixed_stdout_stderr(self) -> None:
        with AppLogger("test") as logger:
            executor = CommandExecutor(logger)
            result = executor.execute(
                ["bash", "-c", "echo stdout; echo stderr >&2; echo more stdout"]
            )

            assert "stdout" in result.output
            assert "stderr" in result.output
            assert "more stdout" in result.output


class TestCommandExecutorDuration:
    """Tests for duration measurement."""

    def test_measures_duration(self) -> None:
        with AppLogger("test") as logger:
            executor = CommandExecutor(logger)
            result = executor.execute(["sleep", "0.1"])

            # Should be at least 100ms
            assert result.duration_ms >= 100
            # But not too much (allow some overhead)
            assert result.duration_ms < 500

    def test_fast_command_has_small_duration(self) -> None:
        with AppLogger("test") as logger:
            executor = CommandExecutor(logger)
            result = executor.execute(["true"])

            # Fast command should be under 100ms
            assert result.duration_ms < 100
