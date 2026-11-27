import os
import re
import time
import webbrowser
from speech.recognizer import SpeechRecognizer
from speech.tts import TextToSpeech
from core.context_manager import ContextManager
from core.ai_brain import AIBrain
from commands import weather, app_control, web_search, reminders, system_ops, knowledge, media, coder, vision
from config import Config
from utils.logger import setup_logger
from core import memory
from commands import tool_runner

logger = setup_logger("Engine")

class AssistantEngine:
    def __init__(self):
        self.stt = SpeechRecognizer()
        self.tts = TextToSpeech()
        self.context = ContextManager()
        self.reminder_mgr = reminders.ReminderManager(self.tts)
        self.ai = AIBrain()
        self.running = True
        self.mode = "offline" 
        self.pending_solution = ""
        
        import keyboard
        keyboard.add_hotkey('ctrl+alt+r', self._capture_and_solve_problem, suppress=True)
        keyboard.add_hotkey('ctrl+alt+p', self._type_pending_solution, suppress=True)

    def _capture_and_solve_problem(self):
        import pyautogui
        import pyperclip
        import threading
        import keyboard

        def run_task():
            # Release physical keys forcefully so OS doesn't interpret CTRL+ALT+A
            keyboard.release('ctrl')
            keyboard.release('alt')
            keyboard.release('r')
            time.sleep(0.5) 
            
            self.tts.speak("Reading problem statement.", mode=self.mode, language="en")
            pyperclip.copy('')
            pyautogui.hotkey('ctrl', 'a')
            time.sleep(0.1)
            pyautogui.hotkey('ctrl', 'c')
            time.sleep(0.1)
            
            problem_text = pyperclip.paste()
            if not problem_text.strip():
                self.tts.speak("I couldn't read any text from the screen.", mode=self.mode, language="en")
                return
                
            self.tts.speak("Analyzing problem...", mode=self.mode, language="en")
            instruction = "Provide only the pure code solution to this problem. Do not use markdown like ```python."
            
            filename, code, status = self.ai.generate_code(f"{instruction}\n\n{problem_text}", mode=self.mode)
            
            if code and status == "Success":
                self.pending_solution = code.replace('```python', '').replace('```', '')
                self.tts.speak("Solution generated and ready. Press Control Alt P to type it out.", mode=self.mode, language="en")
            else:
                self.tts.speak("I encountered an error generating the solution.", mode=self.mode, language="en")

        threading.Thread(target=run_task, daemon=True).start()

    def _type_pending_solution(self):
        import pyautogui
        import threading
        import keyboard
        import time
        
        def run_task():
            # Release physical macro keys to prevent rogue system shortcuts (like Ctrl+T or Alt+Tab)
            keyboard.release('ctrl')
            keyboard.release('alt')
            keyboard.release('p')
            time.sleep(0.5)

            if not self.pending_solution:
                self.tts.speak("There is no pending solution to type.", mode=self.mode, language="en")
                return
                
            self.tts.speak("Typing solution...", mode=self.mode, language="en")
            # Clear physical keys again just in case the user lingered
            keyboard.release('ctrl')
            keyboard.release('alt')
            pyautogui.write(self.pending_solution, interval=0.01)
            self.pending_solution = "" 
            
        threading.Thread(target=run_task, daemon=True).start()

    def run(self):
        self.tts.speak("System active. Starting in secure offline mode.", mode=self.mode, language="en")
        time.sleep(1) 
        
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
            self.tts.speak("I have lost connection to the cloud. Shifting to local offline mode.", mode=self.mode, language="en")
            routed_data = self.ai.analyze_intent_dynamically(text, mode=self.mode)
        
        if not routed_data:
            logger.warning("Dynamic routing failed. Falling back to raw chat.")
            response = self.ai.ask(text, mode=self.mode)
            
            if response == "NETWORK_DOWN_ERROR":
                self.mode = "offline"
                self.tts.speak("I have lost connection to the cloud. Shifting to local offline mode.", mode=self.mode, language="en")
                response = self.ai.ask(text, mode=self.mode)
                
            self.tts.speak(response, mode=self.mode, language="en")
            return
            
        intent = routed_data.get("intent", "CHAT")
        parameters = routed_data.get("parameters", {})
        language = routed_data.get("language", "en")
        ai_response = routed_data.get("ai_response", "")

        logger.info(f"Routed -> Intent: {intent} | Lang: {language} | Params: {parameters}")

        if self.mode == "offline" and intent in ["SEARCH_WEB", "GET_WEATHER", "NEWS", "WIKIPEDIA"]:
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
        if intent == "EXIT":
            self.running = False
            return
            
        if intent == "TYPE_TEXT":
            text_to_type = parameters.get("text_to_type", "")
            if text_to_type:
                import pyautogui
                import pyperclip
                logger.info(f"Typing (Instant Paste): {text_to_type}")
                pyperclip.copy(text_to_type)
                time.sleep(0.05)
                pyautogui.hotkey('ctrl', 'v')
            return

        if intent == "OPEN_APP":
            app_name = parameters.get("app_name", "")
            if not app_name:
                clean_target = re.sub(r'\b(open|launch|start|please|on google|on the web)\b', '', text.lower()).strip()
            else:
                clean_target = app_name.lower()
            
            if not clean_target: return

            # --- FIXED: NATIVE FILE EXPLORER & DRIVE ROUTING ---
            if "explorer" in clean_target or "drive" in text.lower():
                # Extract drive letter if they said "drive C" or "drive D"
                drive_match = re.search(r'drive\s+([a-z])', text.lower())
                if drive_match:
                    drive_letter = drive_match.group(1).upper()
                    os.system(f"explorer {drive_letter}:\\")
                else:
                    os.system("explorer")
                return

            web_apps = {
                "youtube": "https://www.youtube.com", "google": "https://www.google.com",
                "gmail": "https://mail.google.com", "github": "https://github.com",
                "chat gpt": "https://chat.openai.com", "netflix": "https://www.netflix.com"
            }
            local_apps = {
                "notepad": "notepad.exe", "calculator": "calc.exe",
                "command prompt": "cmd.exe", "vs code": "code", "spotify": "spotify.exe",
                "settings": "start ms-settings:"
            }
            
            if clean_target in web_apps:
                webbrowser.open(web_apps[clean_target])
            elif clean_target in local_apps:
                os.system(f"start {local_apps[clean_target]}")
            else:
                webbrowser.open(f"https://www.{clean_target.replace(' ', '')}.com")
            return

        if intent == "SEARCH_WEB":
            query = parameters.get("query", "")
            if not query:
                query = text.lower().replace("search google for", "").replace("search the web for", "").replace("search google", "").strip()
            webbrowser.open(f"https://www.google.com/search?q={query}")
            return

        if intent == "SYSTEM_CONTROL":
            command_text = parameters.get("command", text)
            response = system_ops.execute_system_command(command_text)
            if response and response != "I couldn't understand that system command.":
                self.tts.speak(response, mode=self.mode, language="en")
            return

        if intent == "TERMINAL_COMMAND":
            raw_command = parameters.get("command", "")
            if not raw_command:
                raw_command = self.ai.translate_to_terminal(text, mode=self.mode)
                
            if not raw_command:
                self.tts.speak("I couldn't figure out the right command for that.", mode=self.mode, language=language)
                return
                
            self.tts.speak(f"The command is: {raw_command}. Do you want me to execute this?", mode=self.mode, language=language)
            while self.tts.is_busy(): time.sleep(0.1)
                
            attempts = 0
            while attempts < 3:
                auth_response = self.stt.listen(bypass_wake_word=True)
                
                if auth_response:
                    auth_lower = auth_response.lower()
                    
                    auth_words = set(re.findall(r'\b\w+\b', auth_lower))
                    positive_words = {"yes", "yeah", "yep", "yup", "execute", "proceed", "sí", "si", "oui", "ha", "haan"}
                    negative_words = {"no", "cancel", "stop", "abort", "non", "nahin"}
                    
                    if auth_words.intersection(positive_words) or "do it" in auth_lower:
                        self.tts.speak("Executing now.", mode=self.mode, language=language)
                        while self.tts.is_busy(): time.sleep(0.1)
                        from commands.system_ops import run_terminal_command
                        result = run_terminal_command(raw_command)
                        self.tts.speak(result, mode=self.mode, language="en")
                        return
                    elif auth_words.intersection(negative_words) or "don't" in auth_lower:
                        self.tts.speak("Command aborted.", mode=self.mode, language=language)
                        return
                    else:
                        self.tts.speak("I need a clear yes or no.", mode=self.mode, language=language)
                        while self.tts.is_busy(): time.sleep(0.1)
                        attempts += 1
                else:
                    attempts += 1
                    
            self.tts.speak("Authorization timed out. Aborting.", mode=self.mode, language=language)
            return

        if intent == "GET_WEATHER":
            city = parameters.get("city", "") or self.context.get_last_city()
            if city:
                self.context.update(text, intent, {"city": city})
                response = weather.get_weather(city)
                self.tts.speak(response, mode=self.mode, language="en")
            return

        if intent == "SET_REMINDER":
            dt = parameters.get("time", text)
            response = self.reminder_mgr.add_reminder(text, dt)
            self.tts.speak(response, mode=self.mode, language=language)
            return

        if intent == "MEDIA_CONTROL":
            response = media.control_media(text)
            if response: self.tts.speak(response, mode=self.mode, language="en")
            return

        if intent == "REMEMBER_FACT":
            pattern = r"^(jarvis\s+|alexa\s+)?(and\s+)?(remember that|remember|memorize this|store this fact for later|write this down)\s*"
            fact_to_save = re.sub(pattern, "", text, flags=re.IGNORECASE).strip()
            if fact_to_save:
                response = memory.save_fact(fact_to_save)
                self.tts.speak(response, mode=self.mode, language="en")
            return

        if intent == "SYSTEM_DIAGNOSTICS":
            response = system_ops.get_system_status()
            self.tts.speak(response, mode=self.mode, language="en")
            return

        if intent == "TELL_JOKE":
            response = knowledge.tell_joke()
            self.tts.speak(response, mode=self.mode, language="en")
            return

        if intent == "WIKIPEDIA":
            response = knowledge.search_wikipedia(text)
            self.tts.speak(response, mode=self.mode, language="en")
            return

        if intent == "AGENT_CODE":
            response = coder.auto_build_and_test(self.ai, text)
            self.tts.speak(response, mode=self.mode, language="en")
            return
            
        if intent == "VISION_COMMAND":
            response = vision.analyze_screen(self.ai, text)
            self.tts.speak(response, mode=self.mode, language="en")
            return

        if intent == "EDIT_CODE":
            response = coder.edit_active_window(self.ai, text)
            if response: self.tts.speak(response, mode=self.mode, language="en")
            return

        if intent == "FIX_CODE":
            response = coder.fix_active_window(self.ai, text)
            if response: self.tts.speak(response, mode=self.mode, language="en")
            return

        if intent == "USE_FACT_CHECKER":
            response = tool_runner.use_fact_checker(self.ai, text)
            if response: self.tts.speak(response, mode=self.mode, language="en")
            return
        
        if intent == "SOLVE_SCREEN_PROBLEM":
            response = coder.solve_screen_problem(self.ai, text)
            if response: self.tts.speak(response, mode=self.mode, language="en")
            return

        if intent == "PASTE_SOLUTION":
            import pyperclip
            pyperclip.copy('')
            self.tts.speak("Click your code editor now.", mode=self.mode, language="en")
            time.sleep(2)
            response = coder.solve_and_paste_at_cursor(self.ai, text)
            if response: self.tts.speak(response, mode=self.mode, language="en")
            return
        
        if intent == "WRITE_CODE":
            response = coder.write_code_to_file(self.ai, text)
            if response: self.tts.speak(response, mode=self.mode, language="en")
            return
        
        if intent == "DEBUG_CODE":
            self.tts.speak("Click your code editor now.", mode=self.mode, language="en")
            while self.tts.is_busy(): time.sleep(0.1)
            time.sleep(3) 
            response = coder.debug_active_window(self.ai, text)
            if response: self.tts.speak(response, mode=self.mode, language="en")
            return