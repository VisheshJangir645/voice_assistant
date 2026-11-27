import logging
import os
import pytest
from utils.text import strip_markdown
from utils.logger import setup_logger
from config import Config


class TestStripMarkdown:
    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("", ""),
            (None, ""),
            ("print('hello')", "print('hello')"),
            ("```python\nprint('hello')\n```", "print('hello')"),
            ("```html\n<h1>Hi</h1>\n```", "<h1>Hi</h1>"),
            ("```cpp\nint main() {}\n```", "int main() {}"),
            ("```powershell\nGet-ChildItem\n```", "Get-ChildItem"),
            ("   ```\nsome code\n```   ", "some code"),
            ("x = ```1```", "x = 1"),
        ],
    )
    def test_strip_markdown_variants(self, raw, expected):
        assert strip_markdown(raw) == expected


class TestSetupLogger:
    def test_logger_level_and_no_duplicate_handlers(self):
        name = "TestUniqueLogger_XYZ"
        logger1 = setup_logger(name)
        handler_count = len(logger1.handlers)
        logger2 = setup_logger(name)

        assert logger1 is logger2
        assert logger1.level == logging.INFO
        assert handler_count >= 1
        assert len(logger2.handlers) == handler_count


class TestConfig:
    def test_config_defaults_and_workspace_dir(self):
        assert Config.MODEL_PATH == "assistant_model.pkl"
        assert Config.REMINDERS_PATH == "reminders.json"
        assert isinstance(Config.SPEECH_RATE, int)
        assert isinstance(Config.SPEECH_VOLUME, float)
        assert isinstance(Config.VOICE_ID, int)
        assert Config.WORKSPACE_DIR.endswith("AI_Workspace") or os.getenv("WORKSPACE_DIR")
