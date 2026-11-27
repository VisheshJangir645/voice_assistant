import os
import time
import threading
import queue
import asyncio
import edge_tts
import pyttsx3
import pygame
from utils.logger import setup_logger

logger = setup_logger("TTS")

class TextToSpeech:
    def __init__(self):
        # 1. Create a Thread-Safe Queue to hold sentences
        self.speech_queue = queue.Queue()
        self._is_speaking = False
        
        # 2. Initialize pygame mixer for playing the neural Edge-TTS audio
        pygame.mixer.init()
        
        # 3. Boot the persistent background worker immediately
        self.worker_thread = threading.Thread(target=self._speech_worker, daemon=True)
        self.worker_thread.start()

    def _play_edge_tts(self, text, voice="en-US-AriaNeural"):
        """Generates and plays ultra-realistic neural speech."""
        audio_file = "temp_speech.mp3"
        
        # Asynchronously fetch the audio from Microsoft's Edge servers
        async def _generate():
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(audio_file)
            
        asyncio.run(_generate())
        
        # Play the generated mp3 file
        pygame.mixer.music.load(audio_file)
        pygame.mixer.music.play()
        
        # Wait for the audio to finish playing
        while pygame.mixer.music.get_busy():
            time.sleep(0.1)
            
        # Clean up the temporary file so it doesn't clutter your drive
        pygame.mixer.music.unload()
        if os.path.exists(audio_file):
            try:
                os.remove(audio_file)
            except Exception as e:
                logger.warning(f"Could not delete temp audio file: {e}")

    def _play_offline_tts(self, text):
        """
        Forces a fresh pyttsx3 initialization for every sentence. 
        This prevents Windows COM objects and audio drivers from locking up in the background thread.
        """
        try:
            engine = pyttsx3.init()
            engine.setProperty('rate', 170)
            engine.setProperty('volume', 1.0)
            voices = engine.getProperty('voices')
            
            # Find a female voice if available, otherwise use default
            for voice in voices:
                if "Zira" in voice.name or "female" in voice.name.lower():
                    engine.setProperty('voice', voice.id)
                    break
                    
            engine.say(text)
            engine.runAndWait()
        except Exception as e:
            logger.error(f"Failed to play offline TTS: {e}")

    def _speech_worker(self):
        """This function lives forever in the background, processing the queue."""
        while True:
            item = self.speech_queue.get()
            if item is None:
                break # Poison pill to shut down the thread
                
            text, mode, language = item
            self._is_speaking = True
            print(f"🗣️ [Saying]: {text}")
            
            try:
                if mode == "online":
                    # Automatically switch voice based on language tag!
                    voice_map = {
                        "es": "es-ES-ElviraNeural", # Spanish
                        "hi": "hi-IN-SwaraNeural",  # Hindi
                        "fr": "fr-FR-DeniseNeural", # French
                        "en": "en-US-AriaNeural"    # English
                    }
                    # Default to English if the language isn't recognized
                    voice = voice_map.get(language, "en-US-AriaNeural")
                    
                    try:
                        # Attempt to use the high-quality cloud voice
                        self._play_edge_tts(text, voice)
                    except Exception as e:
                        # --- TTS AUTO-FALLBACK TRIGGER ---
                        logger.warning(f"🌐 Cloud TTS Error. Auto-falling back to local offline voice. Error: {e}")
                        self._play_offline_tts(text)
                else:
                    # Fallback to the offline robotic voice if network is severed
                    self._play_offline_tts(text)
                        
            except Exception as e:
                logger.error(f"TTS Engine Error: {e}")
            finally:
                # Small buffer to let the audio echo die down before the mic opens again
                time.sleep(0.3)
                self._is_speaking = False
                self.speech_queue.task_done()

    def speak(self, text, mode="online", language="en"):
        """Instantly adds text, mode, and language to the queue without blocking the AI brain."""
        if not text:
            return
            
        # Drop the payload into the queue. The background worker will pick it up instantly.
        self.speech_queue.put((text, mode, language))

    def is_busy(self):
        """Checks if currently speaking OR if there is a backlog in the queue."""
        return self._is_speaking or not self.speech_queue.empty()