from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import pytest
from commands.reminders import ReminderManager
from commands import system_ops


class TestReminderManager:
    def _make_manager(self, tmp_path, monkeypatch):
        rem_file = tmp_path / "reminders.json"
        monkeypatch.setattr("commands.reminders.Config.REMINDERS_PATH", str(rem_file))
        # Prevent background thread from spinning forever during tests
        with patch("commands.reminders.threading.Thread"):
            mgr = ReminderManager(MagicMock())
        return mgr, rem_file

    def test_add_reminder_with_datetime(self, tmp_path, monkeypatch):
        mgr, rem_file = self._make_manager(tmp_path, monkeypatch)
        target = datetime.now() + timedelta(minutes=10)
        out = mgr.add_reminder("Buy milk", target)
        assert target.strftime("%H:%M") in out
        assert len(mgr.reminders) == 1
        assert rem_file.exists()

    def test_add_reminder_with_string_time_parsed(self, tmp_path, monkeypatch):
        mgr, _ = self._make_manager(tmp_path, monkeypatch)
        target = datetime(2026, 11, 27, 15, 30)
        with patch("commands.reminders.dateparser.parse", return_value=target):
            out = mgr.add_reminder("Call Bob", "in 10 minutes")
        assert "15:30" in out
        assert len(mgr.reminders) == 1

    def test_add_reminder_with_invalid_string_time(self, tmp_path, monkeypatch):
        mgr, _ = self._make_manager(tmp_path, monkeypatch)
        with patch("commands.reminders.dateparser.parse", return_value=None):
            out = mgr.add_reminder("Call Bob", "nonsense time")
        assert "couldn't understand" in out.lower()
        assert len(mgr.reminders) == 0

    def test_check_reminders_triggers_due_and_keeps_future(self, tmp_path, monkeypatch):
        mgr, _ = self._make_manager(tmp_path, monkeypatch)
        past = (datetime.now() - timedelta(minutes=5)).isoformat()
        future = (datetime.now() + timedelta(minutes=30)).isoformat()
        mgr.reminders = [
            {"task": "Past task", "time": past},
            {"task": "Future task", "time": future},
        ]

        # Run a single iteration of _check_reminders by stopping loop inside sleep
        def stop_loop(_):
            mgr.running = False

        with patch("commands.reminders.time.sleep", side_effect=stop_loop):
            mgr._check_reminders()

        mgr.tts.speak.assert_called_once_with("Reminder: Past task")
        assert len(mgr.reminders) == 1
        assert mgr.reminders[0]["task"] == "Future task"

    def test_stop_sets_running_false_and_lock_exists(self, tmp_path, monkeypatch):
        mgr, _ = self._make_manager(tmp_path, monkeypatch)
        assert mgr.running is True
        assert hasattr(mgr, "_lock")
        mgr.stop()
        assert mgr.running is False

    def test_load_corrupted_reminders_returns_empty_list(self, tmp_path, monkeypatch):
        rem_file = tmp_path / "reminders.json"
        rem_file.write_text("{corrupt", encoding="utf-8")
        monkeypatch.setattr("commands.reminders.Config.REMINDERS_PATH", str(rem_file))
        with patch("commands.reminders.threading.Thread"):
            mgr = ReminderManager(MagicMock())
        assert mgr.reminders == []


class TestSystemOps:
    def test_type_for_me_with_text_and_empty(self):
        with patch("commands.system_ops.pyautogui.write") as write_mock:
            out = system_ops.execute_system_command("type for me hello world")
        write_mock.assert_called_once_with("hello world", interval=0.02)
        assert out == "Done typing."

        assert "what exactly" in system_ops.execute_system_command("type for me").lower()

    @pytest.mark.parametrize(
        "cmd,method,args",
        [
            ("press enter", "press", ("enter",)),
            ("copy that", "hotkey", ("ctrl", "c")),
            ("paste text", "hotkey", ("ctrl", "v")),
            ("select all", "hotkey", ("ctrl", "a")),
            ("close window", "hotkey", ("alt", "f4")),
            ("task manager", "hotkey", ("ctrl", "shift", "esc")),
            ("minimize all", "hotkey", ("win", "d")),
            ("mute", "press", ("volumemute",)),
        ],
    )
    def test_keyboard_and_window_commands(self, cmd, method, args):
        with patch(f"commands.system_ops.pyautogui.{method}") as mock_fn:
            out = system_ops.execute_system_command(cmd)
        mock_fn.assert_called_once_with(*args)
        assert out != "I couldn't understand that system command."

    def test_switch_window(self):
        with patch("commands.system_ops.pyautogui.keyDown") as kd, patch("commands.system_ops.pyautogui.press") as pr, patch("commands.system_ops.pyautogui.keyUp") as ku:
            out = system_ops.execute_system_command("switch window")
        kd.assert_called_once_with("alt")
        pr.assert_called_once_with("tab")
        ku.assert_called_once_with("alt")
        assert "switching" in out.lower()

    def test_volume_up_and_down(self):
        with patch("commands.system_ops.pyautogui.press") as pr:
            assert "up" in system_ops.execute_system_command("volume up").lower()
            pr.assert_called_with("volumeup", presses=5)

            assert "down" in system_ops.execute_system_command("volume down").lower()
            pr.assert_called_with("volumedown", presses=5)

    def test_brightness_up_down_and_error(self):
        with patch("commands.system_ops.sbc.get_brightness", return_value=[90]), patch("commands.system_ops.sbc.set_brightness") as sb:
            assert "increasing" in system_ops.execute_system_command("brightness up").lower()
            sb.assert_called_once_with(100)

        with patch("commands.system_ops.sbc.get_brightness", return_value=[10]), patch("commands.system_ops.sbc.set_brightness") as sb:
            assert "dimming" in system_ops.execute_system_command("brightness down").lower()
            sb.assert_called_once_with(0)

        with patch("commands.system_ops.sbc.get_brightness", side_effect=RuntimeError("no ddc")):
            assert "cannot control" in system_ops.execute_system_command("brightness up").lower()

    @pytest.mark.parametrize(
        "cmd,expected_sys_cmd",
        [
            ("open file explorer", "explorer"),
            ("lock screen", "rundll32.exe user32.dll,LockWorkStation"),
            ("shutdown", "shutdown /s /t 5"),
            ("restart computer", "shutdown /r /t 5"),
        ],
    )
    def test_os_and_power_commands(self, cmd, expected_sys_cmd):
        with patch("commands.system_ops.os.system") as os_mock:
            system_ops.execute_system_command(cmd)
        os_mock.assert_called_once_with(expected_sys_cmd)

    def test_unknown_system_command(self):
        assert system_ops.execute_system_command("do a backflip") == "I couldn't understand that system command."

    def test_get_system_status_normal_and_high_usage(self):
        mem = SimpleNamespace(percent=50.0, available=8 * (1024**3))
        bat = SimpleNamespace(percent=80, power_plugged=True)
        with patch("commands.system_ops.psutil.cpu_percent", return_value=25.0), patch("commands.system_ops.psutil.virtual_memory", return_value=mem), patch("commands.system_ops.psutil.sensors_battery", return_value=bat):
            report = system_ops.get_system_status()
        assert "25.0 percent" in report
        assert "80 percent" in report
        assert "plugged in" in report
        assert "Warning" not in report

        mem_high = SimpleNamespace(percent=95.0, available=0.5 * (1024**3))
        with patch("commands.system_ops.psutil.cpu_percent", return_value=92.0), patch("commands.system_ops.psutil.virtual_memory", return_value=mem_high), patch("commands.system_ops.psutil.sensors_battery", return_value=None):
            warn_report = system_ops.get_system_status()
        assert "Warning: Your CPU usage is very high" in warn_report

    def test_run_terminal_command(self):
        with patch("commands.system_ops.os.system") as os_mock:
            out = system_ops.run_terminal_command("dir")
        os_mock.assert_called_once_with('start cmd.exe /k "dir"')
        assert "executed successfully" in out.lower()
