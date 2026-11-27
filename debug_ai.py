import os
from google import genai
from google.genai import types
from config import Config

# Force native DNS resolution to avoid gRPC firewall issues
os.environ["GRPC_DNS_RESOLVER"] = "native"


def debug_connection():
    print(f"Testing API Key: {Config.GEMINI_API_KEY[:5]}...{Config.GEMINI_API_KEY[-5:]}")
    client = genai.Client(
        api_key=Config.GEMINI_API_KEY,
        http_options=types.HttpOptions(client_args={"verify": False}),
    )

    print("\nListing Available Models for your Key:")
    try:
        for m in client.models.list():
            print(f" - {m.name}")
    except Exception as e:
        print(f"Could not list models: {e}")

    print("\n🧪 Testing Generation:")
    test_models = [
        "gemini-3-flash-preview",
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-3-pro-preview",
    ]

    for model in test_models:
        print(f"   Testing {model}...", end=" ")
        try:
            client.models.generate_content(model=model, contents="Hi")
            print("✅ SUCCESS")
        except Exception as e:
            print(f"FAILED: {e}")


if __name__ == "__main__":
    debug_connection()
