import pyautogui

def control_media(text):
    text = text.lower()
    
    if "play" in text or "pause" in text:
        pyautogui.press("playpause")
        return "Toggling media playback."
    
    elif "next" in text or "skip" in text:
        pyautogui.press("nexttrack")
        return "Skipping to the next track."
        
    elif "previous" in text or "back" in text:
        pyautogui.press("prevtrack")
        return "Playing the previous track."
        
    return "I couldn't figure out that media command."