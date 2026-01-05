"""Tests for ConfigLoader service."""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from lumby.models import Config
from lumby.services import ConfigLoader


class TestConfigLoaderFromFile:
    """Tests for loading config from JSON file."""

    def test_loads_all_fields_from_json(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(
                {
                    "log_file": "/tmp/test.log",
                    "log_level": "debug",
                    "response_guide": "Be very brief",
                    "prompt_template": "Custom template: {command}",
                    "prompt_file": "/custom/prompt.md",
                },
                f,
            )
            config_path = Path(f.name)

        try:
            loader = ConfigLoader()
            config = loader.load(cli_config_path=config_path)

            assert config.log_file == Path("/tmp/test.log")
            assert config.log_level == "debug"
            assert config.response_guide == "Be very brief"
            assert config.prompt_template == "Custom template: {command}"
            assert config.prompt_file == Path("/custom/prompt.md")
        finally:
            config_path.unlink()

    def test_raises_for_missing_file(self) -> None:
        loader = ConfigLoader()

        with pytest.raises(FileNotFoundError):
            loader.load(cli_config_path=Path("/nonexistent/config.json"))

    def test_partial_config_merges_with_defaults(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump({"log_level": "debug"}, f)
            config_path = Path(f.name)

        try:
            loader = ConfigLoader()
            config = loader.load(cli_config_path=config_path)

            assert config.log_level == "debug"
            assert config.log_file is None  # Default
            assert config.response_guide == "Be concise, around 2-3 sentences"  # Default
        finally:
            config_path.unlink()


class TestConfigLoaderFromEnv:
    """Tests for loading config from environment variables."""

    def test_loads_from_environment_variables(self) -> None:
        env_vars = {
            "LUMBY_LOG_FILE": "/env/log.log",
            "LUMBY_LOG_LEVEL": "warning",
            "LUMBY_RESPONSE_GUIDE": "From environment",
            "LUMBY_PROMPT_FILE": "/env/prompt.md",
        }

        with patch.dict(os.environ, env_vars, clear=False):
            loader = ConfigLoader()
            config = loader.load()

            assert config.log_file == Path("/env/log.log")
            assert config.log_level == "warning"
            assert config.response_guide == "From environment"
            assert config.prompt_file == Path("/env/prompt.md")

    def test_env_vars_override_defaults(self) -> None:
        with patch.dict(os.environ, {"LUMBY_LOG_LEVEL": "error"}, clear=False):
            loader = ConfigLoader()
            config = loader.load()

            assert config.log_level == "error"


class TestConfigLoaderPriority:
    """Tests for configuration priority."""

    def test_cli_overrides_file(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump({"log_level": "debug", "response_guide": "From file"}, f)
            config_path = Path(f.name)

        try:
            loader = ConfigLoader()
            config = loader.load(
                cli_config_path=config_path,
                cli_overrides={"log_level": "error"},
            )

            assert config.log_level == "error"  # CLI wins
            assert config.response_guide == "From file"  # File used when no CLI override
        finally:
            config_path.unlink()

    def test_file_overrides_env(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump({"log_level": "debug"}, f)
            config_path = Path(f.name)

        try:
            with patch.dict(os.environ, {"LUMBY_LOG_LEVEL": "warning"}, clear=False):
                loader = ConfigLoader()
                config = loader.load(cli_config_path=config_path)

                assert config.log_level == "debug"  # File wins over env
        finally:
            config_path.unlink()

    def test_cli_overrides_all(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump({"log_level": "debug"}, f)
            config_path = Path(f.name)

        try:
            with patch.dict(os.environ, {"LUMBY_LOG_LEVEL": "warning"}, clear=False):
                loader = ConfigLoader()
                config = loader.load(
                    cli_config_path=config_path,
                    cli_overrides={"log_level": "error"},
                )

                assert config.log_level == "error"  # CLI wins over all
        finally:
            config_path.unlink()


class TestConfigLoaderWithCliOverrides:
    """Tests for CLI override handling."""

    def test_cli_overrides_without_file(self) -> None:
        loader = ConfigLoader()
        config = loader.load(
            cli_overrides={
                "log_file": "/cli/log.log",
                "log_level": "debug",
            }
        )

        assert config.log_file == Path("/cli/log.log")
        assert config.log_level == "debug"

    def test_cli_overrides_with_prompt_template(self) -> None:
        loader = ConfigLoader()
        config = loader.load(
            cli_overrides={
                "prompt_template": "Inline: {command} failed with {exit_code}",
            }
        )

        assert config.prompt_template == "Inline: {command} failed with {exit_code}"
