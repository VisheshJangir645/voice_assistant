import importlib.util
import sys
import types
from unittest.mock import MagicMock

# Stub external hardware/optional dependencies only if not installed in this Python environment
_OPTIONAL_MODULES = [
    "pyaudio",
    "faster_whisper",
    "openwakeword",
    "openwakeword.model",
    "edge_tts",
    "pyttsx3",
    "keyboard",
    "pyautogui",
    "pyperclip",
    "mss",
    "screen_brightness_control",
    "duckduckgo_search",
    "wikipedia",
    "pyjokes",
    "dateparser",
    "google",
    "google.genai",
    "google.genai.types",
    "PIL",
    "PIL.Image",
    "PIL.ImageGrab",
    "pygame",
]


def _ensure_stub(module_name: str):
    parts = module_name.split(".")
    for i in range(1, len(parts) + 1):
        sub_name = ".".join(parts[:i])
        if sub_name in sys.modules:
            continue
        try:
            if importlib.util.find_spec(sub_name) is not None:
                continue
        except (ModuleNotFoundError, ValueError):
            pass

        mod = types.ModuleType(sub_name)
        if sub_name == "pyaudio":
            mod.paInt16 = 8
            mod.PyAudio = MagicMock
        elif sub_name == "pyautogui":
            class FailSafeException(Exception):
                pass
            mod.FailSafeException = FailSafeException
            mod.hotkey = MagicMock()
            mod.press = MagicMock()
            mod.keyDown = MagicMock()
            mod.keyUp = MagicMock()
            mod.write = MagicMock()
        elif sub_name == "wikipedia":
            class DisambiguationError(Exception):
                pass
            class PageError(Exception):
                pass
            mod.exceptions = types.SimpleNamespace(
                DisambiguationError=DisambiguationError,
                PageError=PageError,
            )
            mod.summary = MagicMock()
        elif sub_name == "google.genai.types":
            class HttpOptions:
                def __init__(self, **kwargs):
                    self.kwargs = kwargs
            class GenerateContentConfig:
                def __init__(self, **kwargs):
                    self.kwargs = kwargs
            class ThinkingConfig:
                def __init__(self, **kwargs):
                    self.kwargs = kwargs
            mod.HttpOptions = HttpOptions
            mod.GenerateContentConfig = GenerateContentConfig
            mod.ThinkingConfig = ThinkingConfig
        elif sub_name == "google.genai":
            mod.Client = MagicMock
            mod.types = sys.modules.get("google.genai.types") or MagicMock()
        elif sub_name == "faster_whisper":
            mod.WhisperModel = MagicMock
        elif sub_name == "openwakeword.model":
            mod.Model = MagicMock
        elif sub_name == "duckduckgo_search":
            mod.DDGS = MagicMock
        elif sub_name == "PIL.Image":
            mod.frombytes = MagicMock()
        elif sub_name == "PIL.ImageGrab":
            mod.grab = MagicMock()
        elif sub_name == "pygame":
            mod.mixer = MagicMock()
        elif sub_name == "edge_tts":
            mod.Communicate = MagicMock()
        elif sub_name == "pyttsx3":
            mod.init = MagicMock()
        elif sub_name == "pyperclip":
            mod.copy = MagicMock()
            mod.paste = MagicMock(return_value="")
        elif sub_name == "keyboard":
            mod.add_hotkey = MagicMock()
            mod.is_pressed = MagicMock(return_value=False)
            mod.release = MagicMock()
        elif sub_name == "mss":
            mod.mss = MagicMock()
        elif sub_name == "screen_brightness_control":
            mod.get_brightness = MagicMock(return_value=[50])
            mod.set_brightness = MagicMock()
        elif sub_name == "pyjokes":
            mod.get_joke = MagicMock(return_value="Mock joke")
        elif sub_name == "dateparser":
            mod.parse = MagicMock(return_value=None)

        sys.modules[sub_name] = mod
        if i > 1:
            parent_name = ".".join(parts[: i - 1])
            parent_mod = sys.modules.get(parent_name)
            if parent_mod is not None:
                setattr(parent_mod, parts[i - 1], mod)


for _mod in _OPTIONAL_MODULES:
    _ensure_stub(_mod)
