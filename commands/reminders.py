import json
import time
import threading
from datetime import datetime
from config import Config
from utils.logger import setup_logger

logger = setup_logger("Reminders")

class ReminderManager:
    def __init__(self, tts_engine):
        self.file_path = Config.REMINDERS_PATH
        self.tts = tts_engine
        self.reminders = self._load_reminders()
        self.running = True
        
        # Start checking thread
        self.thread = threading.Thread(target=self._check_reminders, daemon=True)
        self.thread.start()

    def _load_reminders(self):
        try:
            with open(self.file_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            return []

    def _save_reminders(self):
        with open(self.file_path, 'w') as f:
            json.dump(self.reminders, f)

    def add_reminder(self, task, trigger_time):
        self.reminders.append({
            "task": task,
            "time": trigger_time.isoformat()
        })
        self._save_reminders()
        return f"Reminder set for {trigger_time.strftime('%H:%M')}."

    def _check_reminders(self):
        while self.running:
            now = datetime.now()
            active_reminders = []
            
            for rem in self.reminders:
                rem_time = datetime.fromisoformat(rem["time"])
                if now >= rem_time:
                    self.tts.speak(f"Reminder: {rem.get('task', 'You have a notification')}")
                else:
                    active_reminders.append(rem)
            
            if len(active_reminders) != len(self.reminders):
                self.reminders = active_reminders
                self._save_reminders()
            
            time.sleep(10) # Check every 10 seconds