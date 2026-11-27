import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
import joblib
from utils.logger import setup_logger

logger = setup_logger("Trainer")

# EXPANDED Training Data
data = [
    # --- EXISTING INTENTS ---
    ("open chrome", "OPEN_APP"), ("run google chrome", "OPEN_APP"), ("launch chrome", "OPEN_APP"),
    ("open notepad", "OPEN_APP"), ("start notepad", "OPEN_APP"), ("run notepad", "OPEN_APP"),
    ("open vscode", "OPEN_APP"), ("launch visual studio code", "OPEN_APP"), ("start code", "OPEN_APP"),
    ("open calculator", "OPEN_APP"), ("can you open calculator", "OPEN_APP"),
    ("open youtube", "OPEN_APP"), ("start spotify", "OPEN_APP"),

    ("search google for python", "SEARCH_WEB"), ("google search who is elon musk", "SEARCH_WEB"),
    ("look up weather", "SEARCH_WEB"), ("search for latest news", "SEARCH_WEB"),
    ("find information on ai", "SEARCH_WEB"), ("what is the capital of france", "SEARCH_WEB"),
    ("who won the world cup", "SEARCH_WEB"),

    ("what's the weather", "GET_WEATHER"), ("weather in london", "GET_WEATHER"),
    ("tell me the temperature", "GET_WEATHER"), ("is it raining outside", "GET_WEATHER"),
    ("forecast for today", "GET_WEATHER"), ("weather update", "GET_WEATHER"),

    ("remind me in 10 minutes", "SET_REMINDER"), ("set a reminder for 5 pm", "SET_REMINDER"),
    ("wake me up at 7 am", "SET_REMINDER"), ("alarm for 8:00", "SET_REMINDER"),
    ("remind me to buy milk", "SET_REMINDER"),

    ("hello", "CHAT"), ("hi", "CHAT"), ("hey there", "CHAT"),
    ("how are you", "CHAT"), ("what's up", "CHAT"), ("who are you", "CHAT"),
    ("good morning", "CHAT"), ("good night", "CHAT"),

    ("exit", "EXIT"), ("stop", "EXIT"), ("quit", "EXIT"),
    ("shut down", "EXIT"), ("terminate", "EXIT"), ("bye", "EXIT"),

    # --- NEW INTENTS ---

    # SYSTEM_CONTROL (Volume, Screenshots, Time)
    ("volume up", "SYSTEM_CONTROL"), ("increase volume", "SYSTEM_CONTROL"),
    ("volume down", "SYSTEM_CONTROL"), ("decrease volume", "SYSTEM_CONTROL"),
    ("mute sound", "SYSTEM_CONTROL"), ("unmute", "SYSTEM_CONTROL"),
    ("take a screenshot", "SYSTEM_CONTROL"), ("capture screen", "SYSTEM_CONTROL"),
    ("what time is it", "SYSTEM_CONTROL"), ("tell me the time", "SYSTEM_CONTROL"),
    ("what's the date today", "SYSTEM_CONTROL"), ("current date", "SYSTEM_CONTROL"),

    # --- BUG FIXING COMMANDS ---
    ("fix the errors in my code", "FIX_CODE"),
    ("resolve the bugs in this file", "FIX_CODE"),
    ("why is my code crashing please fix it", "FIX_CODE"),
    ("debug the active window and fix it", "FIX_CODE"),
    ("find the error and rewrite the code", "FIX_CODE"),

    # WIKIPEDIA
    ("who is albert einstein", "WIKIPEDIA"), ("tell me about python programming", "WIKIPEDIA"),
    ("who was barack obama", "WIKIPEDIA"), ("what is a black hole", "WIKIPEDIA"),
    ("wiki search tesla", "WIKIPEDIA"), ("information on mars", "WIKIPEDIA"),
    ("search wikipedia for dogs", "WIKIPEDIA"),

    # --- NEW SYSTEM CONTROLS ---
    ("empty recycle bin", "SYSTEM_CONTROL"), ("empty the trash", "SYSTEM_CONTROL"),
    ("put the computer to sleep", "SYSTEM_CONTROL"), ("lock the computer", "SYSTEM_CONTROL"),
    ("restart computer", "SYSTEM_CONTROL"), ("shut down computer", "SYSTEM_CONTROL"),
    # --- SYSTEM DIAGNOSTICS COMMANDS ---
    ("how is my computer doing", "SYSTEM_DIAGNOSTICS"),
    ("what is my cpu usage right now", "SYSTEM_DIAGNOSTICS"),
    ("check my ram usage", "SYSTEM_DIAGNOSTICS"),
    ("give me a system hardware report", "SYSTEM_DIAGNOSTICS"),
    ("are we running out of memory", "SYSTEM_DIAGNOSTICS"),

    # --- NEW MEDIA CONTROLS ---
    ("play music", "MEDIA_CONTROL"), ("pause the video", "MEDIA_CONTROL"),
    ("pause music", "MEDIA_CONTROL"), ("resume playback", "MEDIA_CONTROL"),
    ("next track", "MEDIA_CONTROL"), ("skip this song", "MEDIA_CONTROL"),
    ("previous track", "MEDIA_CONTROL"), ("go back a song", "MEDIA_CONTROL"),

    # --- NEW CODING COMMANDS ---
    ("write a python script to sort a list", "WRITE_CODE"),
    ("code a c++ program using stl containers", "WRITE_CODE"),
    ("create an html website with smooth animations", "WRITE_CODE"),
    ("write some python code for a voice assistant", "WRITE_CODE"),
    ("can you code a quick python script for me", "WRITE_CODE"),
    ("help me write a c++ algorithm", "WRITE_CODE"),
    ("write code to print hello world", "WRITE_CODE"),

    # --- CODING COMMANDS (MULTI-LANGUAGE) ---
    ("write a python script to sort a list", "WRITE_CODE"),
    ("write a python script and test it to make sure it works", "AGENT_CODE"),
    ("build a basic news fact checking module and test it", "AGENT_CODE"),
    ("create an autonomous script for this and run it", "AGENT_CODE"),
    ("write a python module and execute it to see if it works", "AGENT_CODE"),
    ("build a fake news detector script and test the output", "AGENT_CODE"),
    ("code a c++ program using stl containers", "WRITE_CODE"),
    ("create an html website with smooth animations", "WRITE_CODE"),
    ("write a java application to read a file", "WRITE_CODE"),
    ("create a javascript react component", "WRITE_CODE"),
    ("code a rust backend server", "WRITE_CODE"),
    ("write a complex sql query to join tables", "WRITE_CODE"),
    ("build a c# unity script for player movement", "WRITE_CODE"),
    ("write a bash script to automate backups", "WRITE_CODE"),
    ("can you code a quick ruby script for me", "WRITE_CODE"),
    ("help me write a go language microservice", "WRITE_CODE"),
    ("write code to print hello world", "WRITE_CODE"),

    # --- CUSTOM TOOL COMMANDS ---
    ("check this headline for me", "USE_FACT_CHECKER"),
    ("verify this news story", "USE_FACT_CHECKER"),
    ("is this headline fake news", "USE_FACT_CHECKER"),
    ("fact check this article please", "USE_FACT_CHECKER"),
    ("run the headline verifier", "USE_FACT_CHECKER"),

    # --- MEMORY COMMANDS ---
    ("remember that my favorite programming language is python", "REMEMBER_FACT"),
    ("jarvis memorize this my car keys are in the top drawer", "REMEMBER_FACT"),
    ("store this fact for later i am allergic to peanuts", "REMEMBER_FACT"),
    ("remember that my wife's name is sarah", "REMEMBER_FACT"),
    ("write this down the gate code is 1234", "REMEMBER_FACT"),
    ("remember that my preferred language for algorithmic problems is c++", "REMEMBER_FACT"),
    ("and remember that my preferred language is python", "REMEMBER_FACT"),
    ("hey jarvis remember that i like c++", "REMEMBER_FACT"),
    ("alexa please remember this fact for later", "REMEMBER_FACT"),
    
    # --- AUTONOMOUS AGENT COMMANDS ---
    ("write a python script and test it to make sure it works", "AGENT_CODE"),
    ("build an app and run it yourself", "AGENT_CODE"),
    ("write an automated test script and fix any bugs", "AGENT_CODE"),
    ("create a python program and execute it", "AGENT_CODE"),

    # --- DEBUGGING COMMANDS ---
    ("read main.py and tell me what it does", "DEBUG_CODE"),
    ("find the bug in script.py", "DEBUG_CODE"),
    ("check index.html for errors", "DEBUG_CODE"),
    ("can you debug calculator.cpp for me", "DEBUG_CODE"),
    ("what is wrong with app.js", "DEBUG_CODE"),
    ("review my code in test.py", "DEBUG_CODE"),
    ("find the bug in this file", "DEBUG_CODE"),
    ("read the code I have open", "DEBUG_CODE"),
    ("debug my active screen", "DEBUG_CODE"),
    ("what is wrong with this code", "DEBUG_CODE"),
    ("review the script i am looking at", "DEBUG_CODE"),
    ("look at my screen and find the error", "DEBUG_CODE"),

    # --- GHOSTWRITER COMMANDS ---
    ("solve the problem and write it where my cursor is", "PASTE_SOLUTION"),
    ("write the answer directly on my screen", "PASTE_SOLUTION"),
    ("solve this and paste it in my editor", "PASTE_SOLUTION"),
    ("look at the screen and type the solution out for me", "PASTE_SOLUTION"),
    ("drop the code right here", "PASTE_SOLUTION"),

    # --- VISUAL CODING COMMANDS ---
    ("solve the problem statement on my screen", "SOLVE_SCREEN_PROBLEM"),
    ("write code for the challenge on my monitor", "SOLVE_SCREEN_PROBLEM"),
    ("read the problem here and write a script for it", "SOLVE_SCREEN_PROBLEM"),
    ("solve this leetcode problem for me", "SOLVE_SCREEN_PROBLEM"),
    ("build a solution for the visual prompt", "SOLVE_SCREEN_PROBLEM"),

    # --- VISION COMMANDS ---
    ("look at my screen and tell me what this is", "VISION_COMMAND"),
    ("what am i looking at right now", "VISION_COMMAND"),
    ("read this error message on my screen", "VISION_COMMAND"),
    ("jarvis can you see this graph", "VISION_COMMAND"),
    ("explain this diagram to me", "VISION_COMMAND"),
    ("what does this webpage say", "VISION_COMMAND"),
    ("look at my screen and tell me what this is", "VISION_COMMAND"),
    ("what am i looking at right now", "VISION_COMMAND"),
    ("read this error message on my screen", "VISION_COMMAND"),
    ("jarvis can you see this graph", "VISION_COMMAND"),
    ("explain this diagram to me", "VISION_COMMAND"),
    ("what does this webpage say", "VISION_COMMAND"),
    ("what do you see on my screen", "VISION_COMMAND"),
    ("can you see my screen", "VISION_COMMAND"),
    ("tell me what is on my screen", "VISION_COMMAND"),

    # TELL_JOKE
    ("tell me a joke", "TELL_JOKE"), ("make me laugh", "TELL_JOKE"),
    ("say something funny", "TELL_JOKE"), ("crack a joke", "TELL_JOKE")
]

def train():
    df = pd.DataFrame(data, columns=["text", "intent"])

    # Using 'lbfgs' solver as you established earlier
    model = make_pipeline(
        TfidfVectorizer(lowercase=True, stop_words='english'), 
        LogisticRegression(solver='lbfgs', C=10.0, max_iter=1000) 
    )

    try:
        model.fit(df["text"], df["intent"])
        joblib.dump(model, "assistant_model.pkl")
        logger.info("✅ Model retrained successfully with new commands.")
    except Exception as e:
        logger.error(f"Training Failed: {e}")

if __name__ == "__main__":
    train()