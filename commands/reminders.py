import json
import time
import threading
from datetime import datetime
import dateparser
from config import Config
from utils.logger import setup_logger

logger = setup_logger("Reminders")


class ReminderManager:
    def __init__(self, tts_engine):
        self.file_path = Config.REMINDERS_PATH
        self.tts = tts_engine
        self._lock = threading.Lock()
        self.reminders = self._load_reminders()
        self.running = True

        self.thread = threading.Thread(target=self._check_reminders, daemon=True)
        self.thread.start()

    def _load_reminders(self):
        try:
            with open(self.file_path, "r") as f:
                content = f.read().strip()
                if not content:
                    return []
                data = json.loads(content)
                return data if isinstance(data, list) else []
        except (FileNotFoundError, json.JSONDecodeError) as e:
            if isinstance(e, json.JSONDecodeError):
                logger.warning("Reminders file is corrupted. Starting with an empty list.")
            return []

    def _save_reminders(self):
        with open(self.file_path, "w") as f:
            json.dump(self.reminders, f)

    def add_reminder(self, task, trigger_time):
        if isinstance(trigger_time, str):
            parsed = dateparser.parse(
                trigger_time,
                settings={"PREFER_DATES_FROM": "future", "RELATIVE_BASE": datetime.now()},
            )
            if not parsed:
                return "I couldn't understand the time for that reminder."
            trigger_time = parsed

        with self._lock:
            self.reminders.append({
                "task": task,
                "time": trigger_time.isoformat(),
            })
            self._save_reminders()
        return f"Reminder set for {trigger_time.strftime('%H:%M')}."

    def _check_reminders(self):
        while self.running:
            try:
                now = datetime.now()
                due_tasks = []

                with self._lock:
                    active_reminders = []
                    for rem in self.reminders:
                        rem_time = datetime.fromisoformat(rem["time"])
                        if now >= rem_time:
                            due_tasks.append(rem.get("task", "You have a notification"))
                        else:
                            active_reminders.append(rem)

                    if len(active_reminders) != len(self.reminders):
                        self.reminders = active_reminders
                        self._save_reminders()

                for task in due_tasks:
                    self.tts.speak(f"Reminder: {task}")
            except Exception as e:
                logger.error(f"Reminder check error: {e}")

            time.sleep(10)

    def stop(self):
        """Stop the background reminder checker loop."""
        self.running = False
