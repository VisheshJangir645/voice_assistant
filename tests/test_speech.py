from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import numpy as np
import pytest
from speech.tts import TextToSpeech
from speech.recognizer import SpeechRecognizer


class TestTextToSpeech:
    def _make_tts(self):
        with patch("speech.tts.pygame.mixer.init"), patch("speech.tts.threading.Thread"):
            return TextToSpeech()

    def test_speak_ignores_empty_and_enqueues_valid(self):
        tts = self._make_tts()
        tts.speak("")
        assert tts.speech_queue.empty()

        tts.speak("Hello world", mode="online", language="en")
        assert not tts.speech_queue.empty()
        assert tts.is_busy() is True
        assert tts.speech_queue.get_nowait() == ("Hello world", "online", "en")

    def test_speech_worker_online_routes_voice_by_language(self):
        tts = self._make_tts()
        tts.speech_queue.put(("Hola", "online", "es"))
        tts.speech_queue.put(None)  # Poison pill to exit worker loop

        with patch.object(tts, "_play_edge_tts") as edge_mock, patch("speech.tts.time.sleep"):
            tts._speech_worker()

        edge_mock.assert_called_once_with("Hola", "es-ES-ElviraNeural")
        assert tts._is_speaking is False

    def test_speech_worker_online_falls_back_to_offline_on_error(self):
        tts = self._make_tts()
        tts.speech_queue.put(("Hello", "online", "en"))
        tts.speech_queue.put(None)

        with patch.object(tts, "_play_edge_tts", side_effect=RuntimeError("no internet")), patch.object(tts, "_play_offline_tts") as off_mock, patch("speech.tts.time.sleep"):
            tts._speech_worker()

        off_mock.assert_called_once_with("Hello")

    def test_speech_worker_offline_mode(self):
        tts = self._make_tts()
        tts.speech_queue.put(("Offline", "offline", "en"))
        tts.speech_queue.put(None)

        with patch.object(tts, "_play_offline_tts") as off_mock, patch("speech.tts.time.sleep"):
            tts._speech_worker()

        off_mock.assert_called_once_with("Offline")

    def test_play_offline_tts_selects_female_voice(self):
        tts = self._make_tts()
        mock_engine = MagicMock()
        mock_engine.getProperty.return_value = [
            SimpleNamespace(name="Microsoft David", id="david"),
            SimpleNamespace(name="Microsoft Zira", id="zira"),
        ]
        with patch("speech.tts.pyttsx3.init", return_value=mock_engine), patch("speech.tts.Config") as cfg:
            cfg.SPEECH_RATE = 165
            cfg.SPEECH_VOLUME = 0.9
            cfg.VOICE_ID = 99  # Out of range -> falls back to Zira/female
            tts._play_offline_tts("Testing voice")

        mock_engine.setProperty.assert_any_call("rate", 165)
        mock_engine.setProperty.assert_any_call("volume", 0.9)
        mock_engine.setProperty.assert_any_call("voice", "zira")
        mock_engine.say.assert_called_once_with("Testing voice")
        mock_engine.runAndWait.assert_called_once()

    def test_stop_enqueues_poison_pill_and_joins_thread(self):
        tts = self._make_tts()
        tts.worker_thread.is_alive.return_value = True
        tts.stop()
        assert tts.speech_queue.get_nowait() is None
        tts.worker_thread.join.assert_called_once_with(timeout=2)

    def test_play_edge_tts_uses_tempdir_and_cleans_up_on_error(self, tmp_path):
        tts = self._make_tts()
        created_paths = []

        class FakeCommunicate:
            def __init__(self, text, voice):
                pass
            async def save(self, path):
                created_paths.append(path)
                with open(path, "wb") as f:
                    f.write(b"audio")

        with (
            patch("speech.tts.tempfile.gettempdir", return_value=str(tmp_path)),
            patch("speech.tts.edge_tts.Communicate", FakeCommunicate),
            patch("speech.tts.pygame.mixer.music.load", side_effect=RuntimeError("mixer error")),
        ):
            with pytest.raises(RuntimeError, match="mixer error"):
                tts._play_edge_tts("Hello")

        assert len(created_paths) == 1
        assert created_paths[0].startswith(str(tmp_path))
        assert not (tmp_path / created_paths[0]).exists()


class TestSpeechRecognizer:
    def _make_recognizer(self):
        with patch("speech.recognizer.pyaudio.PyAudio") as pa_cls, patch("speech.recognizer.WakeWordModel"), patch("speech.recognizer.WhisperModel"):
            rec = SpeechRecognizer()
        return rec, pa_cls.return_value

    def test_listen_bypass_wake_word_flushes_and_records(self):
        rec, _ = self._make_recognizer()
        rec.stream.get_read_available.return_value = 1280
        with patch.object(rec, "record_command", return_value="yes") as record_mock:
            out = rec.listen(bypass_wake_word=True)
        assert out == "yes"
        record_mock.assert_called_once()

    def test_listen_triggers_on_wake_word_score(self):
        rec, _ = self._make_recognizer()
        rec.stream.read.return_value = np.zeros(1280, dtype=np.int16).tobytes()
        rec.wake_model.predict.return_value = {"hey_jarvis": 0.92}

        with patch("speech.recognizer.keyboard.is_pressed", return_value=False), patch.object(rec, "record_command", return_value="open notepad"):
            out = rec.listen()
        assert out == "open notepad"
        rec.wake_model.reset.assert_called_once()

    def test_listen_triggers_on_speak_hotkey(self):
        rec, _ = self._make_recognizer()
        with patch("speech.recognizer.keyboard.is_pressed", side_effect=lambda k: k == "ctrl+alt+space"), patch.object(rec, "record_command", return_value="hello"):
            out = rec.listen()
        assert out == "hello"

    def test_listen_triggers_on_text_hotkey(self):
        rec, _ = self._make_recognizer()
        with patch("speech.recognizer.keyboard.is_pressed", side_effect=lambda k: k == "ctrl+alt+t"), patch.object(rec, "_open_text_input_ui", return_value="typed command"), patch("speech.recognizer.time.sleep"):
            out = rec.listen()
        assert out == "typed command"

    def test_record_command_transcribes_and_cleans_up_temp_file(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        rec, pa_inst = self._make_recognizer()
        pa_inst.get_sample_size.return_value = 2

        # Simulate loud speech followed by silence
        loud = np.full(1280, 1000, dtype=np.int16).tobytes()
        quiet = np.zeros(1280, dtype=np.int16).tobytes()
        rec.stream.read.side_effect = [loud] + [quiet] * 25
        rec.whisper.transcribe.return_value = ([SimpleNamespace(text=" open chrome ")], None)

        with patch("speech.recognizer.keyboard.is_pressed", return_value=False):
            out = rec.record_command()

        assert out == "open chrome"
        assert not (tmp_path / "temp_command.wav").exists()

    def test_close_and_context_manager(self):
        rec, pa_inst = self._make_recognizer()
        stream = rec.stream
        with rec:
            pass
        stream.stop_stream.assert_called_once()
        stream.close.assert_called_once()
        pa_inst.terminate.assert_called_once()
        assert rec.stream is None
        assert rec.audio is None
