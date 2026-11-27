import os
import ssl
import threading
import uvicorn
from fastapi import FastAPI

# 1. The master switch for native Python SSL
os.environ["PYTHONHTTPSVERIFY"] = "0"

# 2. Hijack aiohttp (used by the TTS engine) to force an unverified context
unverified_context = ssl._create_unverified_context()
unverified_context.check_hostname = False
unverified_context.verify_mode = ssl.CERT_NONE

ssl.create_default_context = lambda *args, **kwargs: unverified_context
ssl._create_default_https_context = lambda *args, **kwargs: unverified_context

# 3. Now we can safely import the engine
from core.assistant_engine import AssistantEngine

# 4. Create FastAPI App
app = FastAPI(title="Voice Assistant Server", description="Background agent API & Dashboard Gateway")

# Global reference to assistant
assistant = None

@app.on_event("startup")
async def startup_event():
    global assistant
    print("🚀 Booting AI Engine...")
    assistant = AssistantEngine()
    
    # Boot the main assistant voice loop in a daemon thread 
    # so it processes perfectly in the background alongside the web server.
    t = threading.Thread(target=assistant.run, daemon=True)
    t.start()
    print("✅ AI Engine running in background.")

@app.get("/")
def read_root():
    return {
        "status": "Voice Assistant Active", 
        "mode": assistant.mode if assistant else "Offline"
    }

@app.get("/api/status")
def get_status():
    """Future endpoint for a web dashboard to hit"""
    return {
        "engine_active": assistant.running if assistant else False,
        "mode": assistant.mode if assistant else "unknown",
        "pending_solution": bool(assistant.pending_solution) if assistant else False
    }

if __name__ == "__main__":
    print("🌐 Starting FastAPI Server on port 8000...")
    uvicorn.run(app, host="127.0.0.1", port=8000)
