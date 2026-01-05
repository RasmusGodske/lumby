"""Tests for CommandResult data model."""

from lumby.models import CommandResult


class TestCommandResultProperties:
    """Tests for CommandResult properties."""

    def test_succeeded_is_true_when_exit_code_zero(self) -> None:
        result = CommandResult(
            command=["echo", "hello"],
            exit_code=0,
            output="hello\n",
            duration_ms=100,
        )

        assert result.succeeded is True
        assert result.failed is False

    def test_failed_is_true_when_exit_code_nonzero(self) -> None:
        result = CommandResult(
            command=["false"],
            exit_code=1,
            output="",
            duration_ms=50,
        )

        assert result.succeeded is False
        assert result.failed is True

    def test_failed_with_various_exit_codes(self) -> None:
        for exit_code in [1, 2, 127, 255, -1]:
            result = CommandResult(
                command=["some", "command"],
                exit_code=exit_code,
                output="error",
                duration_ms=10,
            )
            assert result.failed is True
            assert result.succeeded is False

    def test_command_string_joins_parts(self) -> None:
        result = CommandResult(
            command=["php", "artisan", "test", "--parallel"],
            exit_code=0,
            output="",
            duration_ms=1000,
        )

        assert result.command_string == "php artisan test --parallel"

    def test_command_string_with_single_command(self) -> None:
        result = CommandResult(
            command=["ls"],
            exit_code=0,
            output="file1.txt\nfile2.txt\n",
            duration_ms=5,
        )

        assert result.command_string == "ls"

    def test_command_string_empty_list(self) -> None:
        result = CommandResult(
            command=[],
            exit_code=0,
            output="",
            duration_ms=0,
        )

        assert result.command_string == ""
