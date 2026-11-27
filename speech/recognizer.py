import os
import pyaudio
import wave
import numpy as np
import math
import struct
import keyboard
import time
import tkinter as tk
from faster_whisper import WhisperModel
from openwakeword.model import Model as WakeWordModel
from config import Config
from utils.logger import setup_logger

logger = setup_logger("SpeechRecognizer")

class SpeechRecognizer:
    def __init__(self):
        # 1. Setup Standard Audio Stream
        self.FORMAT = pyaudio.paInt16
        self.CHANNELS = 1
        self.RATE = 16000
        self.CHUNK = 1280  # Standard chunk size, no strict VAD requirements

        self.audio = pyaudio.PyAudio()
        self.stream = self.audio.open(format=self.FORMAT,
                                      channels=self.CHANNELS,
                                      rate=self.RATE,
                                      input=True,
                                      frames_per_buffer=self.CHUNK)
        
        # 2. Load Wake Word
        logger.info("🛡️ Loading Wake Word Engine (openWakeWord)...")
        self.wake_model = WakeWordModel(inference_framework="onnx")
        
        # 3. Load Transcriber
        logger.info("🧠 Loading Local Faster-Whisper Model...")
        self.whisper = WhisperModel("base", device="cpu", compute_type="int8")
        
        logger.info("✅ All Audio AI Models Loaded!")

    def _open_text_input_ui(self):
        """Creates a sleek, Spotlight-style centered text input box for silent commands."""
        result = [None]
        
        root = tk.Tk()
        root.title(f"{Config.ASSISTANT_NAME} - Silent Command")
        
        window_width = 600
        window_height = 60
        
        screen_width = root.winfo_screenwidth()
        screen_height = root.winfo_screenheight()
        
        # Center on screen
        center_x = int(screen_width/2 - window_width / 2)
        center_y = int(screen_height/2 - window_height / 2)
        
        root.geometry(f'{window_width}x{window_height}+{center_x}+{center_y}')
        root.configure(bg='#1e1e1e')
        root.attributes('-topmost', True)
        root.overrideredirect(True) # Sleek borderless look
        
        # Subtle glowing border frame
        frame = tk.Frame(root, bg='#00ffcc', bd=1)
        frame.pack(fill='both', expand=True)

        def on_enter(event):
            val = entry.get().strip()
            if val and val != "Type a command...":
                result[0] = val
            root.destroy()
            
        def on_escape(event):
            root.destroy()
            
        # Entry field styling
        entry = tk.Entry(frame, font=("Segoe UI", 16), bg="#1e1e1e", fg="#ffffff", insertbackground="white", relief="flat")
        entry.pack(padx=15, pady=12, fill='x', expand=True)
        entry.insert(0, "Type a command...")
        
        # Clear placeholder text when clicked
        def clear_placeholder(event):
            if entry.get() == "Type a command...":
                entry.delete(0, tk.END)
        entry.bind("<FocusIn>", clear_placeholder)
        
        root.bind('<Return>', on_enter)
        root.bind('<Escape>', on_escape)
        
        # Force the window to the absolute front
        root.lift()
        root.focus_force()
        entry.focus_set()
        
        root.mainloop()
        
        return result[0]

    def listen(self, bypass_wake_word=False):
        # --- NEW: CONTINUOUS CONVERSATION BYPASS ---
        if bypass_wake_word:
            logger.info("⏩ Bypassing wake word for continuous conversation...")
            # Flush the audio buffer so she doesn't hear her own TTS voice
            try:
                self.stream.read(self.stream.get_read_available(), exception_on_overflow=False)
            except:
                pass
            return self.record_command()
            
        logger.info("💤 Passively listening (Ctrl+Alt+Space to Speak | Ctrl+Alt+T to Type)...")
        
        while True:
            # --- HARDWARE HOTKEY TRIGGER ---
            if keyboard.is_pressed('ctrl+alt+space'):
                logger.info("⌨️ Hardware Hotkey Detected!")
                # CRITICAL: Wipe the buffer memory to stop the infinite loop bug!
                self.wake_model.reset() 
                return self.record_command()

            # --- HARDWARE HOTKEY FOR SILENT TEXT INPUT ---
            if keyboard.is_pressed('ctrl+alt+t'):
                logger.info("⌨️ Text Input Hotkey Detected! Opening command box...")
                self.wake_model.reset() 
                
                # Halt audio and open the GUI
                text_command = self._open_text_input_ui()
                time.sleep(0.5) # Anti-bounce buffer
                
                if text_command:
                    logger.info(f"Recognized Text Command: {text_command}")
                    return text_command
                else:
                    logger.info("💤 Text input canceled. Passively listening...")
                    continue

            chunk = self.stream.read(self.CHUNK, exception_on_overflow=False)
            audio_data = np.frombuffer(chunk, dtype=np.int16)
            
            prediction = self.wake_model.predict(audio_data)
            scores = list(prediction.values())[0] if prediction else 0
            
            if scores > 0.80:  # Your sweet-spot threshold
                logger.info("🔔 Wake Word Detected!")
                # CRITICAL: Wipe the buffer memory to stop the infinite loop bug!
                self.wake_model.reset() 
                return self.record_command()

    def record_command(self):
        logger.info(f"🟢 {Config.ASSISTANT_NAME} is actively listening to your command...")
        frames = []
        
        silence_frames = 0
        is_speaking = False
        
        # Listen for a maximum of 8 seconds
        max_frames = int((self.RATE / self.CHUNK) * 8)
        
        for _ in range(max_frames):
            # --- ALLOW TEXT OVERRIDE EVEN DURING ACTIVE RECORDING ---
            if keyboard.is_pressed('ctrl+alt+t'):
                logger.info("⌨️ Switching to Text Input...")
                text_command = self._open_text_input_ui()
                time.sleep(0.5) 
                if text_command:
                    logger.info(f"Recognized Text Command: {text_command}")
                    return text_command
                return None

            data = self.stream.read(self.CHUNK, exception_on_overflow=False)
            frames.append(data)
            
            # Simple Volume/Energy Calculation
            shorts = struct.unpack(f"{len(data)//2}h", data)
            rms_volume = math.sqrt(sum([x**2 for x in shorts]) / len(shorts))
            
            # 500 is a standard volume threshold. If you have a quiet mic, lower this to 300.
            if rms_volume > 500: 
                is_speaking = True
                silence_frames = 0
            elif is_speaking:
                silence_frames += 1
                
            # If you spoke, and it has been quiet for ~1.5 seconds, stop recording!
            if is_speaking and silence_frames > 18:
                break

        logger.info("Processing command locally...")
        
        # Save temp file
        temp_filename = "temp_command.wav"
        wf = wave.open(temp_filename, 'wb')
        wf.setnchannels(self.CHANNELS)
        wf.setsampwidth(self.audio.get_sample_size(self.FORMAT))
        wf.setframerate(self.RATE)
        wf.writeframes(b''.join(frames))
        wf.close()
        
        # Transcribe
        segments, _ = self.whisper.transcribe(temp_filename, beam_size=5)
        text = " ".join([segment.text for segment in segments]).strip()
        
        # Cleanup
        try:
            os.remove(temp_filename)
        except:
            pass

        if text:
            logger.info(f"Recognized Command: {text}")
            return text
        return None

    def close(self):
        """Release PyAudio stream and PortAudio resources cleanly."""
        try:
            if getattr(self, "stream", None) is not None:
                self.stream.stop_stream()
                self.stream.close()
                self.stream = None
        except Exception as e:
            logger.warning(f"Error closing audio stream: {e}")

        try:
            if getattr(self, "audio", None) is not None:
                self.audio.terminate()
                self.audio = None
        except Exception as e:
            logger.warning(f"Error terminating PyAudio: {e}")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()