import os
import psutil
import pyautogui
from utils.logger import setup_logger
import subprocess
import screen_brightness_control as sbc

logger = setup_logger("SystemOps")

def execute_system_command(text):
    """Handles deep system commands like typing, window management, and power states."""
    command = text.lower()
    
    # --- Hands-Free Typing ---
    if "type for me" in command:
        extracted_text = command.replace("type for me", "").strip()
        if extracted_text:
            logger.info(f"Typing: {extracted_text}")
            pyautogui.write(extracted_text, interval=0.02)
            return "Done typing."
        return "What exactly do you want me to type?"

    # --- Physical Keyboard Navigation (NEW) ---
    if "press enter" in command or "hit enter" in command:
        pyautogui.press('enter')
        return "Pressing Enter."
    elif "copy that" in command or "copy text" in command or command == "copy":
        pyautogui.hotkey('ctrl', 'c')
        return "Copied to clipboard."
    elif "paste that" in command or "paste text" in command or command == "paste":
        pyautogui.hotkey('ctrl', 'v')
        return "Pasted from clipboard."
    elif "select all" in command:
        pyautogui.hotkey('ctrl', 'a')
        return "Selected all text."
    elif "close window" in command or "close this" in command or "close app" in command:
        logger.info("Closing active window...")
        pyautogui.hotkey('alt', 'f4')
        return "Closing the active window."
    elif "switch window" in command or "next window" in command or "switch app" in command:
        logger.info("Switching windows...")
        pyautogui.keyDown('alt')
        pyautogui.press('tab')
        pyautogui.keyUp('alt')
        return "Switching windows."
    elif "open file explorer" in command or "open my documents" in command:
        os.system("explorer")
        return "Opening File Explorer."
    elif "task manager" in command:
        pyautogui.hotkey('ctrl', 'shift', 'esc')
        return "Opening Task Manager."

    # --- Hardware & Media Controls ---
    elif "volume up" in command or "increase volume" in command:
        logger.info("Increasing volume...")
        pyautogui.press('volumeup', presses=5) 
        return "Turning the volume up."
    elif "volume down" in command or "decrease volume" in command:
        logger.info("Decreasing volume...")
        pyautogui.press('volumedown', presses=5)
        return "Turning the volume down."
    elif "mute" in command:
        logger.info("Muting system audio...")
        pyautogui.press('volumemute')
        return "System audio muted."

    # --- Display Brightness ---
    elif "brightness up" in command or "increase brightness" in command:
        logger.info("Increasing screen brightness...")
        try:
            current = sbc.get_brightness(display=0)[0]
            sbc.set_brightness(min(100, current + 25))
            return "Increasing screen brightness."
        except Exception as e:
            logger.error(f"Brightness Error: {e}")
            return "I cannot control the brightness on this specific monitor."

    elif "brightness down" in command or "dim" in command or "decrease brightness" in command:
        logger.info("Decreasing screen brightness...")
        try:
            current = sbc.get_brightness(display=0)[0]
            sbc.set_brightness(max(0, current - 25))
            return "Dimming the screen."
        except Exception as e:
            logger.error(f"Brightness Error: {e}")
            return "I cannot control the brightness on this specific monitor."

    # --- Window Management ---
    elif "minimize all" in command or "show desktop" in command or "hide" in command:
        logger.info("Minimizing all windows...")
        pyautogui.hotkey('win', 'd') 
        return "Minimizing all windows."

    # --- Power States ---
    elif "lock" in command and ("screen" in command or "computer" in command):
        logger.info("Locking the computer...")
        os.system("rundll32.exe user32.dll,LockWorkStation") 
        return "I have locked your screen."
    elif "shutdown" in command or "turn off" in command:
        logger.warning("Initiating system shutdown...")
        os.system("shutdown /s /t 5")
        return "Shutting down the system in 5 seconds."
    elif "restart" in command or "reboot" in command:
        logger.warning("Initiating system restart...")
        os.system("shutdown /r /t 5")
        return "Restarting the system in 5 seconds."
        
    return "I couldn't understand that system command."

def get_system_status():
    """Reads deep hardware metrics and formats them into a spoken report."""
    try:
        logger.info("Gathering system diagnostics...")
        
        # 1. CPU Usage
        cpu_percent = psutil.cpu_percent(interval=1)
        
        # 2. RAM Usage
        memory = psutil.virtual_memory()
        ram_percent = memory.percent
        # Convert available bytes to Gigabytes
        ram_available_gb = round(memory.available / (1024 ** 3), 1) 
        
        # 3. Battery Status (If running on a laptop)
        battery_status = ""
        if hasattr(psutil, "sensors_battery"):
            battery = psutil.sensors_battery()
            if battery:
                plugged = "plugged in" if battery.power_plugged else "on battery power"
                battery_status = f" The battery is at {battery.percent} percent and is currently {plugged}."

        # 4. Format the spoken report
        report = (
            f"Your CPU is currently running at {cpu_percent} percent capacity. "
            f"You are using {ram_percent} percent of your memory, with {ram_available_gb} gigabytes free."
            f"{battery_status}"
        )
        
        # Add a warning if the system is struggling
        if cpu_percent > 85:
            report += " Warning: Your CPU usage is very high. You might want to close some applications."
        elif ram_percent > 90:
            report += " Warning: You are almost out of RAM."
            
        return report

    except Exception as e:
        logger.error(f"Diagnostics Error: {e}")
        return "I encountered an error while trying to read your system hardware."
    
def run_terminal_command(command_string):
    """Executes arbitrary raw terminal commands visibly on the user's screen."""
    try:
        logger.warning(f"⚠️ EXECUTING RAW OS COMMAND: {command_string}")
        
        # 'start cmd.exe /k' physically opens a new visible terminal window.
        # The '/k' ensures the window stays open after the command runs so you can read it.
        os.system(f'start cmd.exe /k "{command_string}"')
        
        return "Command executed successfully on your screen."
            
    except Exception as e:
        logger.error(f"Terminal Execution Error: {e}")
        return "I encountered a severe error trying to run that command."