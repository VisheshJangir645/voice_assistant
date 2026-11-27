from unittest.mock import MagicMock, patch
import asyncio
import joblib
import pytest
import train_model
from core.assistant_engine import AssistantEngine


@pytest.fixture
def engine():
    with (
        patch("core.assistant_engine.SpeechRecognizer"),
        patch("core.assistant_engine.TextToSpeech"),
        patch("core.assistant_engine.reminders.ReminderManager"),
        patch("core.assistant_engine.AIBrain"),
        patch("core.assistant_engine.keyboard.add_hotkey"),
    ):
        eng = AssistantEngine()
    eng.tts.is_busy.return_value = False
    return eng


class TestEngineModeAndRouting:
    def test_mode_switching_commands(self, engine):
        engine.mode = "online"
        engine.process_command("switch to offline mode")
        assert engine.mode == "offline"
        engine.tts.speak.assert_called()

        engine.process_command("go online")
        assert engine.mode == "online"

    def test_network_down_auto_shifts_to_offline_and_retries(self, engine):
        engine.mode = "online"
        engine.ai.analyze_intent_dynamically.side_effect = [
            {"error": "network_down"},
            {"intent": "CHAT", "parameters": {}, "language": "en", "ai_response": "Local hi"},
        ]
        engine.process_command("hello")
        assert engine.mode == "offline"
        assert engine.ai.analyze_intent_dynamically.call_count == 2

    def test_dynamic_routing_failure_falls_back_to_ask(self, engine):
        engine.mode = "online"
        engine.ai.analyze_intent_dynamically.return_value = None
        engine.ai.ask.side_effect = ["NETWORK_DOWN_ERROR", "Offline fallback reply"]

        engine.process_command("tell me something")
        assert engine.mode == "offline"
        engine.tts.speak.assert_called_with("Offline fallback reply", mode="offline", language="en")

    def test_offline_mode_blocks_online_only_intents(self, engine):
        engine.mode = "offline"
        engine.ai.analyze_intent_dynamically.return_value = {
            "intent": "GET_WEATHER",
            "parameters": {"city": "Paris"},
            "language": "en",
            "ai_response": "",
        }
        engine.process_command("weather in Paris")
        engine.tts.speak.assert_called_with("I cannot do that in offline mode.", mode="offline", language="en")

    def test_chat_intent_speaks_response_without_executing_handler(self, engine):
        engine.mode = "online"
        engine.ai.analyze_intent_dynamically.return_value = {
            "intent": "CHAT",
            "parameters": {},
            "language": "en",
            "ai_response": "I am doing great!",
        }
        with patch.object(engine, "execute_intent") as exec_mock:
            engine.process_command("how are you")
        engine.tts.speak.assert_called_once_with("I am doing great!", mode="online", language="en")
        exec_mock.assert_not_called()

    def test_run_closes_stt_on_exit(self, engine):
        engine.stt.listen.side_effect = ["exit"]
        engine.ai.analyze_intent_dynamically.return_value = {
            "intent": "EXIT",
            "parameters": {},
            "language": "en",
            "ai_response": "Goodbye",
        }
        with patch("core.assistant_engine.time.sleep"):
            engine.run()
        assert engine.running is False
        engine.reminder_mgr.stop.assert_called_once()
        engine.tts.stop.assert_called_once()
        engine.stt.close.assert_called_once()


class TestEngineIntentHandlers:
    def test_exit_intent(self, engine):
        engine.execute_intent("EXIT", "bye", {}, "en")
        assert engine.running is False

    def test_type_text_intent(self, engine):
        with patch("core.assistant_engine.pyperclip.copy") as cp, patch("core.assistant_engine.pyautogui.hotkey") as hk, patch("core.assistant_engine.time.sleep"):
            engine.execute_intent("TYPE_TEXT", "type hi", {"text_to_type": "hi there"}, "en")
        cp.assert_called_once_with("hi there")
        hk.assert_called_once_with("ctrl", "v")

    def test_open_app_variants(self, engine):
        with patch("core.assistant_engine.webbrowser.open") as wb:
            engine.execute_intent("OPEN_APP", "open youtube", {"app_name": "youtube"}, "en")
            wb.assert_called_with("https://www.youtube.com")

            engine.execute_intent("OPEN_APP", "open reddit", {"app_name": "reddit"}, "en")
            wb.assert_called_with("https://www.reddit.com")

        with patch("core.assistant_engine.os.system") as os_mock:
            engine.execute_intent("OPEN_APP", "open notepad", {"app_name": "notepad"}, "en")
            os_mock.assert_called_with("start notepad.exe")

            engine.execute_intent("OPEN_APP", "open drive d", {"app_name": "drive d"}, "en")
            os_mock.assert_called_with("explorer D:\\")

            engine.execute_intent("OPEN_APP", "open explorer", {"app_name": "explorer"}, "en")
            os_mock.assert_called_with("explorer")

    def test_search_web_intent_uses_web_search_module(self, engine):
        with patch("core.assistant_engine.web_search.search_the_web", return_value="Found it.") as ws_mock:
            engine.execute_intent("SEARCH_WEB", "search python", {"query": "python"}, "en")
        ws_mock.assert_called_once_with("python")
        engine.tts.speak.assert_called_with("Found it.", mode="offline", language="en")

    def test_system_control_intent(self, engine):
        with patch("core.assistant_engine.system_ops.execute_system_command", return_value="Muted"):
            engine.execute_intent("SYSTEM_CONTROL", "mute", {"command": "mute"}, "en")
        engine.tts.speak.assert_called_with("Muted", mode="offline", language="en")

    def test_terminal_command_yes_no_and_timeout(self, engine):
        engine.stt.listen.return_value = "yes execute"
        with patch("core.assistant_engine.system_ops.run_terminal_command", return_value="Done") as rtc, patch("core.assistant_engine.time.sleep"):
            engine.execute_intent("TERMINAL_COMMAND", "run dir", {"command": "dir"}, "en")
        rtc.assert_called_once_with("dir")

        engine.stt.listen.return_value = "no abort"
        with patch("core.assistant_engine.system_ops.run_terminal_command") as rtc2, patch("core.assistant_engine.time.sleep"):
            engine.execute_intent("TERMINAL_COMMAND", "run dir", {"command": "dir"}, "en")
        rtc2.assert_not_called()

        engine.stt.listen.return_value = None
        with patch("core.assistant_engine.time.sleep"):
            engine.execute_intent("TERMINAL_COMMAND", "run dir", {"command": "dir"}, "en")
        assert "timed out" in engine.tts.speak.call_args.args[0].lower()

    def test_weather_and_context_fallback(self, engine):
        with patch("core.assistant_engine.weather.get_weather", return_value="Sunny"):
            engine.execute_intent("GET_WEATHER", "weather in Berlin", {"city": "Berlin"}, "en")
            assert engine.context.get_last_city() == "Berlin"
            engine.execute_intent("GET_WEATHER", "what about now?", {}, "en")
        assert engine.tts.speak.call_count == 2

    def test_remaining_intents_dispatch(self, engine):
        engine.reminder_mgr.add_reminder.return_value = "Reminder set"
        engine.execute_intent("SET_REMINDER", "remind me", {"time": "in 5 mins"}, "en")
        engine.reminder_mgr.add_reminder.assert_called_once_with("remind me", "in 5 mins")

        with patch("core.assistant_engine.media.control_media", return_value="Paused"):
            engine.execute_intent("MEDIA_CONTROL", "pause", {}, "en")

        with patch("core.assistant_engine.memory.save_fact", return_value="Saved") as mem_mock:
            engine.execute_intent("REMEMBER_FACT", "jarvis remember that I like Go", {}, "en")
        mem_mock.assert_called_once_with("I like Go")

        with patch("core.assistant_engine.system_ops.get_system_status", return_value="CPU 10%"):
            engine.execute_intent("SYSTEM_DIAGNOSTICS", "cpu usage", {}, "en")

        with patch("core.assistant_engine.knowledge.tell_joke", return_value="Haha"):
            engine.execute_intent("TELL_JOKE", "joke", {}, "en")

        with patch("core.assistant_engine.knowledge.search_wikipedia", return_value="Wiki summary"):
            engine.execute_intent("WIKIPEDIA", "who is Ada", {}, "en")

        with patch("core.assistant_engine.coder.auto_build_and_test", return_value="Tested"):
            engine.execute_intent("AGENT_CODE", "build script", {}, "en")

        with patch("core.assistant_engine.vision.analyze_screen", return_value="Screen"):
            engine.execute_intent("VISION_COMMAND", "look at screen", {}, "en")

        with patch("core.assistant_engine.coder.edit_active_window", return_value="Edited"):
            engine.execute_intent("EDIT_CODE", "edit", {}, "en")

        with patch("core.assistant_engine.coder.fix_active_window", return_value="Fixed"):
            engine.execute_intent("FIX_CODE", "fix", {}, "en")

        with patch("core.assistant_engine.tool_runner.use_fact_checker", return_value="Checked"):
            engine.execute_intent("USE_FACT_CHECKER", "fact check", {}, "en")

        with patch("core.assistant_engine.coder.solve_screen_problem", return_value="Solved"):
            engine.execute_intent("SOLVE_SCREEN_PROBLEM", "solve", {}, "en")

        with patch("core.assistant_engine.coder.solve_and_paste_at_cursor", return_value="Pasted"), patch("core.assistant_engine.time.sleep"):
            engine.execute_intent("PASTE_SOLUTION", "paste", {}, "en")

        with patch("core.assistant_engine.coder.write_code_to_file", return_value="Written"):
            engine.execute_intent("WRITE_CODE", "write code", {}, "en")

        with patch("core.assistant_engine.coder.debug_active_window", return_value="Debugged"), patch("core.assistant_engine.time.sleep"):
            engine.execute_intent("DEBUG_CODE", "debug", {}, "en")

    def test_type_pending_solution_pastes_and_clears(self, engine):
        engine.pending_solution = "def solve(): return 42"

        class ImmediateThread:
            def __init__(self, target, daemon=True):
                self.target = target
            def start(self):
                self.target()

        with patch("core.assistant_engine.threading.Thread", ImmediateThread), patch("core.assistant_engine.keyboard.release"), patch("core.assistant_engine.time.sleep"), patch("core.assistant_engine.pyperclip.copy") as cp, patch("core.assistant_engine.pyautogui.hotkey") as hk:
            engine._type_pending_solution()

        cp.assert_called_once_with("def solve(): return 42")
        hk.assert_called_once_with("ctrl", "v")
        assert engine.pending_solution == ""


class TestServerAPI:
    def test_root_and_status_endpoints_with_lifespan(self):
        import server

        server.assistant = None
        assert server.read_root() == {"status": "Voice Assistant Active", "mode": "Offline"}
        assert server.get_status() == {
            "engine_active": False,
            "mode": "unknown",
            "pending_solution": False,
        }

        async def _run_lifespan():
            async with server.lifespan(server.app):
                assert server.read_root() == {"status": "Voice Assistant Active", "mode": "offline"}
                assert server.get_status() == {
                    "engine_active": True,
                    "mode": "offline",
                    "pending_solution": True,
                }

        with (
            patch("server.AssistantEngine") as eng_cls,
            patch("server.threading.Thread") as thread_cls,
        ):
            mock_eng = eng_cls.return_value
            mock_eng.mode = "offline"
            mock_eng.running = True
            mock_eng.pending_solution = "x = 1"

            asyncio.run(_run_lifespan())

            thread_cls.assert_called_once_with(target=mock_eng.run, daemon=True)
            thread_cls.return_value.start.assert_called_once()
            assert mock_eng.running is False
            mock_eng.reminder_mgr.stop.assert_called_once()
            mock_eng.tts.stop.assert_called_once()
            mock_eng.stt.close.assert_called_once()

        route_paths = {route.path for route in server.app.routes}
        assert "/" in route_paths
        assert "/api/status" in route_paths


class TestTrainModel:
    def test_training_data_has_no_duplicates_and_model_trains(self, tmp_path, monkeypatch):
        assert len(train_model.data) == len(set(train_model.data))
        model_file = tmp_path / "test_model.pkl"
        monkeypatch.chdir(tmp_path)

        train_model.train()
        assert (tmp_path / "assistant_model.pkl").exists()

        loaded = joblib.load(tmp_path / "assistant_model.pkl")
        assert loaded.predict(["tell me a joke"])[0] == "TELL_JOKE"
        assert loaded.predict(["what is my cpu usage right now"])[0] == "SYSTEM_DIAGNOSTICS"
