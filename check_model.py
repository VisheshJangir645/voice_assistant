from google import genai
from google.genai import types
from config import Config


def list_models():
    client = genai.Client(
        api_key=Config.GEMINI_API_KEY,
        http_options=types.HttpOptions(client_args={"verify": False}),
    )
    try:
        print("Fetching available models...")
        for model in client.models.list(config={"page_size": 100}):
            print(f"- {model.name}")
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    list_models()
