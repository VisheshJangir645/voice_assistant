# commands/app_control.py
import subprocess
import os
from config import Config

def open_app(app_name):
    path = Config.APP_PATHS.get(app_name)
    if path:
        try:
            subprocess.Popen(path)
            return f"Opening {app_name}"
        except Exception as e:
            return f"Error opening {app_name}"
    return f"I don't know the path for {app_name}"