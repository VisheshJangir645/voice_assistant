from collections import deque

class ContextManager:
    def __init__(self):
        self.history = deque(maxlen=3)
        self.last_intent = None
        self.last_entities = {}

    def update(self, user_text, intent, entities):
        self.history.append({"text": user_text, "intent": intent})
        self.last_intent = intent
        if entities:
            self.last_entities = entities

    def get_last_city(self):
        return self.last_entities.get("city")