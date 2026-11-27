from google import genai
from config import Config

def list_models():
    client = genai.Client(api_key=Config.GEMINI_API_KEY)
    try:
        print("Fetching available models...")
        # We list models to see the exact IDs available to you
        for model in client.models.list(config={"page_size": 100}):
            print(f"- {model.name}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    list_models()