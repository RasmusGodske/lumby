"""Tests for CLI entry point."""

from pathlib import Path

import pytest

from lumby.cli import build_cli_overrides, parse_args


class TestParseArgs:
    """Tests for argument parsing."""

    def test_parses_command_after_separator(self) -> None:
        args, command = parse_args(["--", "echo", "hello"])

        assert command == ["echo", "hello"]

    def test_parses_lumby_args_before_separator(self) -> None:
        args, command = parse_args(["--log-level", "debug", "--", "make", "test"])

        assert args.log_level == "debug"
        assert command == ["make", "test"]

    def test_handles_no_separator(self) -> None:
        args, command = parse_args(["echo", "hello"])

        assert command == ["echo", "hello"]

    def test_handles_empty_command(self) -> None:
        args, command = parse_args(["--log-level", "debug", "--"])

        assert args.log_level == "debug"
        assert command == []

    def test_parses_config_path(self) -> None:
        args, command = parse_args(["--config", "/path/to/config.json", "--", "test"])

        assert args.config == Path("/path/to/config.json")
        assert command == ["test"]

    def test_parses_log_file(self) -> None:
        args, command = parse_args(["--log-file", "/tmp/lumby.log", "--", "test"])

        assert args.log_file == Path("/tmp/lumby.log")

    def test_parses_response_guide(self) -> None:
        args, command = parse_args(["--response-guide", "Be brief", "--", "test"])

        assert args.response_guide == "Be brief"

    def test_parses_prompt_file(self) -> None:
        args, command = parse_args(["--prompt-file", "/path/to/prompt.md", "--", "test"])

        assert args.prompt_file == Path("/path/to/prompt.md")

    def test_parses_verbose_flag(self) -> None:
        args, command = parse_args(["--verbose", "--", "test"])

        assert args.verbose is True

    def test_default_log_level_is_info(self) -> None:
        args, command = parse_args(["--", "test"])

        assert args.log_level == "info"

    def test_all_log_levels_valid(self) -> None:
        for level in ["debug", "info", "warning", "error"]:
            args, _ = parse_args(["--log-level", level, "--", "test"])
            assert args.log_level == level


class TestBuildCliOverrides:
    """Tests for building CLI overrides dictionary."""

    def test_builds_empty_for_defaults(self) -> None:
        args, _ = parse_args(["--", "test"])
        overrides = build_cli_overrides(args)

        # Default log_level "info" should not be in overrides
        assert "log_level" not in overrides

    def test_includes_log_file(self) -> None:
        args, _ = parse_args(["--log-file", "/tmp/test.log", "--", "test"])
        overrides = build_cli_overrides(args)

        assert overrides["log_file"] == Path("/tmp/test.log")

    def test_includes_non_default_log_level(self) -> None:
        args, _ = parse_args(["--log-level", "debug", "--", "test"])
        overrides = build_cli_overrides(args)

        assert overrides["log_level"] == "debug"

    def test_includes_response_guide(self) -> None:
        args, _ = parse_args(["--response-guide", "Custom guide", "--", "test"])
        overrides = build_cli_overrides(args)

        assert overrides["response_guide"] == "Custom guide"

    def test_includes_prompt_file(self) -> None:
        args, _ = parse_args(["--prompt-file", "/path/prompt.md", "--", "test"])
        overrides = build_cli_overrides(args)

        assert overrides["prompt_file"] == Path("/path/prompt.md")

    def test_verbose_sets_detailed_response_guide(self) -> None:
        args, _ = parse_args(["--verbose", "--", "test"])
        overrides = build_cli_overrides(args)

        assert "detailed" in str(overrides.get("response_guide", "")).lower()

    def test_verbose_overrides_response_guide(self) -> None:
        args, _ = parse_args(["--verbose", "--response-guide", "short", "--", "test"])
        overrides = build_cli_overrides(args)

        # Verbose should override the custom response guide
        assert "detailed" in str(overrides.get("response_guide", "")).lower()


class TestCliIntegration:
    """Integration tests for CLI."""

    def test_successful_command_returns_zero(self) -> None:
        from lumby.cli import main
        import sys

        original_argv = sys.argv
        try:
            sys.argv = ["lumby", "--", "true"]
            exit_code = main()
            assert exit_code == 0
        finally:
            sys.argv = original_argv

    def test_failed_command_returns_nonzero(self) -> None:
        from lumby.cli import main
        import sys

        original_argv = sys.argv
        try:
            sys.argv = ["lumby", "--", "false"]
            # This would normally trigger diagnosis, but since we don't have
            # Claude SDK configured, it will handle the error gracefully
            exit_code = main()
            assert exit_code != 0
        finally:
            sys.argv = original_argv

    def test_no_command_returns_error(self) -> None:
        from lumby.cli import main
        import sys

        original_argv = sys.argv
        try:
            sys.argv = ["lumby", "--"]
            exit_code = main()
            assert exit_code == 1
        finally:
            sys.argv = original_argv

    def test_echo_command_works(self) -> None:
        from lumby.cli import main
        import sys

        original_argv = sys.argv
        try:
            sys.argv = ["lumby", "--", "echo", "hello"]
            exit_code = main()
            assert exit_code == 0
        finally:
            sys.argv = original_argv
