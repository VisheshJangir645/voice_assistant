import os
import re
import time
import threading
import webbrowser
import keyboard
import pyautogui
import pyperclip
from speech.recognizer import SpeechRecognizer
from speech.tts import TextToSpeech
from core.context_manager import ContextManager
from core.ai_brain import AIBrain
from core import memory
from commands import (
    weather,
    web_search,
    reminders,
    system_ops,
    knowledge,
    media,
    coder,
    vision,
    tool_runner,
)
from utils.logger import setup_logger
from utils.text import strip_markdown
from config import Config

logger = setup_logger("Engine")


class AssistantEngine:
    """Main voice assistant loop, intent dispatcher, and hotkey controller."""

    WEB_APPS = {
        "youtube": "https://www.youtube.com",
        "google": "https://www.google.com",
        "gmail": "https://mail.google.com",
        "github": "https://github.com",
        "chat gpt": "https://chat.openai.com",
        "netflix": "https://www.netflix.com",
    }

    LOCAL_APPS = {
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "command prompt": "cmd.exe",
        "vs code": "code",
        "spotify": "spotify.exe",
        "settings": "start ms-settings:",
    }

    def __init__(self):
        self.stt = SpeechRecognizer()
        self.tts = TextToSpeech()
        self.context = ContextManager()
        self.reminder_mgr = reminders.ReminderManager(self.tts)
        self.ai = AIBrain()
        self.running = True
        self.mode = "offline"
        self.pending_solution = ""

        self.intent_handlers = {
            "EXIT": self._handle_exit,
            "TYPE_TEXT": self._handle_type_text,
            "OPEN_APP": self._handle_open_app,
            "SEARCH_WEB": self._handle_search_web,
            "SYSTEM_CONTROL": self._handle_system_control,
            "TERMINAL_COMMAND": self._handle_terminal_command,
            "GET_WEATHER": self._handle_weather,
            "SET_REMINDER": self._handle_set_reminder,
            "MEDIA_CONTROL": self._handle_media_control,
            "REMEMBER_FACT": self._handle_remember_fact,
            "SYSTEM_DIAGNOSTICS": self._handle_system_diagnostics,
            "TELL_JOKE": self._handle_tell_joke,
            "WIKIPEDIA": self._handle_wikipedia,
            "AGENT_CODE": self._handle_agent_code,
            "VISION_COMMAND": self._handle_vision_command,
            "EDIT_CODE": self._handle_edit_code,
            "FIX_CODE": self._handle_fix_code,
            "USE_FACT_CHECKER": self._handle_fact_checker,
            "SOLVE_SCREEN_PROBLEM": self._handle_solve_screen_problem,
            "PASTE_SOLUTION": self._handle_paste_solution,
            "WRITE_CODE": self._handle_write_code,
            "DEBUG_CODE": self._handle_debug_code,
        }

        keyboard.add_hotkey("ctrl+alt+r", self._capture_and_solve_problem, suppress=True)
        keyboard.add_hotkey("ctrl+alt+p", self._type_pending_solution, suppress=True)

    def _capture_and_solve_problem(self):
        def run_task():
            keyboard.release("ctrl")
            keyboard.release("alt")
            keyboard.release("r")
            time.sleep(0.5)

            self.tts.speak("Reading problem statement.", mode=self.mode, language="en")
            pyperclip.copy("")
            pyautogui.hotkey("ctrl", "a")
            time.sleep(0.1)
            pyautogui.hotkey("ctrl", "c")
            time.sleep(0.1)

            problem_text = pyperclip.paste()
            if not problem_text.strip():
                self.tts.speak("I couldn't read any text from the screen.", mode=self.mode, language="en")
                return

            self.tts.speak("Analyzing problem...", mode=self.mode, language="en")
            instruction = "Provide only the pure code solution to this problem. Do not use markdown like ```python."

            _, code, status = self.ai.generate_code(f"{instruction}\n\n{problem_text}", mode=self.mode)
            if code and status == "Success":
                self.pending_solution = strip_markdown(code)
                self.tts.speak(
                    "Solution generated and ready. Press Control Alt P to type it out.",
                    mode=self.mode,
                    language="en",
                )
            else:
                self.tts.speak("I encountered an error generating the solution.", mode=self.mode, language="en")

        threading.Thread(target=run_task, daemon=True).start()

    def _type_pending_solution(self):
        def run_task():
            keyboard.release("ctrl")
            keyboard.release("alt")
            keyboard.release("p")
            time.sleep(0.5)

            if not self.pending_solution:
                self.tts.speak("There is no pending solution to type.", mode=self.mode, language="en")
                return

            self.tts.speak("Typing solution...", mode=self.mode, language="en")
            keyboard.release("ctrl")
            keyboard.release("alt")
            pyperclip.copy(self.pending_solution)
            time.sleep(0.05)
            pyautogui.hotkey("ctrl", "v")
            self.pending_solution = ""

        threading.Thread(target=run_task, daemon=True).start()

    def run(self):
        self.tts.speak("System active. Starting in secure offline mode.", mode=self.mode, language="en")
        time.sleep(1)

        try:
            while self.running:
                if self.tts.is_busy():
                    time.sleep(0.2)
                    continue

                text = self.stt.listen()
                if self.tts.is_busy():
                    continue

                if text:
                    self.process_command(text)
                else:
                    time.sleep(0.1)
        finally:
            self.reminder_mgr.stop()
            self.tts.stop()
            self.stt.close()

    def process_command(self, text):
        text_lower = text.lower()

        if "switch to offline" in text_lower or "go offline" in text_lower:
            self.mode = "offline"
            self.tts.speak("Severing network connections. I am now operating locally.", mode=self.mode, language="en")
            return

        if "switch to online" in text_lower or "go online" in text_lower:
            self.mode = "online"
            self.tts.speak("Network restored. Cloud access enabled.", mode=self.mode, language="en")
            return

        logger.info(f"🧠 Routing intent dynamically... (Mode: {self.mode})")
        routed_data = self.ai.analyze_intent_dynamically(text, mode=self.mode)

        if routed_data and routed_data.get("error") == "network_down":
            logger.warning("🌐 Cloud connection lost! Auto-shifting to OFFLINE mode.")
            self.mode = "offline"
            self.tts.speak(
                "I have lost connection to the cloud. Shifting to local offline mode.",
                mode=self.mode,
                language="en",
            )
            routed_data = self.ai.analyze_intent_dynamically(text, mode=self.mode)

        if not routed_data:
            logger.warning("Dynamic routing failed. Falling back to raw chat.")
            response = self.ai.ask(text, mode=self.mode)

            if response == "NETWORK_DOWN_ERROR":
                self.mode = "offline"
                self.tts.speak(
                    "I have lost connection to the cloud. Shifting to local offline mode.",
                    mode=self.mode,
                    language="en",
                )
                response = self.ai.ask(text, mode=self.mode)

            self.tts.speak(response, mode=self.mode, language="en")
            return

        intent = routed_data.get("intent", "CHAT")
        parameters = routed_data.get("parameters", {})
        language = routed_data.get("language", "en")
        ai_response = routed_data.get("ai_response", "")

        logger.info(f"Routed -> Intent: {intent} | Lang: {language} | Params: {parameters}")

        if self.mode == "offline" and intent in {"SEARCH_WEB", "GET_WEATHER", "NEWS", "WIKIPEDIA"}:
            self.tts.speak("I cannot do that in offline mode.", mode=self.mode, language="en")
            return

        if ai_response:
            self.tts.speak(ai_response, mode=self.mode, language=language)
            if intent == "CHAT":
                time.sleep(0.1)
                return

        self.execute_intent(intent, text, parameters, language)
        time.sleep(0.1)

    def execute_intent(self, intent, text, parameters, language):
        handler = self.intent_handlers.get(intent)
        if handler:
            handler(text, parameters, language)

    def _speak_if_present(self, response, language="en"):
        if response:
            self.tts.speak(response, mode=self.mode, language=language)

    def _handle_exit(self, text, parameters, language):
        self.running = False

    def _handle_type_text(self, text, parameters, language):
        text_to_type = parameters.get("text_to_type", "")
        if text_to_type:
            logger.info(f"Typing (Instant Paste): {text_to_type}")
            pyperclip.copy(text_to_type)
            time.sleep(0.05)
            pyautogui.hotkey("ctrl", "v")

    def _handle_open_app(self, text, parameters, language):
        app_name = parameters.get("app_name", "")
        if not app_name:
            clean_target = re.sub(r"\b(open|launch|start|please|on google|on the web)\b", "", text.lower()).strip()
        else:
            clean_target = app_name.lower()

        if not clean_target:
            return

        if "explorer" in clean_target or "drive" in text.lower():
            drive_match = re.search(r"drive\s+([a-z])", text.lower())
            if drive_match:
                drive_letter = drive_match.group(1).upper()
                os.system(f"explorer {drive_letter}:\\")
            else:
                os.system("explorer")
            return

        if clean_target in self.WEB_APPS:
            webbrowser.open(self.WEB_APPS[clean_target])
        elif clean_target in self.LOCAL_APPS:
            os.system(f"start {self.LOCAL_APPS[clean_target]}")
        else:
            webbrowser.open(f"https://www.{clean_target.replace(' ', '')}.com")

    def _handle_search_web(self, text, parameters, language):
        query = parameters.get("query", "")
        if not query:
            query = (
                text.lower()
                .replace("search google for", "")
                .replace("search the web for", "")
                .replace("search google", "")
                .strip()
            )
        if query:
            response = web_search.search_the_web(query)
            self._speak_if_present(response)

    def _handle_system_control(self, text, parameters, language):
        command_text = parameters.get("command", text)
        response = system_ops.execute_system_command(command_text)
        if response and response != "I couldn't understand that system command.":
            self.tts.speak(response, mode=self.mode, language="en")

    def _handle_terminal_command(self, text, parameters, language):
        raw_command = parameters.get("command", "") or self.ai.translate_to_terminal(text, mode=self.mode)
        if not raw_command:
            self.tts.speak("I couldn't figure out the right command for that.", mode=self.mode, language=language)
            return

        self.tts.speak(
            f"The command is: {raw_command}. Do you want me to execute this?",
            mode=self.mode,
            language=language,
        )
        while self.tts.is_busy():
            time.sleep(0.1)

        positive_words = {"yes", "yeah", "yep", "yup", "execute", "proceed", "sí", "si", "oui", "ha", "haan"}
        negative_words = {"no", "cancel", "stop", "abort", "non", "nahin"}

        attempts = 0
        while attempts < 3:
            auth_response = self.stt.listen(bypass_wake_word=True)
            if auth_response:
                auth_lower = auth_response.lower()
                auth_words = set(re.findall(r"\b\w+\b", auth_lower))

                if auth_words.intersection(positive_words) or "do it" in auth_lower:
                    self.tts.speak("Executing now.", mode=self.mode, language=language)
                    while self.tts.is_busy():
                        time.sleep(0.1)
                    result = system_ops.run_terminal_command(raw_command)
                    self.tts.speak(result, mode=self.mode, language="en")
                    return
                if auth_words.intersection(negative_words) or "don't" in auth_lower:
                    self.tts.speak("Command aborted.", mode=self.mode, language=language)
                    return

                self.tts.speak("I need a clear yes or no.", mode=self.mode, language=language)
                while self.tts.is_busy():
                    time.sleep(0.1)
            attempts += 1

        self.tts.speak("Authorization timed out. Aborting.", mode=self.mode, language=language)

    def _handle_weather(self, text, parameters, language):
        city = parameters.get("city", "") or self.context.get_last_city()
        if city:
            self.context.update(text, "GET_WEATHER", {"city": city})
            response = weather.get_weather(city)
            self._speak_if_present(response)

    def _handle_set_reminder(self, text, parameters, language):
        dt = parameters.get("time", text)
        response = self.reminder_mgr.add_reminder(text, dt)
        self._speak_if_present(response, language=language)

    def _handle_media_control(self, text, parameters, language):
        self._speak_if_present(media.control_media(text))

    def _handle_remember_fact(self, text, parameters, language):
        name_esc = re.escape(getattr(Config, "ASSISTANT_NAME", "Jarvis"))
        pattern = rf"^({name_esc}\s+|jarvis\s+|alexa\s+)?(and\s+)?(remember that|remember|memorize this|store this fact for later|write this down)\s*"
        fact_to_save = re.sub(pattern, "", text, flags=re.IGNORECASE).strip()
        if fact_to_save:
            self._speak_if_present(memory.save_fact(fact_to_save))

    def _handle_system_diagnostics(self, text, parameters, language):
        self._speak_if_present(system_ops.get_system_status())

    def _handle_tell_joke(self, text, parameters, language):
        self._speak_if_present(knowledge.tell_joke())

    def _handle_wikipedia(self, text, parameters, language):
        self._speak_if_present(knowledge.search_wikipedia(text))

    def _handle_agent_code(self, text, parameters, language):
        self._speak_if_present(coder.auto_build_and_test(self.ai, text))

    def _handle_vision_command(self, text, parameters, language):
        self._speak_if_present(vision.analyze_screen(self.ai, text))

    def _handle_edit_code(self, text, parameters, language):
        self._speak_if_present(coder.edit_active_window(self.ai, text))

    def _handle_fix_code(self, text, parameters, language):
        self._speak_if_present(coder.fix_active_window(self.ai, text))

    def _handle_fact_checker(self, text, parameters, language):
        self._speak_if_present(tool_runner.use_fact_checker(self.ai, text))

    def _handle_solve_screen_problem(self, text, parameters, language):
        self._speak_if_present(coder.solve_screen_problem(self.ai, text))

    def _handle_paste_solution(self, text, parameters, language):
        pyperclip.copy("")
        self.tts.speak("Click your code editor now.", mode=self.mode, language="en")
        time.sleep(2)
        self._speak_if_present(coder.solve_and_paste_at_cursor(self.ai, text))

    def _handle_write_code(self, text, parameters, language):
        self._speak_if_present(coder.write_code_to_file(self.ai, text))

    def _handle_debug_code(self, text, parameters, language):
        self.tts.speak("Click your code editor now.", mode=self.mode, language="en")
        while self.tts.is_busy():
            time.sleep(0.1)
        time.sleep(3)
        self._speak_if_present(coder.debug_active_window(self.ai, text))
