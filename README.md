# 🎙️ AI Voice Assistant

An intelligent, multi-modal, dual-mode (Online & Offline) AI Voice Assistant built in Python. Powered by **Google Gemini** for generative intelligence and reasoning, **Microsoft Edge Neural TTS** for lifelike speech synthesis, **Ollama / Scikit-learn** for local offline resilience, and **FastAPI** for background service and API integration.

---

## 🌟 Key Features

- **🌐 / 🔌 Dual Mode Architecture (Online + Offline)**:
  - **Online Mode**: Uses Google Gemini (`gemini-2.5-flash`, `gemini-2.0-flash`) for dynamic reasoning, contextual conversation, and intelligent intent routing.
  - **Offline Mode**: Seamlessly switches to local intelligence (Ollama `llama3` or built-in Scikit-learn TF-IDF classifier) with offline TTS (`pyttsx3`) whenever internet connectivity drops or upon explicit command.

- **🗣️ Natural Voice Recognition & Dual TTS**:
  - Voice input with automatic speech recognition (`SpeechRecognition`).
  - High-fidelity cloud neural voice synthesis via `edge-tts` and `pygame` with multi-language support (English, Hindi, Spanish, French, etc.).
  - Instant offline speech fallback using `pyttsx3`.

- **💻 Autonomous Coding & Problem Solver**:
  - **Screen Reader Hotkey (`Ctrl + Alt + R`)**: Captures active problem statements or errors from your screen, queries the AI for pure code solutions, and stages the result.
  - **Auto-Type Hotkey (`Ctrl + Alt + P`)**: Simulates human keystrokes to type out the staged solution directly into your IDE or editor without triggering clipboard issues or browser shortcuts.

- **🛡️ Safe Terminal Command Execution**:
  - Translates natural language requests into system commands.
  - Enforces explicit voice authorization (`yes`, `proceed`, etc.) before executing any shell/terminal commands to protect your system.

- **⚙️ OS & System Automation**:
  - Control master volume, mute/unmute, screen brightness, and power states (lock, shutdown, restart).
  - Launch desktop applications (`notepad`, `calculator`, `vscode`, `spotify`, etc.) or web apps (`youtube`, `github`, `gmail`).
  - Native Windows File Explorer and drive routing (e.g., "open drive D" or "open explorer").

- **🔍 Web Search, Knowledge & Weather**:
  - Real-time weather forecasting via OpenWeatherMap API.
  - Quick Wikipedia summaries and direct Google search queries.
  - Tells jokes with `pyjokes` when requested.

- **🧠 Context & Persistent Memory**:
  - Multi-turn conversation buffer for contextual dialogue.
  - Persistent memory store (`jarvis_memory.json`) to remember facts, user preferences, and personal details across sessions.
  - Task & reminder scheduler (`reminders.json`) with spoken notifications.

- **🚀 FastAPI Background Gateway**:
  - Run the voice assistant concurrently with a FastAPI web server (`server.py`) for health monitoring, remote control, and future dashboard integration.

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    User([👤 User]) -->|Voice / Hotkeys| Mic[Microphone / Keyboard Listener]
    Mic --> STT[Speech Recognition & Intent Parser]
    
    STT --> NetworkCheck{Network Available?}
    NetworkCheck -->|Yes - Online| Gemini[Google Gemini GenAI Engine]
    NetworkCheck -->|No - Offline| Fallback[Ollama LLM / ML Fallback Model]
    
    Gemini --> Router{Intent Dispatcher}
    Fallback --> Router
    
    Router --> AppControl[App Control & File Explorer]
    Router --> CodingAssist[Coding & Screen Solver]
    Router --> TermCmd[Terminal Commands with Voice Auth]
    Router --> SysOps[System Volume / Power / Brightness]
    Router --> WebWeather[Weather / Wikipedia / Google]
    Router --> MemoryRemind[Memory & Reminders]
    
    Router --> TTS[Text-to-Speech Engine]
    TTS -->|Online| EdgeTTS[Microsoft Edge Neural Audio]
    TTS -->|Offline| Pyttsx3[pyttsx3 Offline Audio]
    EdgeTTS --> AudioOut([🔊 Speaker Output])
    Pyttsx3 --> AudioOut
```

---

## 📁 Repository Structure

```text
voice_assistant/
├── commands/                   # Modular intent command executors
│   ├── app_control.py          # Launch desktop applications & websites
│   ├── coder.py                # Coding assistant & screen problem solver
│   ├── knowledge.py            # Wikipedia lookups & informational queries
│   ├── media.py                # Media controls & music playback
│   ├── reminders.py            # Reminders manager and background scheduler
│   ├── system_ops.py           # Volume, screen, battery, power management
│   ├── tool_runner.py          # Dynamic tool execution dispatcher
│   ├── vision.py               # Vision and screenshot capabilities
│   ├── weather.py              # Weather queries via OpenWeatherMap API
│   └── web_search.py           # Web search routing
├── core/                       # Core engine components
│   ├── ai_brain.py             # Dual-brain (Gemini Online + Ollama/Fallback)
│   ├── assistant_engine.py     # Main engine loop, routing, and hotkey binding
│   ├── context_manager.py      # Conversation turn & context manager
│   └── memory.py               # Persistent user memory store
├── nlp/                        # Natural Language Processing
│   ├── entity_extractor.py     # Parameter & entity parsing
│   └── intent_classifier.py    # Offline intent classification pipeline
├── speech/                     # Speech recognition & generation
│   ├── recognizer.py           # Speech-to-text listener
│   └── tts.py                  # Thread-safe dual TTS (Edge-TTS & pyttsx3)
├── utils/                      # Utilities
│   └── logger.py               # Formatted console & file logger
├── .env.example                # Example environment variable template
├── .gitignore                  # Git ignore rules (secrets, cache, etc.)
├── assistant_model.pkl         # Pre-trained scikit-learn offline intent model
├── check_model.py              # Diagnostics for trained model verification
├── config.py                   # Central configuration & path mappings
├── debug_ai.py                 # Standalone script to test Gemini / AI response
├── jarvis_memory.json          # Persistent memory store for user facts
├── main.py                     # CLI entry point to start the Voice Assistant
├── reminders.json              # Active reminder persistence file
├── requirements.txt            # Python package dependencies
├── server.py                   # FastAPI background server & REST gateway
└── train_model.py              # Training script to retrain the offline ML model
```

---

## ⚡ Quick Start

### 1. Prerequisites
- **Python 3.10+**
- **Microphone & Speakers**
- *(Optional)* [Ollama](https://ollama.com/) with `llama3` for advanced offline conversational AI.
- *(Optional)* Google Gemini API Key and OpenWeatherMap API Key.

### 2. Clone the Repository
```bash
git clone https://github.com/VisheshJangir645/voice_assistant.git
cd voice_assistant
```

### 3. Set Up Virtual Environment
```bash
python -m venv venv

# On Windows (PowerShell):
.\venv\Scripts\Activate.ps1

# On Linux/macOS:
source venv/bin/activate
```

### 4. Install Dependencies
```bash
pip install -r requirements.txt
```

> **Note for PyAudio on Windows**: If `pip install pyaudio` fails, install the precompiled wheel:
> ```bash
> pip install pipwin
> pipwin install pyaudio
> ```

### 5. Configure Environment Variables
Copy `.env.example` to `.env` and fill in your API credentials:
```bash
cp .env.example .env
```
Edit `.env`:
```env
OPENWEATHER_API_KEY=your_openweather_api_key_here
GEMINI_API_KEY=your_gemini_api_key_here
CITY_DEFAULT=New York
SPEECH_RATE=150
SPEECH_VOLUME=1.0
VOICE_ID=1
```

---

## 🚀 Running the Assistant

### Option A: Standard Voice Assistant CLI
Run the main voice loop directly in your console:
```bash
python main.py
```

### Option B: Background Service with FastAPI Web Server
Run the assistant as a background daemon accompanied by a REST API on `http://127.0.0.1:8000`:
```bash
python server.py
```
API Endpoints:
- `GET /` — Engine status and current operating mode (`online` / `offline`).
- `GET /api/status` — Health metrics and pending solutions status.
- `GET /docs` — Interactive Swagger API documentation.

---

## ⌨️ Global Hotkeys

| Shortcut | Action | Description |
|---|---|---|
| `Ctrl + Alt + R` | **Capture & Solve** | Selects and reads a problem or error on screen, sends it to Gemini, and prepares a code solution. |
| `Ctrl + Alt + P` | **Type Solution** | Types out the staged solution directly into your active window/editor. |

---

## 🗣️ Example Voice Commands

| Category | Example Phrases |
|---|---|
| **Mode Switching** | `"Go offline"`, `"Switch to offline mode"`, `"Switch to online"` |
| **App Launching** | `"Open Chrome"`, `"Launch VS Code"`, `"Open Notepad"`, `"Open Spotify"` |
| **File Explorer** | `"Open File Explorer"`, `"Open Drive C"`, `"Open Drive D"` |
| **System Controls** | `"Volume up"`, `"Mute volume"`, `"Take a screenshot"`, `"What time is it?"`, `"Lock the system"` |
| **Terminal Operations**| `"List all files in this directory"`, `"Check git status"` *(requires voice confirmation)* |
| **Web & Info** | `"Search Google for quantum computing"`, `"Who is Nikola Tesla on Wikipedia"` |
| **Weather** | `"What's the weather today?"`, `"Weather in Tokyo"` |
| **Reminders** | `"Remind me to submit the assignment in 10 minutes"` |
| **Memory** | `"Remember that my favorite language is Python"`, `"What is my favorite language?"` |
| **Coding** | `"Fix the bugs in my code"`, `"Write a python script to parse JSON"` |
| **Exit** | `"Shut down"`, `"Exit"`, `"Quit"`, `"Goodbye"` |

---

## 🧠 Retraining the Offline Model

To expand or update the offline NLP classifier:
1. Open `train_model.py` and add new command-intent training pairs to `data`.
2. Run the training script:
   ```bash
   python train_model.py
   ```
3. Verify the generated pipeline with:
   ```bash
   python check_model.py
   ```

---

## 🔒 Security & Privacy

- Sensitive files such as `.env` and personal memory logs are excluded from source control via `.gitignore`.
- Destructive terminal commands will never execute without explicit, interactive voice authorization.
- In Offline mode, all audio processing and AI generation remain completely local on your device.

---

## 📄 License

This project is open-source and available under the [MIT License](LICENSE).

---

## 👤 Author

**Vishesh Jangir**
- GitHub: [@VisheshJangir645](https://github.com/VisheshJangir645)
- Email: [visheshjangir1802@gmail.com](mailto:visheshjangir1802@gmail.com)
