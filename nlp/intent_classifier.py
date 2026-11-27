import joblib
import os
from utils.logger import setup_logger

logger = setup_logger("IntentClassifier")

class IntentClassifier:
    def __init__(self, model_path="assistant_model.pkl"):
        self.model = None
        if os.path.exists(model_path):
            self.model = joblib.load(model_path)
        else:
            logger.warning("⚠️ Model not found. Run train_model.py first.")

    def predict(self, text):
        text = text.lower().strip()
        
        # 1. Direct Keyword Overrides (The "Rule-Based" Layer)
        # This guarantees 100% success for common commands regardless of ML confidence
        if text.startswith("open ") or text.startswith("launch "):
            return "OPEN_APP", 1.0
        if "weather" in text:
            return "GET_WEATHER", 1.0
        if "remind me" in text or "set reminder" in text:
            return "SET_REMINDER", 1.0
        if "search" in text or "google" in text:
            return "SEARCH_WEB", 1.0
        if text in ["stop", "exit", "quit", "bye"]:
            return "EXIT", 1.0

        # 2. ML Prediction (The "Smart" Layer)
        if not self.model:
            return "UNKNOWN", 0.0
        
        try:
            probas = self.model.predict_proba([text])[0]
            max_proba = max(probas)
            prediction = self.model.classes_[probas.argmax()]
            
            logger.info(f"ML Prediction: {prediction} ({max_proba:.2f})")
            return prediction, max_proba
        except Exception as e:
            logger.error(f"Prediction Error: {e}")
            return "UNKNOWN", 0.0