import sys
import types
from unittest.mock import MagicMock, patch
import pytest
from commands import weather, web_search, knowledge, media, vision, tool_runner


class TestWeather:
    def test_missing_api_key(self):
        with patch("commands.weather.Config") as cfg:
            cfg.OPENWEATHER_API_KEY = None
            cfg.CITY_DEFAULT = "London"
            assert weather.get_weather() == "API key missing."

    def test_weather_success_and_default_city(self):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "cod": 200,
            "main": {"temp": 22.5},
            "weather": [{"description": "clear sky"}],
        }
        with patch("commands.weather.Config") as cfg, patch("commands.weather.requests.get", return_value=mock_resp) as get_mock:
            cfg.OPENWEATHER_API_KEY = "key123"
            cfg.CITY_DEFAULT = "New York"
            out = weather.get_weather()
        assert "New York" in out
        assert "clear sky" in out
        assert "22.5" in out
        assert "q=New York" in get_mock.call_args.args[0]

    def test_weather_city_not_found(self):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"cod": "404"}
        with patch("commands.weather.Config") as cfg, patch("commands.weather.requests.get", return_value=mock_resp):
            cfg.OPENWEATHER_API_KEY = "key123"
            assert weather.get_weather("Atlantis") == "City not found."

    def test_weather_request_exception(self):
        with patch("commands.weather.Config") as cfg, patch("commands.weather.requests.get", side_effect=RuntimeError("net err")):
            cfg.OPENWEATHER_API_KEY = "key123"
            assert weather.get_weather("London") == "Could not fetch weather data."


class TestWebSearch:
    def test_search_returns_top_snippet(self):
        ddgs_ctx = MagicMock()
        ddgs_ctx.__enter__.return_value.text.return_value = [{"body": "Python is a language."}]
        with patch("commands.web_search.DDGS", return_value=ddgs_ctx):
            out = web_search.search_the_web("python")
        assert out == "Here is what I found online: Python is a language."

    def test_search_empty_results(self):
        ddgs_ctx = MagicMock()
        ddgs_ctx.__enter__.return_value.text.return_value = []
        with patch("commands.web_search.DDGS", return_value=ddgs_ctx):
            out = web_search.search_the_web("unknown query")
        assert "couldn't find" in out.lower()

    def test_search_missing_body(self):
        ddgs_ctx = MagicMock()
        ddgs_ctx.__enter__.return_value.text.return_value = [{"title": "No body"}]
        with patch("commands.web_search.DDGS", return_value=ddgs_ctx):
            out = web_search.search_the_web("query")
        assert "couldn't extract" in out.lower()

    def test_search_exception(self):
        with patch("commands.web_search.DDGS", side_effect=RuntimeError("network")):
            out = web_search.search_the_web("query")
        assert "network error" in out.lower()


class TestKnowledge:
    def test_wikipedia_cleans_query_and_returns_summary(self):
        with patch("commands.knowledge.wikipedia.summary", return_value="Tesla was an inventor.") as sum_mock:
            out = knowledge.search_wikipedia("who is Nikola Tesla")
        assert out == "Tesla was an inventor."
        sum_mock.assert_called_once_with("nikola tesla", sentences=2)

    def test_wikipedia_disambiguation_error(self):
        err = knowledge.wikipedia.exceptions.DisambiguationError("Mercury", ["Mercury (planet)"])
        with patch("commands.knowledge.wikipedia.summary", side_effect=err):
            assert "multiple pages" in knowledge.search_wikipedia("mercury").lower()

    def test_wikipedia_page_error(self):
        err = knowledge.wikipedia.exceptions.PageError("Nonexistent")
        with patch("commands.knowledge.wikipedia.summary", side_effect=err):
            assert "couldn't find" in knowledge.search_wikipedia("xyzabc123").lower()

    def test_wikipedia_generic_error(self):
        with patch("commands.knowledge.wikipedia.summary", side_effect=RuntimeError("timeout")):
            assert "error searching wikipedia" in knowledge.search_wikipedia("python").lower()

    def test_tell_joke(self):
        with patch("commands.knowledge.pyjokes.get_joke", return_value="Why do programmers prefer dark mode?"):
            assert "dark mode" in knowledge.tell_joke()


class TestMedia:
    @pytest.mark.parametrize(
        "command,expected_key,expected_phrase",
        [
            ("play music", "playpause", "playback"),
            ("pause video", "playpause", "playback"),
            ("next track", "nexttrack", "next"),
            ("skip song", "nexttrack", "next"),
            ("previous song", "prevtrack", "previous"),
            ("go back", "prevtrack", "previous"),
        ],
    )
    def test_media_commands(self, command, expected_key, expected_phrase):
        with patch("commands.media.pyautogui.press") as press_mock:
            out = media.control_media(command)
        press_mock.assert_called_once_with(expected_key)
        assert expected_phrase in out.lower()

    def test_media_unknown_command(self):
        assert "couldn't figure out" in media.control_media("shuffle").lower()


class TestVision:
    def test_analyze_screen_success(self):
        mock_sct_img = MagicMock()
        mock_sct_img.size = (1920, 1080)
        mock_sct_img.bgra = b"\x00" * 10
        mock_mss = MagicMock()
        mock_mss.__enter__.return_value.monitors = [None, {"top": 0, "left": 0, "width": 1920, "height": 1080}]
        mock_mss.__enter__.return_value.grab.return_value = mock_sct_img

        mock_img = MagicMock()
        mock_img.size = (1280, 720)
        mock_ai = MagicMock()
        mock_ai.vision_query.return_value = "You are looking at VS Code."

        with patch("commands.vision.mss.mss", return_value=mock_mss), patch("commands.vision.Image.frombytes", return_value=mock_img):
            out = vision.analyze_screen(mock_ai, "what is on my screen")

        mock_img.thumbnail.assert_called_once_with((1280, 720))
        mock_ai.vision_query.assert_called_once_with(mock_img, "what is on my screen")
        assert out == "You are looking at VS Code."

    def test_analyze_screen_error(self):
        with patch("commands.vision.mss.mss", side_effect=RuntimeError("display error")):
            out = vision.analyze_screen(MagicMock(), "look")
        assert "trouble capturing" in out.lower()


class TestToolRunner:
    def test_use_fact_checker_success(self, monkeypatch):
        mock_ai = MagicMock()
        mock_ai.ask.return_value = "Breaking News"

        fake_mod = types.ModuleType("auto_generated")
        fake_mod.check_headline = lambda h: print(f"Verified: {h}")
        monkeypatch.setitem(sys.modules, "auto_generated", fake_mod)

        with patch("commands.tool_runner.importlib.import_module", return_value=fake_mod):
            out = tool_runner.use_fact_checker(mock_ai, "check this headline Breaking News")
        assert out == "Fact check complete. Verified: Breaking News"

    def test_use_fact_checker_missing_module(self):
        mock_ai = MagicMock()
        mock_ai.ask.return_value = "Headline"
        with patch("commands.tool_runner.importlib.import_module", side_effect=ImportError()):
            out = tool_runner.use_fact_checker(mock_ai, "check")
        assert "couldn't find" in out.lower()

    def test_use_fact_checker_missing_function(self, monkeypatch):
        mock_ai = MagicMock()
        mock_ai.ask.return_value = "Headline"
        fake_mod = types.ModuleType("auto_generated")
        monkeypatch.setitem(sys.modules, "auto_generated", fake_mod)

        with patch("commands.tool_runner.importlib.import_module", return_value=fake_mod):
            out = tool_runner.use_fact_checker(mock_ai, "check")
        assert "couldn't find the check_headline" in out.lower()

    def test_use_fact_checker_runtime_error(self):
        mock_ai = MagicMock()
        mock_ai.ask.side_effect = RuntimeError("crash")
        out = tool_runner.use_fact_checker(mock_ai, "check")
        assert "crashed" in out.lower()
