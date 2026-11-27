import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    ASSISTANT_NAME = os.getenv("ASSISTANT_NAME", "Jarvis")
    OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    CITY_DEFAULT = os.getenv("CITY_DEFAULT", "London")
    SPEECH_RATE = int(os.getenv("SPEECH_RATE", 150))
    SPEECH_VOLUME = float(os.getenv("SPEECH_VOLUME", 1.0))
    VOICE_ID = int(os.getenv("VOICE_ID", 1))

    # Model & Storage Paths
    MODEL_PATH = "assistant_model.pkl"
    REMINDERS_PATH = "reminders.json"
    MEMORY_PATH = os.getenv("MEMORY_PATH", "jarvis_memory.json")
    WORKSPACE_DIR = os.getenv(
        "WORKSPACE_DIR",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "AI_Workspace"),
    )