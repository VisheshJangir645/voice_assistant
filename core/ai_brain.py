import os
import time
import requests
import json
from datetime import datetime
from google import genai
from google.genai import types
from config import Config
from utils.logger import setup_logger
from utils.text import strip_markdown
from core.memory import get_all_facts

logger = setup_logger("AI_Brain")


class AIBrain:
    """Dual-mode AI brain supporting Google Gemini (online) and Ollama (offline)."""

    def __init__(self):
        self.api_key = Config.GEMINI_API_KEY
        self.client = None
        self.active_model = None
        self.conversation_history = []

        # Fix SSL/Network issues for older libraries
        os.environ["GRPC_DNS_RESOLVER"] = "native"

        if self.api_key:
            try:
                http_options = types.HttpOptions(client_args={"verify": False})
                self.client = genai.Client(
                    api_key=self.api_key,
                    http_options=http_options,
                )
                self.active_model = self._find_working_model()
            except Exception as e:
                logger.error(f"Failed to initialize Online AI Client: {e}")

        # --- OFFLINE BRAIN (OLLAMA) CONFIGURATION ---
        self.offline_url = "http://localhost:11434/api/chat"
        self.offline_model = "llama3"
        logger.info(f"🔴 Offline Brain Configured (Model: {self.offline_model})")

    def _find_working_model(self):
        candidates = [
            "gemini-3-flash-preview",
            "gemini-2.5-flash",
            "gemini-2.0-flash",
            "gemini-3-pro-preview",
        ]

        logger.info("🔍 Searching for available Online AI model...")
        for model in candidates:
            try:
                self.client.models.generate_content(
                    model=model,
                    contents="Hello",
                    config=types.GenerateContentConfig(response_modalities=["TEXT"]),
                )
                logger.info(f"✅ FOUND ONLINE MODEL: {model}")
                return model
            except Exception as e:
                logger.warning(f"⚠️ Skipping {model}: {e}")
                time.sleep(1)

        logger.error("❌ CRITICAL: No online AI models are available! Check your API key or internet.")
        return None

    def _append_history(self, role, text):
        """Append a turn to short-term history without duplicating consecutive identical entries."""
        entry = f"{role}: {text}"
        if not self.conversation_history or self.conversation_history[-1] != entry:
            self.conversation_history.append(entry)
        if len(self.conversation_history) > 10:
            self.conversation_history.pop(0)

    def _generate_with_retry(self, contents, config_kwargs, max_retries=3):
        """Wrap generation with automatic retries for transient network/server errors."""
        for attempt in range(max_retries):
            try:
                return self.client.models.generate_content(
                    model=self.active_model,
                    contents=contents,
                    config=types.GenerateContentConfig(**config_kwargs),
                )
            except Exception as e:
                error_str = str(e).lower()
                transient_errors = ("503", "429", "connection", "network", "getaddrinfo", "timeout", "socket", "ssl")
                if any(err in error_str for err in transient_errors):
                    if attempt < max_retries - 1:
                        logger.warning(
                            f"⏳ AI Network/Server busy. Retrying in 2 seconds (Attempt {attempt + 2}/{max_retries})..."
                        )
                        time.sleep(2)
                        continue
                    logger.error("❌ Cloud connection failed after 3 attempts.")
                    raise ConnectionError("network_down")
                raise

    def _generate_offline(self, prompt, system_prompt=""):
        """Process text locally using Ollama."""
        logger.info("Thinking... (Local/Ollama)")

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.offline_model,
            "messages": messages,
            "stream": False,
        }

        try:
            response = requests.post(self.offline_url, json=payload, timeout=60)
            response.raise_for_status()
            return response.json().get("message", {}).get("content", "")
        except requests.exceptions.ConnectionError:
            logger.error("Ollama connection failed. Is the Ollama app running?")
            return "My offline brain is not responding. Please ensure the local Ollama engine is running."
        except Exception as e:
            logger.error(f"Offline Brain Error: {e}")
            return "I encountered a local processing error in offline mode."

    def _call_llm(self, contents, system_prompt="", mode="online", thinking="low", response_mime_type=None):
        """Unified helper to invoke either offline Ollama or online Gemini LLM."""
        if mode == "offline":
            return self._generate_offline(contents, system_prompt)

        if not self.client or not self.active_model:
            raise RuntimeError("client_unavailable")

        config_kwargs = {"system_instruction": system_prompt}
        if response_mime_type:
            config_kwargs["response_mime_type"] = response_mime_type
        else:
            config_kwargs["response_modalities"] = ["TEXT"]
            if thinking and "gemini-3" in self.active_model:
                config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level=thinking)

        response = self._generate_with_retry(contents=contents, config_kwargs=config_kwargs)
        return response.text if response and response.text else None

    def ask(self, text, mode="online"):
        self._append_history("User", text)

        memories = get_all_facts()
        memory_context = ""
        if memories:
            memory_context = "\n\nCRITICAL CONTEXT - You have these facts saved in your permanent memory:\n- "
            memory_context += "\n- ".join(memories)

        chat_context = "\nRECENT CONVERSATION HISTORY:\n" + "\n".join(self.conversation_history)
        current_time = datetime.now().strftime("%A, %B %d, %Y at %I:%M %p")

        assistant_name = getattr(Config, "ASSISTANT_NAME", "Jarvis")
        system_prompt = f"""You are a highly intelligent voice assistant named {assistant_name}.
        Current System Time: {current_time}.{memory_context}{chat_context}
        Keep your answers short (1-2 sentences) and conversational."""

        try:
            raw = self._call_llm(text, system_prompt=system_prompt, mode=mode, thinking="low")
            if raw:
                final_res = raw.replace("*", "").strip()
                self._append_history(assistant_name, final_res)
                return final_res
            return "I couldn't think of an answer offline." if mode == "offline" else "I couldn't think of an answer."
        except RuntimeError:
            return "I cannot reach my AI brain right now."
        except ConnectionError:
            return "NETWORK_DOWN_ERROR"
        except Exception as e:
            logger.error(f"AI Error: {e}")
            return "I'm having trouble connecting."

    def generate_code(self, prompt, mode="online"):
        system_prompt = """You are an expert software engineer. The user will ask you to write code.
        You must respond in exactly this format:
        FILENAME: <appropriate_filename_with_extension>
        CODE:
        <raw_code_here>

        Do not include markdown blocks (like ```python). Just the raw text."""

        try:
            raw = self._call_llm(prompt, system_prompt=system_prompt, mode=mode, thinking="high")
            if raw:
                text = raw.strip()
                if "FILENAME:" in text and "CODE:" in text:
                    parts = text.split("CODE:", 1)
                    filename = parts[0].replace("FILENAME:", "").strip()
                    code_content = strip_markdown(parts[1])
                    return filename, code_content, "Success"
                return "generated_script.txt", strip_markdown(text), "Success"
            return None, None, "I couldn't generate the code offline." if mode == "offline" else "I couldn't generate the code."
        except RuntimeError:
            return None, None, "My AI brain is offline."
        except Exception as e:
            logger.error(f"Coding Error: {e}")
            return None, None, "I encountered an error while coding."

    def fix_code(self, broken_code, error_message, mode="online"):
        system_prompt = """You are an expert Python engineer. The execution of your previous script failed.
        You will receive the broken code and the exact stderr terminal output.
        Find the bug, fix it, and return ONLY the raw, corrected Python code.
        CRITICAL: Do not include markdown formatting, backticks, or explanations. Only output code."""

        full_prompt = f"TERMINAL ERROR:\n{error_message}\n\nBROKEN CODE:\n{broken_code}"

        try:
            if mode == "online":
                logger.info("🧠 Analyzing terminal error and rewriting code...")
            raw = self._call_llm(full_prompt, system_prompt=system_prompt, mode=mode, thinking="high")
            return strip_markdown(raw) if raw else broken_code
        except Exception as e:
            logger.error(f"Auto-Fix Error: {e}")
            return broken_code

    def debug_code(self, code_content, user_prompt, mode="online"):
        system_prompt = """You are a senior software engineer mentoring a junior.
        The user will give you their code and a question/problem.
        Identify the bug or answer the question.
        CRITICAL: Your response will be spoken out loud by a voice synthesizer.
        - Explain the issue in exactly 1 or 2 conversational sentences.
        - DO NOT output any raw code, markdown, brackets, or symbols.
        - Keep it simple and human-sounding."""

        full_prompt = f"USER QUESTION: {user_prompt}\n\nCODE CONTENT:\n{code_content}"

        try:
            raw = self._call_llm(full_prompt, system_prompt=system_prompt, mode=mode, thinking="high")
            if raw:
                return raw.replace("*", "").strip()
            return (
                "I couldn't figure out what was wrong with the code offline."
                if mode == "offline"
                else "I couldn't figure out what was wrong with the code."
            )
        except RuntimeError:
            return "My AI brain is offline."
        except Exception as e:
            logger.error(f"Debug Error: {e}")
            return "I encountered an error while trying to read the code."

    def vision_query(self, image_object, user_prompt, mode="online"):
        if mode == "offline":
            return "My offline brain does not have vision capabilities yet. Please switch to online mode to analyze your screen."

        system_prompt = """You are a helpful AI assistant with computer vision.
        The user has provided a screenshot of their current computer screen.
        Answer their question about the screen concisely in 1 to 2 conversational sentences.
        Do not use markdown formatting. Keep it natural and easy to speak out loud."""

        try:
            raw = self._call_llm([user_prompt, image_object], system_prompt=system_prompt, mode=mode, thinking="low")
            return raw.replace("*", "").strip() if raw else "I couldn't analyze the image."
        except RuntimeError:
            return "My AI brain is offline."
        except Exception as e:
            logger.error(f"Vision Error: {e}")
            return "I encountered an error while trying to look at your screen."

    def edit_code(self, code_content, instructions, mode="online"):
        system_prompt = """You are an expert AI pair programmer.
        The user will provide their existing script and an instruction on what to change, add, or fix.
        You must return the ENTIRE script with the requested modifications applied.
        CRITICAL: Do not include markdown blocks (like ```python), backticks, or any conversational text.
        Output ONLY the raw, functional code, because your exact output will be pasted directly into the user's IDE."""

        full_prompt = f"INSTRUCTIONS: {instructions}\n\nEXISTING CODE:\n{code_content}"

        try:
            if mode == "online":
                logger.info("🧠 Rewriting code based on user instructions...")
            raw = self._call_llm(full_prompt, system_prompt=system_prompt, mode=mode, thinking="high")
            return strip_markdown(raw) if raw else None
        except Exception as e:
            logger.error(f"Edit Code Error: {e}")
            return None

    def resolve_and_explain(self, code_content, user_prompt, mode="online"):
        system_prompt = """You are an expert AI debugger.
        The user has an error in their code. Find the bug and fix it.
        You must respond in EXACTLY this format:
        EXPLANATION: <A strict 1-sentence explanation of what was wrong>
        CODE:
        <the completely fixed raw code here>

        Do not include markdown blocks like ```python. Just the raw text."""

        full_prompt = f"USER ISSUE: {user_prompt}\n\nBROKEN CODE:\n{code_content}"

        try:
            if mode == "online":
                logger.info("🧠 Analyzing code for errors to auto-resolve...")
            raw = self._call_llm(full_prompt, system_prompt=system_prompt, mode=mode, thinking="high")
            if raw:
                text = raw.strip()
                if "EXPLANATION:" in text and "CODE:" in text:
                    parts = text.split("CODE:", 1)
                    explanation = parts[0].replace("EXPLANATION:", "").strip()
                    fixed_code = strip_markdown(parts[1])
                    return explanation, fixed_code
                return (
                    "I couldn't format the fixed code correctly offline."
                    if mode == "offline"
                    else "I couldn't format the fixed code correctly.",
                    None,
                )
            return (
                "I couldn't find a solution offline." if mode == "offline" else "I couldn't find a solution.",
                None,
            )
        except RuntimeError:
            return "My AI brain is offline.", None
        except Exception as e:
            logger.error(f"Auto-Resolve Error: {e}")
            return "I encountered an error while debugging.", None

    def translate_to_terminal(self, user_request, mode="online"):
        """Translate natural language into a strict Windows command line string."""
        system_prompt = """You are a Windows Terminal translation engine.
        The user is on a WINDOWS machine.
        Translate their request into a SINGLE, valid Windows CMD or PowerShell command.
        CRITICAL: Output ONLY the raw command. Do not explain it. Do not use markdown.
        CRITICAL: NEVER use Linux commands. Use 'ipconfig' instead of 'ifconfig', 'dir' instead of 'ls', etc."""

        full_prompt = f"USER REQUEST: {user_request}"

        try:
            raw = self._call_llm(full_prompt, system_prompt=system_prompt, mode=mode, thinking="low")
            if not raw:
                return None
            if mode == "offline":
                for line in raw.split("\n"):
                    lower_line = line.lower()
                    if line.strip() and "here is" not in lower_line and "sure" not in lower_line and "`" not in line:
                        return line.strip()
            return strip_markdown(raw)
        except Exception as e:
            logger.error(f"Translation Error: {e}")
            return None

    def analyze_intent_dynamically(self, user_text, mode="online"):
        """Semantic router that deduces user intent, parameters, and language."""
        self._append_history("User", user_text)

        assistant_name = getattr(Config, "ASSISTANT_NAME", "Jarvis")
        chat_context = "\nRECENT CONVERSATION HISTORY:\n" + "\n".join(self.conversation_history)
        current_time = datetime.now().strftime("%A, %B %d, %Y at %I:%M %p")

        system_prompt = f"""You are the master routing brain for {assistant_name} on a WINDOWS operating system.
        Current System Time: {current_time}.{chat_context}
        Analyze the user's input. Determine their true intent, even if they phrase it weirdly or use another language.

        You MUST respond in STRICT JSON format matching this structure:
        {{
            "intent": "CHAT" | "OPEN_APP" | "SYSTEM_CONTROL" | "SEARCH_WEB" | "TERMINAL_COMMAND" | "TYPE_TEXT" | "GET_WEATHER" | "SET_REMINDER" | "MEDIA_CONTROL" | "REMEMBER_FACT" | "SYSTEM_DIAGNOSTICS" | "TELL_JOKE" | "WIKIPEDIA" | "WRITE_CODE" | "DEBUG_CODE" | "EDIT_CODE" | "FIX_CODE" | "AGENT_CODE" | "VISION_COMMAND" | "SOLVE_SCREEN_PROBLEM" | "PASTE_SOLUTION" | "USE_FACT_CHECKER" | "EXIT",
            "parameters": {{"app_name": "...", "command": "...", "query": "...", "city": "...", "time": "...", "text_to_type": "..."}},
            "language": "en" | "es" | "hi" | "fr",
            "ai_response": "What you would say back to the user in their detected language."
        }}

        CRITICAL OS RULE:
        If intent is TERMINAL_COMMAND, you MUST use Windows CMD/PowerShell commands. NEVER use Linux commands. Use 'ipconfig' instead of 'ifconfig'.

        CRITICAL EXAMPLES:
        User: "Type for me, I am testing the system."
        JSON: {{"intent": "TYPE_TEXT", "parameters": {{"text_to_type": "I am testing the system."}}, "language": "en", "ai_response": "Typing that out for you now."}}

        User: "Show me my IP address in the terminal."
        JSON: {{"intent": "TERMINAL_COMMAND", "parameters": {{"command": "ipconfig"}}, "language": "en", "ai_response": "Preparing to execute ipconfig."}}

        User: "It's way too loud in here!"
        JSON: {{"intent": "SYSTEM_CONTROL", "parameters": {{"command": "volume down"}}, "language": "en", "ai_response": "Lowering the volume for you."}}

        User: "What is my CPU usage right now?"
        JSON: {{"intent": "SYSTEM_DIAGNOSTICS", "parameters": {{}}, "language": "en", "ai_response": "Checking system diagnostics."}}

        User: "Who is Albert Einstein on Wikipedia?"
        JSON: {{"intent": "WIKIPEDIA", "parameters": {{"query": "Albert Einstein"}}, "language": "en", "ai_response": ""}}

        User: "Write a python script to sort a list"
        JSON: {{"intent": "WRITE_CODE", "parameters": {{}}, "language": "en", "ai_response": "Writing that code for you."}}

        User: "Fix the errors in my code"
        JSON: {{"intent": "FIX_CODE", "parameters": {{}}, "language": "en", "ai_response": "Fixing your active code."}}

        User: "Look at my screen and tell me what this is"
        JSON: {{"intent": "VISION_COMMAND", "parameters": {{}}, "language": "en", "ai_response": ""}}

        User: "Goodbye, shut down"
        JSON: {{"intent": "EXIT", "parameters": {{}}, "language": "en", "ai_response": "Goodbye!"}}

        User: "Yeah. Pull it out." or "Hello there!" (or ANY unrecognized/casual phrase)
        JSON: {{"intent": "CHAT", "parameters": {{}}, "language": "en", "ai_response": "I'm not quite sure what you mean. Could you clarify?"}}
        """

        if mode == "offline":
            system_prompt += "\n\nCRITICAL: You are an API. Return ONLY valid JSON. No markdown, no introductions, no explanations."
            response_text = self._generate_offline(user_text, system_prompt)
            if not response_text:
                return None
            try:
                start_idx = response_text.find("{")
                end_idx = response_text.rfind("}")
                if start_idx == -1 or end_idx == -1:
                    raise ValueError("No JSON brackets found in output.")
                data = json.loads(response_text[start_idx : end_idx + 1])
                self._append_history(assistant_name, data.get("ai_response", ""))
                return data
            except Exception as e:
                logger.error(f"Offline JSON Parse Error: {e}")
                return self._offline_heuristic_fallback(user_text, response_text)

        try:
            raw = self._call_llm(
                user_text,
                system_prompt=system_prompt,
                mode="online",
                response_mime_type="application/json",
            )
            if raw:
                data = json.loads(raw)
                self._append_history(assistant_name, data.get("ai_response", ""))
                return data
            return None
        except RuntimeError:
            return None
        except ConnectionError:
            return {"error": "network_down"}
        except Exception as e:
            logger.error(f"Dynamic Routing Error: {e}")
            return None

    def _offline_heuristic_fallback(self, user_text, response_text):
        """Emergency heuristic intent fallback when offline JSON parsing fails."""
        import re

        logger.warning("Triggering Emergency Heuristic Fallback for Offline Mode.")
        text_lower = user_text.lower().strip()

        if text_lower in {"exit", "quit", "bye", "goodbye", "shut down"}:
            return {"intent": "EXIT", "parameters": {}, "language": "en", "ai_response": "Goodbye."}
        if any(k in text_lower for k in ("terminal", "cmd", "command prompt")):
            return {"intent": "TERMINAL_COMMAND", "parameters": {"command": ""}, "language": "en", "ai_response": "Preparing the terminal."}
        if "type for me" in text_lower:
            return {"intent": "TYPE_TEXT", "parameters": {"text_to_type": user_text.replace("type for me", "", 1).strip()}, "language": "en", "ai_response": "Typing that now."}
        if re.search(r"\bopen\b", text_lower):
            return {"intent": "OPEN_APP", "parameters": {"app_name": re.sub(r"\bopen\b", "", text_lower, count=1).strip()}, "language": "en", "ai_response": "Opening application."}
        if any(k in text_lower for k in ("close window", "switch window", "copy", "paste", "enter")):
            return {"intent": "SYSTEM_CONTROL", "parameters": {"command": text_lower}, "language": "en", "ai_response": "Executing system command."}

        return {"intent": "CHAT", "parameters": {}, "language": "en", "ai_response": response_text.replace("*", "").strip()}
