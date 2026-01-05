"""Tests for Config data model."""

from pathlib import Path

from lumby.models import Config


class TestConfigDefault:
    """Tests for Config.default() factory."""

    def test_creates_config_with_default_values(self) -> None:
        config = Config.default()

        assert config.log_file is None
        assert config.log_level == "info"
        assert config.response_guide == "Be concise, around 2-3 sentences"
        assert config.prompt_template is None
        assert config.prompt_file is None


class TestConfigMergeWith:
    """Tests for Config.merge_with() method."""

    def test_other_non_none_values_take_precedence(self) -> None:
        base = Config(
            log_file=Path("/base/log"),
            log_level="debug",
            response_guide="base guide",
            prompt_template="base template",
            prompt_file=Path("/base/prompt.md"),
        )
        other = Config(
            log_file=Path("/other/log"),
            log_level="error",
            response_guide="other guide",
            prompt_template="other template",
            prompt_file=Path("/other/prompt.md"),
        )

        result = base.merge_with(other)

        assert result.log_file == Path("/other/log")
        assert result.log_level == "error"
        assert result.response_guide == "other guide"
        assert result.prompt_template == "other template"
        assert result.prompt_file == Path("/other/prompt.md")

    def test_base_values_used_when_other_has_defaults(self) -> None:
        base = Config(
            log_file=Path("/base/log"),
            log_level="debug",
            response_guide="base guide",
            prompt_template="base template",
            prompt_file=Path("/base/prompt.md"),
        )
        other = Config.default()

        result = base.merge_with(other)

        assert result.log_file == Path("/base/log")
        assert result.log_level == "debug"
        assert result.response_guide == "base guide"
        assert result.prompt_template == "base template"
        assert result.prompt_file == Path("/base/prompt.md")

    def test_partial_override(self) -> None:
        base = Config(
            log_file=Path("/base/log"),
            log_level="debug",
            response_guide="base guide",
        )
        other = Config(
            log_file=Path("/other/log"),
            # log_level keeps default, so base wins
            # response_guide keeps default, so base wins
        )

        result = base.merge_with(other)

        assert result.log_file == Path("/other/log")
        assert result.log_level == "debug"
        assert result.response_guide == "base guide"
