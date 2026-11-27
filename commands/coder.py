import os
import subprocess
import sys
import time
import pyautogui
import pyperclip
from PIL import ImageGrab
from config import Config
from utils.logger import setup_logger
from utils.text import strip_markdown

logger = setup_logger("Coder")


def _get_workspace_dir():
    os.makedirs(Config.WORKSPACE_DIR, exist_ok=True)
    return Config.WORKSPACE_DIR


def _paste_text(text):
    """Paste text reliably into the active window via clipboard."""
    pyperclip.copy(text)
    time.sleep(0.1)
    pyautogui.hotkey("ctrl", "v")
    time.sleep(0.1)
    pyperclip.copy("")


def write_code_to_file(ai_brain, voice_prompt):
    workspace_dir = _get_workspace_dir()
    filename, code_content, status = ai_brain.generate_code(voice_prompt)

    if code_content and filename:
        filepath = os.path.join(workspace_dir, filename)
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(code_content)
        except Exception as e:
            logger.error(f"File Save Error: {e}")
            return "I wrote the code, but failed to save it to your drive."

        try:
            subprocess.Popen(["code", filepath], shell=True)
            return f"I have written the code and opened {filename} in your editor."
        except Exception as e:
            logger.error(f"VS Code Launch Error: {e}")
            return f"I saved the file as {filename} in your AI Workspace, but couldn't open VS Code."

    return status


def debug_active_window(ai_brain, voice_prompt):
    try:
        pyautogui.hotkey("ctrl", "a")
        time.sleep(0.1)
        pyautogui.hotkey("ctrl", "c")
        time.sleep(0.1)
        pyautogui.press("right")

        code_content = pyperclip.paste()
        if not isinstance(code_content, str):
            return "I copied something, but it wasn't text. Please click inside your code editor."
        if not code_content or len(code_content.strip()) < 5:
            return "I couldn't read enough code. Please make sure your code editor is active."

        response = ai_brain.debug_code(code_content, voice_prompt)
        pyperclip.copy("")
        return response
    except pyautogui.FailSafeException:
        return "My safety mechanism was triggered. Please move your mouse away from the corners of the screen."
    except Exception as e:
        logger.error(f"Screen Reader Error: {e}")
        return "I encountered an error while trying to read your screen."


def auto_build_and_test(ai_brain, voice_prompt):
    workspace_dir = _get_workspace_dir()
    logger.info("Drafting initial code...")

    safe_prompt = voice_prompt + """
    CRITICAL: This code will be executed in a headless automated testing environment.
    DO NOT use input() prompts, infinite while-loops, or GUI windows (like tkinter or pygame)
    unless specifically asked. Hardcode test variables instead so the script can run to completion."""

    filename, code_content, status = ai_brain.generate_code(safe_prompt)
    if not code_content or not filename:
        return status

    filepath = os.path.join(workspace_dir, filename)

    if not filename.endswith(".py"):
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(code_content)
        subprocess.Popen(["code", filepath], shell=True)
        return f"I wrote {filename}, but I currently only run automated tests on Python scripts."

    max_retries = 3
    for attempt in range(max_retries):
        logger.info(f"🔄 Test Attempt {attempt + 1}/{max_retries}...")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(code_content)

        try:
            result = subprocess.run([sys.executable, filepath], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                logger.info("✅ Code executed successfully!")
                subprocess.Popen(["code", filepath], shell=True)
                if attempt > 0:
                    return "I ran into some bugs, but I successfully fixed them. The working script is now open."
                return f"Success. I wrote and tested {filename} and it runs perfectly."

            error_msg = result.stderr.strip()
            logger.warning(f"❌ Execution Failed:\n{error_msg}")
            if attempt < max_retries - 1:
                code_content = ai_brain.fix_code(code_content, error_msg)
        except subprocess.TimeoutExpired:
            logger.warning("⏱️ Script timed out.")
            return "I wrote the script, but it timed out or got stuck in an infinite loop during testing."

    return "I tried to fix the code three times, but I couldn't resolve all the errors. I have saved the final attempt for you to review."


def edit_active_window(ai_brain, voice_prompt):
    try:
        logger.info("Grabbing code from active window for editing...")
        pyautogui.hotkey("ctrl", "a")
        time.sleep(0.2)
        pyautogui.hotkey("ctrl", "c")
        time.sleep(0.2)

        existing_code = pyperclip.paste()
        if not isinstance(existing_code, str) or len(existing_code.strip()) < 5:
            return "I couldn't read the code. Please make sure your code editor is open and focused."

        updated_code = ai_brain.edit_code(existing_code, voice_prompt)
        if not updated_code:
            return "I encountered an error while trying to rewrite the code."

        pyautogui.hotkey("ctrl", "a")
        time.sleep(0.2)
        _paste_text(updated_code)
        return "I have updated the file."
    except Exception as e:
        logger.error(f"Macro Error: {e}")
        return "My keyboard macro failed to execute."


def fix_active_window(ai_brain, voice_prompt):
    try:
        logger.info("Grabbing broken code from active window...")
        pyautogui.hotkey("ctrl", "a")
        time.sleep(0.2)
        pyautogui.hotkey("ctrl", "c")
        time.sleep(0.2)

        broken_code = pyperclip.paste()
        if not isinstance(broken_code, str) or len(broken_code.strip()) < 5:
            return "I couldn't read the code. Please make sure your code editor is open."

        explanation, fixed_code = ai_brain.resolve_and_explain(broken_code, voice_prompt)
        if not fixed_code:
            return explanation

        pyautogui.hotkey("ctrl", "a")
        time.sleep(0.2)
        _paste_text(fixed_code)
        return explanation
    except Exception as e:
        logger.error(f"Macro Error: {e}")
        return "My debugging macro failed to execute."


def solve_screen_problem(ai_brain, voice_prompt):
    """Capture the screen, extract the coding problem, generate a solution, and open it in VS Code."""
    try:
        logger.info("📸 Capturing screen to read the coding problem...")
        screenshot = ImageGrab.grab()
        extraction_prompt = (
            "Read the programming problem visible on this screen. "
            "Extract the exact requirements, constraints, inputs, and expected outputs. "
            "Return ONLY the problem summary."
        )
        problem_statement = ai_brain.vision_query(screenshot, extraction_prompt)

        if not problem_statement or "couldn't analyze" in problem_statement.lower():
            return "I couldn't clearly read a problem statement on your screen."

        prompt_for_coder = (
            f"Solve this problem: {problem_statement}\n"
            f"User Constraints: {voice_prompt}\n"
            "Write a clean, complete standalone solution."
        )
        filename, code_content, status = ai_brain.generate_code(prompt_for_coder)
        if not code_content or not filename:
            return status or "I couldn't generate the code for that."

        workspace_dir = _get_workspace_dir()
        filepath = os.path.join(workspace_dir, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(strip_markdown(code_content))

        try:
            subprocess.Popen(["code", filepath], shell=True)
            return f"I solved the problem and opened {filename} in your editor."
        except Exception as e:
            logger.error(f"VS Code Launch Error: {e}")
            return f"I solved the problem and saved it to {filename}."
    except Exception as e:
        logger.error(f"Solve Screen Problem Error: {e}")
        return "I encountered an error while solving the problem on your screen."


def solve_and_paste_at_cursor(ai_brain, voice_prompt):
    """Dynamically switches between inline-completion and full-generation based on clipboard."""
    try:
        starter_code = pyperclip.paste().strip()

        logger.info("📸 Taking a screenshot to read the problem constraints...")
        screenshot = ImageGrab.grab()

        extraction_prompt = """Read the programming problem visible on this screen.
        Extract the exact requirements, constraints, inputs, and expected outputs.
        Return ONLY the problem summary."""

        problem_statement = ai_brain.vision_query(screenshot, extraction_prompt)
        if not problem_statement or "couldn't analyze" in problem_statement.lower():
            return "I couldn't clearly read a problem statement on your screen."

        logger.info("🧠 Generating code solution...")

        if starter_code:
            logger.info(f"📋 Found {len(starter_code)} characters of starter code. Using inline-completion.")
            prompt_for_coder = f"""Solve this problem: {problem_statement}

            User Constraints: {voice_prompt}

            EXISTING STARTER CODE (From Clipboard):
            {starter_code}

            CRITICAL ARCHITECTURE INSTRUCTIONS:
            1. The user already has the STARTER CODE in their editor. Their cursor is positioned exactly where the missing logic needs to go.
            2. You MUST output ONLY the new lines of code needed to solve the problem (the inner logic).
            3. DO NOT repeat the class definitions, method signatures, boilerplate, or imports provided in the starter code.
            4. Output ONLY the raw, functional code. No markdown formatting, no backticks, no conversational text."""
        else:
            logger.info("📋 No starter code detected. Generating full standalone solution.")
            prompt_for_coder = f"""Solve this problem: {problem_statement}

            User Constraints: {voice_prompt}

            CRITICAL ARCHITECTURE INSTRUCTIONS:
            1. Write the complete, standalone code to solve this problem.
            2. Output ONLY the raw, functional code. No markdown formatting, no backticks, no conversational text. I am pasting this directly into my IDE."""

        _, code_content, _ = ai_brain.generate_code(prompt_for_coder)
        if not code_content:
            return "I couldn't generate the code for that."

        clean_code = strip_markdown(code_content)
        logger.info("📋 Pasting solution into active window...")
        time.sleep(0.5)
        _paste_text(clean_code)

        return "I have written the solution for you."
    except Exception as e:
        logger.error(f"Typing Error: {e}")
        return "I encountered a critical error while trying to paste the code."
