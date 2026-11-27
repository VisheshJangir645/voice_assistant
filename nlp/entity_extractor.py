import re
import dateparser
from datetime import datetime
import re

class EntityExtractor:
    @staticmethod
    def extract_app_name(text, app_list):
        for app in app_list:
            if app in text.lower():
                return app
        return None

    @staticmethod
    def extract_city(text):
        # Basic heuristic: Look for "in [City]"
        match = re.search(r"in\s+([a-zA-Z\s]+)", text)
        if match:
            # Clean up if user said "in London tomorrow" -> extract just "London"
            # This is a simplified version; spaCy is better for robust NER.
            raw_city = match.group(1).strip()
            return raw_city.split()[0] 
        return None

    @staticmethod
    def extract_time(text):
        # Uses dateparser to handle "in 10 mins", "at 5pm"
        settings = {'PREFER_DATES_FROM': 'future', 'RELATIVE_BASE': datetime.now()}
        dt = dateparser.parse(text, settings=settings)
        return dt
    
    @staticmethod
    def extract_filename(text):
        """Extracts common programming file names from spoken text."""
        # Looks for words ending in .py, .cpp, .html, .js, .java, etc.
        # Also handles cases where speech-to-text puts a space like "script . py"
        text = text.replace(" . ", ".").replace(" dot ", ".")
        match = re.search(r'[\w-]+\.(py|cpp|c|html|js|java|txt|json|cs|rs|go|sh)', text)
        
        if match:
            return match.group(0)
        return None