import os
import time
import requests
import json
import re
from datetime import datetime
from google import genai
from google.genai import types
from config import Config
from utils.logger import setup_logger
from core.memory import get_all_facts

logger = setup_logger("AI_Brain")

class AIBrain:
    def __init__(self):
        # --- ONLINE BRAIN (GEMINI) CONFIGURATION ---
        self.api_key = Config.GEMINI_API_KEY
        self.client = None
        self.active_model = None
        
        # --- SHORT TERM MEMORY BUFFER ---
        self.conversation_history = [] 
        
        # Fix SSL/Network issues for older libraries
        os.environ['GRPC_DNS_RESOLVER'] = 'native'
        
        if self.api_key:
            try:
                # EXPLICITLY DISABLE HTTPX SSL VERIFICATION
                http_options = types.HttpOptions(
                    client_args={"verify": False} 
                )
                
                self.client = genai.Client(
                    api_key=self.api_key,
                    http_options=http_options
                )
                self.active_model = self._find_working_model()
            except Exception as e:
                logger.error(f"Failed to initialize Online AI Client: {e}")

        # --- OFFLINE BRAIN (OLLAMA) CONFIGURATION ---
        self.offline_url = "http://localhost:11434/api/chat"
        self.offline_model = "llama3" # Recommended for fast offline processing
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
                    config=types.GenerateContentConfig(
                        response_modalities=["TEXT"]
                    )
                )
                logger.info(f"✅ FOUND ONLINE MODEL: {model}")
                return model
            except Exception as e:
                logger.warning(f"⚠️ Skipping {model}: {e}")
                time.sleep(1) 
                continue
        
        logger.error("❌ CRITICAL: No online AI models are available! Check your API key or internet.")
        return None

    def _generate_with_retry(self, contents, config_kwargs, max_retries=3):
        """Wraps the generation call with an automatic retry for traffic spikes and network drops."""
        for attempt in range(max_retries):
            try:
                return self.client.models.generate_content(
                    model=self.active_model, 
                    contents=contents,
                    config=types.GenerateContentConfig(**config_kwargs)
                )
            except Exception as e:
                error_str = str(e).lower()
                # Catch network failures, rate limits, timeouts, or server crashes
                if any(err in error_str for err in ["503", "429", "connection", "network", "getaddrinfo", "timeout", "socket", "ssl"]):
                    if attempt < max_retries - 1:
                        logger.warning(f"⏳ AI Network/Server busy. Retrying in 2 seconds (Attempt {attempt + 2}/{max_retries})...")
                        time.sleep(2)
                        continue
                    else:
                        logger.error("❌ Cloud connection failed after 3 attempts.")
                        raise ConnectionError("network_down")
                # If it's a different error (like a bad API key), crash immediately
                raise e 

    def _generate_offline(self, prompt, system_prompt=""):
        """A universal helper to process text entirely locally using your PC's hardware via Ollama."""
        logger.info("Thinking... (Local/Ollama)")
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.offline_model,
            "messages": messages,
            "stream": False
        }
        
        try:
            response = requests.post(self.offline_url, json=payload, timeout=60)
            response.raise_for_status()
            data = response.json()
            return data.get("message", {}).get("content", "")
            
        except requests.exceptions.ConnectionError:
            logger.error("Ollama connection failed. Is the Ollama app running?")
            return "My offline brain is not responding. Please ensure the local Ollama engine is running."
        except Exception as e:
            logger.error(f"Offline Brain Error: {e}")
            return "I encountered a local processing error in offline mode."

    def ask(self, text, mode="online"):
        # Add User Text to Memory
        self.conversation_history.append(f"User: {text}")
        if len(self.conversation_history) > 10: self.conversation_history.pop(0)

        # 1. Retrieve all stored memories
        memories = get_all_facts()
        memory_context = ""
        if memories:
            memory_context = "\n\nCRITICAL CONTEXT - You have these facts saved in your permanent memory:\n- "
            memory_context += "\n- ".join(memories)

        # Inject Recent Chat History
        chat_context = "\nRECENT CONVERSATION HISTORY:\n" + "\n".join(self.conversation_history)

        # 2. Inject real-time clock awareness
        current_time = datetime.now().strftime("%A, %B %d, %Y at %I:%M %p")

        system_prompt = f"""You are a highly intelligent voice assistant named Alexa. 
        Current System Time: {current_time}.{memory_context}{chat_context}
        Keep your answers short (1-2 sentences) and conversational."""

        # --- OFFLINE ROUTING ---
        if mode == "offline":
            response_text = self._generate_offline(text, system_prompt)
            final_res = response_text.replace("*", "").strip() if response_text else "I couldn't think of an answer offline."
            self.conversation_history.append(f"Alexa: {final_res}")
            return final_res

        # --- ONLINE ROUTING ---
        if not self.client or not self.active_model:
            return "I cannot reach my AI brain right now."

        try:
            config_kwargs = {
                "response_modalities": ["TEXT"], 
                "system_instruction": system_prompt
            }
            
            if "gemini-3" in self.active_model:
                config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="low")

            response = self._generate_with_retry(
                contents=text, 
                config_kwargs=config_kwargs
            )
            
            if response.text:
                final_res = response.text.replace("*", "").strip()
                self.conversation_history.append(f"Alexa: {final_res}")
                return final_res
            return "I couldn't think of an answer."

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

        if mode == "offline":
            response_text = self._generate_offline(prompt, system_prompt)
            if response_text:
                text = response_text.strip()
                if "FILENAME:" in text and "CODE:" in text:
                    parts = text.split("CODE:")
                    filename = parts[0].replace("FILENAME:", "").strip()
                    code_content = parts[1].strip()
                    return filename, code_content, "Success"
                else:
                    return "generated_script.txt", text, "Success"
            return None, None, "I couldn't generate the code offline."

        if not self.client or not self.active_model:
            return None, None, "My AI brain is offline."

        try:
            config_kwargs = {
                "response_modalities": ["TEXT"], 
                "system_instruction": system_prompt
            }
            if "gemini-3" in self.active_model:
                config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="high")

            response = self._generate_with_retry(
                contents=prompt, 
                config_kwargs=config_kwargs
            )
            
            if response.text:
                text = response.text.strip()
                if "FILENAME:" in text and "CODE:" in text:
                    parts = text.split("CODE:")
                    filename = parts[0].replace("FILENAME:", "").strip()
                    code_content = parts[1].strip()
                    return filename, code_content, "Success"
                else:
                    return "generated_script.txt", text, "Success"
            return None, None, "I couldn't generate the code."
        except Exception as e:
            logger.error(f"Coding Error: {e}")
            return None, None, "I encountered an error while coding."

    def fix_code(self, broken_code, error_message, mode="online"):
        system_prompt = """You are an expert Python engineer. The execution of your previous script failed.
        You will receive the broken code and the exact stderr terminal output.
        Find the bug, fix it, and return ONLY the raw, corrected Python code.
        CRITICAL: Do not include markdown formatting, backticks, or explanations. Only output code."""

        full_prompt = f"TERMINAL ERROR:\n{error_message}\n\nBROKEN CODE:\n{broken_code}"

        if mode == "offline":
            response_text = self._generate_offline(full_prompt, system_prompt)
            if response_text:
                return response_text.replace("```python", "").replace("```", "").strip()
            return broken_code

        if not self.client or not self.active_model:
            return broken_code

        try:
            logger.info("🧠 Analyzing terminal error and rewriting code...")
            config_kwargs = {
                "response_modalities": ["TEXT"], 
                "system_instruction": system_prompt
            }
            if "gemini-3" in self.active_model:
                config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="high")

            response = self._generate_with_retry(
                contents=full_prompt, 
                config_kwargs=config_kwargs
            )
            if response.text:
                clean_code = response.text.replace("```python", "").replace("```", "").strip()
                return clean_code
            return broken_code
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

        if mode == "offline":
            response_text = self._generate_offline(full_prompt, system_prompt)
            if response_text:
                return response_text.replace("*", "").strip()
            return "I couldn't figure out what was wrong with the code offline."

        if not self.client or not self.active_model:
            return "My AI brain is offline."

        try:
            config_kwargs = {
                "response_modalities": ["TEXT"], 
                "system_instruction": system_prompt
            }
            if "gemini-3" in self.active_model:
                config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="high")

            response = self._generate_with_retry(
                contents=full_prompt, 
                config_kwargs=config_kwargs
            )
            if response.text:
                return response.text.replace("*", "").strip()
            return "I couldn't figure out what was wrong with the code."
        except Exception as e:
            logger.error(f"Debug Error: {e}")
            return "I encountered an error while trying to read the code."
        
    def vision_query(self, image_object, user_prompt, mode="online"):
        if mode == "offline":
            return "My offline brain does not have vision capabilities yet. Please switch to online mode to analyze your screen."

        if not self.client or not self.active_model:
            return "My AI brain is offline."

        try:
            system_prompt = """You are a helpful AI assistant with computer vision.
            The user has provided a screenshot of their current computer screen.
            Answer their question about the screen concisely in 1 to 2 conversational sentences.
            Do not use markdown formatting. Keep it natural and easy to speak out loud."""

            config_kwargs = {
                "system_instruction": system_prompt,
                "response_modalities": ["TEXT"]
            }
            if "gemini-3" in self.active_model:
                config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="low")

            response = self._generate_with_retry(
                contents=[user_prompt, image_object], 
                config_kwargs=config_kwargs
            )
            if response.text:
                return response.text.replace("*", "").strip()
            return "I couldn't analyze the image."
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

        if mode == "offline":
            response_text = self._generate_offline(full_prompt, system_prompt)
            if response_text:
                return response_text.replace("```python", "").replace("```html", "").replace("```", "").strip()
            return None

        if not self.client or not self.active_model:
            return None

        try:
            logger.info("🧠 Rewriting code based on user instructions...")
            config_kwargs = {
                "response_modalities": ["TEXT"], 
                "system_instruction": system_prompt
            }
            if "gemini-3" in self.active_model:
                config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="high")

            response = self._generate_with_retry(
                contents=full_prompt, 
                config_kwargs=config_kwargs
            )
            if response.text:
                clean_code = response.text.replace("```python", "").replace("```html", "").replace("```", "").strip()
                return clean_code
            return None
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

        if mode == "offline":
            response_text = self._generate_offline(full_prompt, system_prompt)
            if response_text:
                text = response_text.strip()
                if "EXPLANATION:" in text and "CODE:" in text:
                    parts = text.split("CODE:")
                    explanation = parts[0].replace("EXPLANATION:", "").strip()
                    fixed_code = parts[1].strip()
                    return explanation, fixed_code
                return "I couldn't format the fixed code correctly offline.", None
            return "I couldn't find a solution offline.", None

        if not self.client or not self.active_model:
            return "My AI brain is offline.", None

        try:
            logger.info("🧠 Analyzing code for errors to auto-resolve...")
            config_kwargs = {
                "response_modalities": ["TEXT"], 
                "system_instruction": system_prompt
            }
            if "gemini-3" in self.active_model:
                config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="high")

            response = self._generate_with_retry(
                contents=full_prompt, 
                config_kwargs=config_kwargs
            )
            if response.text:
                text = response.text.strip()
                if "EXPLANATION:" in text and "CODE:" in text:
                    parts = text.split("CODE:")
                    explanation = parts[0].replace("EXPLANATION:", "").strip()
                    fixed_code = parts[1].strip()
                    return explanation, fixed_code
                return "I couldn't format the fixed code correctly.", None
            return "I couldn't find a solution.", None
        except Exception as e:
            logger.error(f"Auto-Resolve Error: {e}")
            return "I encountered an error while debugging.", None
        
    def translate_to_terminal(self, user_request, mode="online"):
        """Translates natural language into a strict Windows command line string."""
        system_prompt = """You are a Windows Terminal translation engine.
        The user is on a WINDOWS machine.
        Translate their request into a SINGLE, valid Windows CMD or PowerShell command.
        CRITICAL: Output ONLY the raw command. Do not explain it. Do not use markdown.
        CRITICAL: NEVER use Linux commands. Use 'ipconfig' instead of 'ifconfig', 'dir' instead of 'ls', etc."""

        full_prompt = f"USER REQUEST: {user_request}"

        if mode == "offline":
            response_text = self._generate_offline(full_prompt, system_prompt)
            if response_text:
                lines = response_text.split('\n')
                for line in lines:
                    if line.strip() and not "here is" in line.lower() and not "sure" in line.lower() and not "`" in line:
                        return line.strip()
                return response_text.replace("```powershell", "").replace("```cmd", "").replace("```", "").strip()
            return None

        if not self.client or not self.active_model:
            return None

        try:
            config_kwargs = {
                "response_modalities": ["TEXT"], 
                "system_instruction": system_prompt
            }
            if "gemini-3" in self.active_model:
                config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="low")

            response = self._generate_with_retry(
                contents=full_prompt, 
                config_kwargs=config_kwargs
            )
            if response.text:
                return response.text.replace("```powershell", "").replace("```cmd", "").replace("```", "").strip()
            return None
        except Exception as e:
            logger.error(f"Translation Error: {e}")
            return None
        
    def analyze_intent_dynamically(self, user_text, mode="online"):
        """
        Acts as a Semantic Router. Reads the user's text and deduces exactly what they want to do.
        Returns a JSON object with the intent, parameters, and detected language.
        """
        # Append User Text to Memory
        self.conversation_history.append(f"User: {user_text}")
        if len(self.conversation_history) > 10: self.conversation_history.pop(0)

        chat_context = "\nRECENT CONVERSATION HISTORY:\n" + "\n".join(self.conversation_history)
        current_time = datetime.now().strftime("%A, %B %d, %Y at %I:%M %p")
        
        system_prompt = f"""You are the master routing brain for a WINDOWS operating system.
        Current System Time: {current_time}.{chat_context}
        Analyze the user's input. Determine their true intent, even if they phrase it weirdly or use another language.
        
        You MUST respond in STRICT JSON format matching this structure:
        {{
            "intent": "CHAT" | "OPEN_APP" | "SYSTEM_CONTROL" | "SEARCH_WEB" | "TERMINAL_COMMAND" | "TYPE_TEXT" | "GET_WEATHER" | "SET_REMINDER" | "MEDIA_CONTROL" | "REMEMBER_FACT",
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

        User: "Yeah. Pull it out." or "Hello there!" (or ANY unrecognized/casual phrase)
        JSON: {{"intent": "CHAT", "parameters": {{}}, "language": "en", "ai_response": "I'm not quite sure what you mean. Could you clarify?"}}
        """

        # --- BULLETPROOF OFFLINE ROUTING WITH EMERGENCY HEURISTIC FALLBACK ---
        if mode == "offline":
            system_prompt += "\n\nCRITICAL: You are an API. Return ONLY valid JSON. No markdown, no introductions, no explanations."
            response_text = self._generate_offline(user_text, system_prompt)
            if response_text:
                try:
                    # 1. Strict Bracket Extraction (ignores chatty text outside the JSON)
                    start_idx = response_text.find('{')
                    end_idx = response_text.rfind('}')
                    
                    if start_idx != -1 and end_idx != -1:
                        clean_json = response_text[start_idx:end_idx+1]
                        data = json.loads(clean_json)
                        self.conversation_history.append(f"Alexa: {data.get('ai_response', '')}")
                        return data
                    else:
                        raise ValueError("No JSON brackets found in output.")
                except Exception as e:
                    logger.error(f"Offline JSON Parse Error: {e}")
                    
                    # 2. EMERGENCY HEURISTIC FALLBACK (Never crash, guess the intent)
                    logger.warning("Triggering Emergency Heuristic Fallback for Offline Mode.")
                    text_lower = user_text.lower()
                    
                    if "terminal" in text_lower or "cmd" in text_lower or "command prompt" in text_lower:
                        return {"intent": "TERMINAL_COMMAND", "parameters": {"command": ""}, "language": "en", "ai_response": "Preparing the terminal."}
                    elif "type for me" in text_lower:
                        return {"intent": "TYPE_TEXT", "parameters": {"text_to_type": user_text.replace("type for me", "", 1).strip()}, "language": "en", "ai_response": "Typing that now."}
                    elif "open" in text_lower:
                        return {"intent": "OPEN_APP", "parameters": {"app_name": user_text.replace("open", "", 1).strip()}, "language": "en", "ai_response": "Opening application."}
                    elif "close window" in text_lower or "switch window" in text_lower or "copy" in text_lower or "paste" in text_lower or "enter" in text_lower:
                        return {"intent": "SYSTEM_CONTROL", "parameters": {"command": text_lower}, "language": "en", "ai_response": "Executing system command."}
                        
                    return {"intent": "CHAT", "parameters": {}, "language": "en", "ai_response": response_text.replace("*", "").strip()}
            return None

        # --- ONLINE ROUTING ---
        if not self.client or not self.active_model:
            return None

        try:
            # We force Gemini to output JSON
            config_kwargs = {
                "response_mime_type": "application/json",
                "system_instruction": system_prompt
            }
            
            response = self._generate_with_retry(
                contents=user_text, 
                config_kwargs=config_kwargs
            )
            
            if response.text:
                data = json.loads(response.text)
                self.conversation_history.append(f"Alexa: {data.get('ai_response', '')}")
                return data
                
            return None
        except ConnectionError:
            return {"error": "network_down"}
        except Exception as e:
            logger.error(f"Dynamic Routing Error: {e}")
            return None