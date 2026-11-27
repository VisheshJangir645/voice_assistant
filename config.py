import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    CITY_DEFAULT = os.getenv("CITY_DEFAULT", "London")
    SPEECH_RATE = int(os.getenv("SPEECH_RATE", 150))
    SPEECH_VOLUME = float(os.getenv("SPEECH_VOLUME", 1.0))
    VOICE_ID = int(os.getenv("VOICE_ID", 1))
    
    # Model Paths
    MODEL_PATH = "assistant_model.pkl"
    REMINDERS_PATH = "reminders.json"
    
    # App Paths (Customize as needed)
    APP_PATHS = {
        "chrome": "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "vscode": "code",
        "spotify": "spotify.exe"
    }