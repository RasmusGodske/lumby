"""Tests for AppLogger service."""

import tempfile
from pathlib import Path

from lumby.logging import AppLogger


class TestAppLoggerBasicLogging:
    """Tests for basic logging functionality."""

    def test_logs_info_message(self, capsys: object) -> None:
        with AppLogger("test", log_level="info") as logger:
            logger.info("test message")

    def test_logs_debug_message_when_level_is_debug(self) -> None:
        with AppLogger("test", log_level="debug") as logger:
            logger.debug("debug message")

    def test_logs_warning_message(self) -> None:
        with AppLogger("test", log_level="info") as logger:
            logger.warning("warning message")

    def test_logs_error_message(self) -> None:
        with AppLogger("test", log_level="info") as logger:
            logger.error("error message")


class TestAppLoggerWithContext:
    """Tests for logging with extra context."""

    def test_formats_message_with_kwargs(self) -> None:
        logger = AppLogger("test", log_level="info")
        formatted = logger._format_message("test", {"user_id": 123, "action": "login"})

        assert "test" in formatted
        assert "user_id=123" in formatted
        assert "action=login" in formatted

    def test_formats_message_without_kwargs(self) -> None:
        logger = AppLogger("test")
        formatted = logger._format_message("simple message", {})

        assert formatted == "simple message"


class TestAppLoggerFileOutput:
    """Tests for file logging."""

    def test_writes_to_file(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".log", delete=False) as f:
            log_path = Path(f.name)

        try:
            with AppLogger("test", log_file=log_path, log_level="info") as logger:
                logger.info("file log message")

            content = log_path.read_text()
            assert "file log message" in content
            assert "[INFO]" in content
        finally:
            log_path.unlink()

    def test_respects_log_level_in_file(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".log", delete=False) as f:
            log_path = Path(f.name)

        try:
            with AppLogger("test", log_file=log_path, log_level="error") as logger:
                logger.info("should not appear")
                logger.error("should appear")

            content = log_path.read_text()
            assert "should not appear" not in content
            assert "should appear" in content
        finally:
            log_path.unlink()


class TestAppLoggerLazyInitialization:
    """Tests for lazy initialization."""

    def test_logger_not_initialized_until_first_log(self) -> None:
        logger = AppLogger("test")
        assert logger._logger is None

    def test_logger_initialized_on_first_log(self) -> None:
        logger = AppLogger("test")
        logger.info("trigger init")
        assert logger._logger is not None
        logger.close()


class TestAppLoggerContextManager:
    """Tests for context manager behavior."""

    def test_cleans_up_on_exit(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".log", delete=False) as f:
            log_path = Path(f.name)

        try:
            with AppLogger("test", log_file=log_path) as logger:
                logger.info("test")
                assert logger._handler is not None

            # After context exit, handler should be cleaned up
            assert logger._handler is None
        finally:
            log_path.unlink()
