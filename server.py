import threading
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI
from core.assistant_engine import AssistantEngine

assistant = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global assistant
    print("🚀 Booting AI Engine...")
    assistant = AssistantEngine()

    t = threading.Thread(target=assistant.run, daemon=True)
    t.start()
    print("✅ AI Engine running in background.")

    try:
        yield
    finally:
        if assistant is not None:
            assistant.running = False
            assistant.reminder_mgr.stop()
            assistant.tts.stop()
            assistant.stt.close()


app = FastAPI(
    title="Voice Assistant Server",
    description="Background agent API & Dashboard Gateway",
    lifespan=lifespan,
)


@app.get("/")
def read_root():
    return {
        "status": "Voice Assistant Active",
        "mode": assistant.mode if assistant else "Offline",
    }


@app.get("/api/status")
def get_status():
    """Endpoint for a web dashboard to check engine status."""
    return {
        "engine_active": assistant.running if assistant else False,
        "mode": assistant.mode if assistant else "unknown",
        "pending_solution": bool(assistant.pending_solution) if assistant else False,
    }


if __name__ == "__main__":
    print("🌐 Starting FastAPI Server on port 8000...")
    uvicorn.run(app, host="127.0.0.1", port=8000)
