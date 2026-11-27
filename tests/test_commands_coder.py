import subprocess
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import pytest
from commands import coder


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    ws = tmp_path / "AI_Workspace"
    monkeypatch.setattr("commands.coder.Config.WORKSPACE_DIR", str(ws))
    return ws


class TestWriteCodeToFile:
    def test_saves_file_and_opens_vscode(self, workspace):
        ai = MagicMock()
        ai.generate_code.return_value = ("hello.py", "print('hello')", "Success")

        with patch("commands.coder.subprocess.Popen") as popen_mock:
            out = coder.write_code_to_file(ai, "write hello world")

        saved = workspace / "hello.py"
        assert saved.exists()
        assert saved.read_text(encoding="utf-8") == "print('hello')"
        popen_mock.assert_called_once()
        assert "opened hello.py" in out.lower()

    def test_handles_vscode_launch_failure(self, workspace):
        ai = MagicMock()
        ai.generate_code.return_value = ("hello.py", "print(1)", "Success")

        with patch("commands.coder.subprocess.Popen", side_effect=OSError("no code")):
            out = coder.write_code_to_file(ai, "write hello")
        assert "couldn't open vs code" in out.lower()

    def test_returns_status_when_generation_fails(self, workspace):
        ai = MagicMock()
        ai.generate_code.return_value = (None, None, "My AI brain is offline.")
        assert coder.write_code_to_file(ai, "write") == "My AI brain is offline."


class TestDebugActiveWindow:
    def test_debug_success(self):
        ai = MagicMock()
        ai.debug_code.return_value = "You missed a colon."
        with patch("commands.coder.pyautogui.hotkey"), patch("commands.coder.pyautogui.press"), patch("commands.coder.time.sleep"), patch("commands.coder.pyperclip.paste", return_value="def foo()\n  pass"), patch("commands.coder.pyperclip.copy") as copy_mock:
            out = coder.debug_active_window(ai, "what is wrong?")
        assert out == "You missed a colon."
        copy_mock.assert_called_with("")

    def test_debug_empty_clipboard(self):
        with patch("commands.coder.pyautogui.hotkey"), patch("commands.coder.pyautogui.press"), patch("commands.coder.time.sleep"), patch("commands.coder.pyperclip.paste", return_value=" "):
            out = coder.debug_active_window(MagicMock(), "debug")
        assert "couldn't read enough code" in out.lower()

    def test_debug_failsafe_exception(self):
        with patch("commands.coder.pyautogui.hotkey", side_effect=coder.pyautogui.FailSafeException()):
            out = coder.debug_active_window(MagicMock(), "debug")
        assert "safety mechanism" in out.lower()


class TestAutoBuildAndTest:
    def test_non_python_file_skips_execution(self, workspace):
        ai = MagicMock()
        ai.generate_code.return_value = ("index.html", "<h1>Hi</h1>", "Success")
        with patch("commands.coder.subprocess.Popen"):
            out = coder.auto_build_and_test(ai, "make webpage")
        assert "only run automated tests on python" in out.lower()
        assert (workspace / "index.html").exists()

    def test_python_passes_first_attempt(self, workspace):
        ai = MagicMock()
        ai.generate_code.return_value = ("ok.py", "print('ok')", "Success")
        ok_res = SimpleNamespace(returncode=0, stderr="")
        with patch("commands.coder.subprocess.run", return_value=ok_res), patch("commands.coder.subprocess.Popen"):
            out = coder.auto_build_and_test(ai, "write test")
        assert "runs perfectly" in out.lower()

    def test_python_fixes_bug_on_second_attempt(self, workspace):
        ai = MagicMock()
        ai.generate_code.return_value = ("buggy.py", "print(1/0)", "Success")
        ai.fix_code.return_value = "print(1)"
        fail_res = SimpleNamespace(returncode=1, stderr="ZeroDivisionError")
        ok_res = SimpleNamespace(returncode=0, stderr="")

        with patch("commands.coder.subprocess.run", side_effect=[fail_res, ok_res]), patch("commands.coder.subprocess.Popen"):
            out = coder.auto_build_and_test(ai, "divide")
        assert "successfully fixed them" in out.lower()
        ai.fix_code.assert_called_once()

    def test_python_exhausts_all_retries(self, workspace):
        ai = MagicMock()
        ai.generate_code.return_value = ("bad.py", "bad code", "Success")
        ai.fix_code.return_value = "still bad"
        fail_res = SimpleNamespace(returncode=1, stderr="SyntaxError")

        with patch("commands.coder.subprocess.run", return_value=fail_res):
            out = coder.auto_build_and_test(ai, "broken")
        assert "three times" in out.lower()

    def test_python_timeout(self, workspace):
        ai = MagicMock()
        ai.generate_code.return_value = ("loop.py", "while True: pass", "Success")
        with patch("commands.coder.subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="python", timeout=5)):
            out = coder.auto_build_and_test(ai, "loop")
        assert "timed out" in out.lower()


class TestEditAndFixActiveWindow:
    def test_edit_active_window_success(self):
        ai = MagicMock()
        ai.edit_code.return_value = "print('updated')"
        with patch("commands.coder.pyautogui.hotkey") as hk, patch("commands.coder.time.sleep"), patch("commands.coder.pyperclip.paste", return_value="print('old')"), patch("commands.coder.pyperclip.copy") as copy_mock:
            out = coder.edit_active_window(ai, "update print")
        assert out == "I have updated the file."
        copy_mock.assert_any_call("print('updated')")
        assert hk.call_count >= 4

    def test_edit_active_window_short_clipboard(self):
        with patch("commands.coder.pyautogui.hotkey"), patch("commands.coder.time.sleep"), patch("commands.coder.pyperclip.paste", return_value="ab"):
            out = coder.edit_active_window(MagicMock(), "edit")
        assert "couldn't read the code" in out.lower()

    def test_fix_active_window_success_and_no_fix(self):
        ai = MagicMock()
        ai.resolve_and_explain.return_value = ("Fixed typo.", "x = 1")
        with patch("commands.coder.pyautogui.hotkey"), patch("commands.coder.time.sleep"), patch("commands.coder.pyperclip.paste", return_value="x == 1\npass"), patch("commands.coder.pyperclip.copy"):
            out = coder.fix_active_window(ai, "fix")
        assert out == "Fixed typo."

        ai.resolve_and_explain.return_value = ("Could not parse.", None)
        with patch("commands.coder.pyautogui.hotkey"), patch("commands.coder.time.sleep"), patch("commands.coder.pyperclip.paste", return_value="x == 1\npass"):
            out2 = coder.fix_active_window(ai, "fix")
        assert out2 == "Could not parse."


class TestSolveScreenAndPaste:
    def test_solve_screen_problem_success(self, workspace):
        ai = MagicMock()
        ai.vision_query.return_value = "Find two sum of array."
        ai.generate_code.return_value = ("two_sum.py", "```python\ndef two_sum(): pass\n```", "Success")

        with patch("commands.coder.ImageGrab.grab", return_value=object()), patch("commands.coder.subprocess.Popen"):
            out = coder.solve_screen_problem(ai, "solve in python")

        assert "opened two_sum.py" in out.lower()
        assert (workspace / "two_sum.py").read_text(encoding="utf-8") == "def two_sum(): pass"

    def test_solve_screen_problem_unreadable(self):
        ai = MagicMock()
        ai.vision_query.return_value = "I couldn't analyze the image."
        with patch("commands.coder.ImageGrab.grab", return_value=object()):
            out = coder.solve_screen_problem(ai, "solve")
        assert "couldn't clearly read" in out.lower()

    def test_solve_and_paste_inline_and_standalone(self):
        ai = MagicMock()
        ai.vision_query.return_value = "Reverse a string."
        ai.generate_code.return_value = ("sol.py", "```python\nreturn s[::-1]\n```", "Success")

        # With starter code on clipboard -> inline completion
        with patch("commands.coder.ImageGrab.grab", return_value=object()), patch("commands.coder.pyperclip.paste", return_value="def rev(s):"), patch("commands.coder.pyperclip.copy") as copy_mock, patch("commands.coder.pyautogui.hotkey"), patch("commands.coder.time.sleep"):
            out = coder.solve_and_paste_at_cursor(ai, "python")
        assert out == "I have written the solution for you."
        assert "EXISTING STARTER CODE" in ai.generate_code.call_args.args[0]
        copy_mock.assert_any_call("return s[::-1]")

        # With empty clipboard -> standalone solution
        with patch("commands.coder.ImageGrab.grab", return_value=object()), patch("commands.coder.pyperclip.paste", return_value=""), patch("commands.coder.pyperclip.copy"), patch("commands.coder.pyautogui.hotkey"), patch("commands.coder.time.sleep"):
            coder.solve_and_paste_at_cursor(ai, "python")
        assert "standalone" in ai.generate_code.call_args.args[0].lower()
