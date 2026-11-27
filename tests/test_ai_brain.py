import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import pytest
import requests
from core.ai_brain import AIBrain


@pytest.fixture
def brain():
    with patch("core.ai_brain.Config") as mock_cfg:
        mock_cfg.GEMINI_API_KEY = None
        instance = AIBrain()
    instance.client = MagicMock()
    instance.active_model = "gemini-3-flash-preview"
    return instance


class TestAIBrainInitAndRetry:
    def test_init_without_api_key(self):
        with patch("core.ai_brain.Config") as mock_cfg:
            mock_cfg.GEMINI_API_KEY = None
            b = AIBrain()
        assert b.client is None
        assert b.active_model is None

    def test_find_working_model_skips_failing_and_picks_next(self):
        with patch("core.ai_brain.Config") as mock_cfg, patch("core.ai_brain.genai.Client") as mock_client_cls, patch("core.ai_brain.time.sleep"):
            mock_cfg.GEMINI_API_KEY = "fake-key"
            mock_client = mock_client_cls.return_value
            mock_client.models.generate_content.side_effect = [
                RuntimeError("404 not found"),
                SimpleNamespace(text="Hello!"),
            ]
            b = AIBrain()
        assert b.active_model == "gemini-2.5-flash"

    def test_find_working_model_all_fail(self):
        with patch("core.ai_brain.Config") as mock_cfg, patch("core.ai_brain.genai.Client") as mock_client_cls, patch("core.ai_brain.time.sleep"):
            mock_cfg.GEMINI_API_KEY = "fake-key"
            mock_client = mock_client_cls.return_value
            mock_client.models.generate_content.side_effect = RuntimeError("All fail")
            b = AIBrain()
        assert b.active_model is None

    def test_generate_with_retry_succeeds_after_transient_error(self, brain):
        brain.client.models.generate_content.side_effect = [
            RuntimeError("503 Service Unavailable"),
            SimpleNamespace(text="Recovered"),
        ]
        with patch("core.ai_brain.time.sleep"):
            resp = brain._generate_with_retry("hi", {"response_modalities": ["TEXT"]})
        assert resp.text == "Recovered"
        assert brain.client.models.generate_content.call_count == 2

    def test_generate_with_retry_raises_connection_error_after_exhaustion(self, brain):
        brain.client.models.generate_content.side_effect = RuntimeError("429 rate limit")
        with patch("core.ai_brain.time.sleep"):
            with pytest.raises(ConnectionError, match="network_down"):
                brain._generate_with_retry("hi", {"response_modalities": ["TEXT"]}, max_retries=3)

    def test_generate_with_retry_reraises_non_transient_error(self, brain):
        brain.client.models.generate_content.side_effect = ValueError("Invalid API key")
        with pytest.raises(ValueError, match="Invalid API key"):
            brain._generate_with_retry("hi", {"response_modalities": ["TEXT"]})


class TestHistoryAndOffline:
    def test_append_history_deduplicates_and_caps_at_10(self, brain):
        brain._append_history("User", "hello")
        brain._append_history("User", "hello")
        assert len(brain.conversation_history) == 1

        for i in range(15):
            brain._append_history("User", f"msg {i}")
        assert len(brain.conversation_history) == 10
        assert brain.conversation_history[-1] == "User: msg 14"

    def test_generate_offline_success(self, brain):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"message": {"content": "Offline reply"}}
        with patch("core.ai_brain.requests.post", return_value=mock_resp) as post_mock:
            out = brain._generate_offline("Hi", system_prompt="Be brief")
        assert out == "Offline reply"
        payload = post_mock.call_args.kwargs["json"]
        assert payload["messages"][0]["role"] == "system"

    def test_generate_offline_connection_error(self, brain):
        with patch("core.ai_brain.requests.post", side_effect=requests.exceptions.ConnectionError()):
            out = brain._generate_offline("Hi")
        assert "ollama" in out.lower()

    def test_generate_offline_generic_error(self, brain):
        with patch("core.ai_brain.requests.post", side_effect=RuntimeError("boom")):
            out = brain._generate_offline("Hi")
        assert "local processing error" in out.lower()


class TestAIBrainPublicMethods:
    def test_ask_online_strips_asterisks_and_records_history(self, brain):
        brain.client.models.generate_content.return_value = SimpleNamespace(text="*Hello* there!")
        with patch("core.ai_brain.Config") as cfg, patch("core.ai_brain.get_all_facts", return_value=["User likes Python"]):
            cfg.ASSISTANT_NAME = "Jarvis"
            out = brain.ask("Hi", mode="online")
        assert out == "Hello there!"
        assert brain.conversation_history[-1] == "Jarvis: Hello there!"

    def test_router_prompt_covers_all_engine_intents(self, brain):
        from core.assistant_engine import AssistantEngine
        with patch("core.assistant_engine.SpeechRecognizer"), patch("core.assistant_engine.TextToSpeech"), patch("core.assistant_engine.reminders.ReminderManager"), patch("core.assistant_engine.AIBrain"), patch("core.assistant_engine.keyboard.add_hotkey"):
            eng = AssistantEngine()

        brain.client.models.generate_content.return_value = SimpleNamespace(
            text='{"intent": "CHAT", "parameters": {}, "language": "en", "ai_response": "Hi"}'
        )
        brain.analyze_intent_dynamically("hi", mode="online")
        cfg = brain.client.models.generate_content.call_args.kwargs["config"]
        sys_prompt = getattr(cfg, "system_instruction", None) or cfg.kwargs["system_instruction"]
        for intent in eng.intent_handlers:
            assert intent in sys_prompt

    def test_ask_online_network_down(self, brain):
        brain.client.models.generate_content.side_effect = RuntimeError("connection reset")
        with patch("core.ai_brain.time.sleep"), patch("core.ai_brain.get_all_facts", return_value=[]):
            assert brain.ask("Hi", mode="online") == "NETWORK_DOWN_ERROR"

    def test_ask_offline_mode(self, brain):
        with patch.object(brain, "_generate_offline", return_value="*Local answer*"), patch("core.ai_brain.get_all_facts", return_value=[]):
            out = brain.ask("Hi", mode="offline")
        assert out == "Local answer"

    def test_ask_missing_client(self, brain):
        brain.client = None
        with patch("core.ai_brain.get_all_facts", return_value=[]):
            assert "cannot reach" in brain.ask("Hi", mode="online").lower()

    def test_generate_code_formatted(self, brain):
        brain.client.models.generate_content.return_value = SimpleNamespace(
            text="FILENAME: hello.py\nCODE:\n```python\nprint('hi')\n```"
        )
        fname, code, status = brain.generate_code("print hi", mode="online")
        assert fname == "hello.py"
        assert code == "print('hi')"
        assert status == "Success"

    def test_generate_code_fallback_filename(self, brain):
        with patch.object(brain, "_generate_offline", return_value="print(42)"):
            fname, code, status = brain.generate_code("print 42", mode="offline")
        assert fname == "generated_script.txt"
        assert code == "print(42)"
        assert status == "Success"

    def test_fix_code_strips_markdown_and_falls_back_on_error(self, brain):
        brain.client.models.generate_content.return_value = SimpleNamespace(text="```python\nx = 1\n```")
        assert brain.fix_code("x =", "SyntaxError", mode="online") == "x = 1"

        brain.client.models.generate_content.side_effect = ValueError("bad")
        assert brain.fix_code("x =", "SyntaxError", mode="online") == "x ="

    def test_debug_code_online_and_offline(self, brain):
        brain.client.models.generate_content.return_value = SimpleNamespace(text="*Missing colon* on line 1.")
        assert brain.debug_code("def f()", "why error?", mode="online") == "Missing colon on line 1."

        with patch.object(brain, "_generate_offline", return_value="Syntax issue."):
            assert brain.debug_code("def f()", "why error?", mode="offline") == "Syntax issue."

    def test_vision_query_offline_rejected_and_online_works(self, brain):
        assert "does not have vision" in brain.vision_query(object(), "what is this", mode="offline").lower()
        brain.client.models.generate_content.return_value = SimpleNamespace(text="A *terminal* window.")
        assert brain.vision_query(object(), "what is this", mode="online") == "A terminal window."

    def test_edit_code_online_and_error(self, brain):
        brain.client.models.generate_content.return_value = SimpleNamespace(text="```python\nprint(2)\n```")
        assert brain.edit_code("print(1)", "change to 2", mode="online") == "print(2)"

        brain.client.models.generate_content.side_effect = ValueError("fail")
        assert brain.edit_code("print(1)", "change to 2", mode="online") is None

    def test_resolve_and_explain_valid_and_malformed(self, brain):
        brain.client.models.generate_content.return_value = SimpleNamespace(
            text="EXPLANATION: Missing parentheses.\nCODE:\n```python\nprint(1)\n```"
        )
        exp, code = brain.resolve_and_explain("print 1", "fix", mode="online")
        assert exp == "Missing parentheses."
        assert code == "print(1)"

        brain.client.models.generate_content.return_value = SimpleNamespace(text="Unformatted text")
        exp2, code2 = brain.resolve_and_explain("print 1", "fix", mode="online")
        assert code2 is None
        assert "format" in exp2.lower()

    def test_translate_to_terminal_online_and_offline(self, brain):
        brain.client.models.generate_content.return_value = SimpleNamespace(text="```cmd\ndir\n```")
        assert brain.translate_to_terminal("list files", mode="online") == "dir"

        with patch.object(brain, "_generate_offline", return_value="Here is the command:\nipconfig"):
            assert brain.translate_to_terminal("show ip", mode="offline") == "ipconfig"

    def test_analyze_intent_dynamically_online_json(self, brain):
        payload = {"intent": "GET_WEATHER", "parameters": {"city": "Paris"}, "language": "en", "ai_response": "Checking Paris."}
        brain.client.models.generate_content.return_value = SimpleNamespace(text=json.dumps(payload))
        res = brain.analyze_intent_dynamically("weather in Paris", mode="online")
        assert res["intent"] == "GET_WEATHER"
        assert res["parameters"]["city"] == "Paris"

    def test_analyze_intent_dynamically_online_network_down(self, brain):
        brain.client.models.generate_content.side_effect = RuntimeError("timeout")
        with patch("core.ai_brain.time.sleep"):
            res = brain.analyze_intent_dynamically("hello", mode="online")
        assert res == {"error": "network_down"}

    def test_analyze_intent_dynamically_offline_json_extraction(self, brain):
        noisy = 'Sure, here is the JSON:\n{"intent": "CHAT", "parameters": {}, "language": "en", "ai_response": "Hi!"}\nDone.'
        with patch.object(brain, "_generate_offline", return_value=noisy):
            res = brain.analyze_intent_dynamically("hi", mode="offline")
        assert res["intent"] == "CHAT"
        assert res["ai_response"] == "Hi!"

    @pytest.mark.parametrize(
        "user_text,expected_intent",
        [
            ("exit", "EXIT"),
            ("open terminal", "TERMINAL_COMMAND"),
            ("type for me hello world", "TYPE_TEXT"),
            ("open notepad", "OPEN_APP"),
            ("reopen that discussion", "CHAT"),
            ("close window", "SYSTEM_CONTROL"),
            ("random chat phrase", "CHAT"),
        ],
    )
    def test_analyze_intent_offline_heuristic_fallback(self, brain, user_text, expected_intent):
        with patch.object(brain, "_generate_offline", return_value="not valid json at all"):
            res = brain.analyze_intent_dynamically(user_text, mode="offline")
        assert res["intent"] == expected_intent
