import os
import subprocess
from utils.logger import setup_logger
import pyautogui
import pyperclip
import time
from PIL import ImageGrab

logger = setup_logger("Coder")

def write_code_to_file(ai_brain, voice_prompt):
    # Create a dedicated workspace near your current projects
    # You can change this path to wherever you keep your code
    workspace_dir = r"D:\projects\AI_Workspace"
    os.makedirs(workspace_dir, exist_ok=True)

    # Ask the AI Brain for the filename and the code
    filename, code_content, status = ai_brain.generate_code(voice_prompt)
    
    if code_content and filename:
        filepath = os.path.join(workspace_dir, filename)

        # 1. Save the code to your local device
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(code_content)
        except Exception as e:
            logger.error(f"File Save Error: {e}")
            return "I wrote the code, but failed to save it to your drive."

        # 2. Open it in VS Code (Assuming 'code' is in your system PATH)
        try:
            subprocess.Popen(['code', filepath], shell=True)
            return f"I have written the code and opened {filename} in your editor."
        except Exception as e:
            logger.error(f"VS Code Launch Error: {e}")
            return f"I saved the file as {filename} in your AI Workspace, but couldn't open VS Code."
            
    else:
        return status
    
def read_and_debug_file(ai_brain, voice_prompt, filename):
    # This must match the workspace folder you set up previously
    workspace_dir = r"D:\projects\AI_Workspace"
    filepath = os.path.join(workspace_dir, filename)

    # 1. Check if the file exists
    if not os.path.exists(filepath):
        return f"I couldn't find a file named {filename} in your AI workspace."

    # 2. Read the file
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            code_content = f.read()
    except Exception as e:
        logger.error(f"File Read Error: {e}")
        return f"I found {filename}, but I don't have permission to read it."

    # 3. Send the code to the AI Brain
    response = ai_brain.debug_code(code_content, voice_prompt)
    return response

def debug_active_window(ai_brain, voice_prompt):
    try:
        # 1. Simulate keystrokes
        pyautogui.hotkey('ctrl', 'a')
        time.sleep(0.1)
        pyautogui.hotkey('ctrl', 'c')
        time.sleep(0.1)
        pyautogui.press('right')       
            
        # 2. Grab text safely
        code_content = pyperclip.paste()
            
        # --- CLIPBOARD SAFETY CHECK ---
        if not isinstance(code_content, str):
            return "I copied something, but it wasn't text. Please click inside your code editor."
                
        if not code_content or len(code_content.strip()) < 5:
            return "I couldn't read enough code. Please make sure your code editor is active."
                
        # 3. Debug
        response = ai_brain.debug_code(code_content, voice_prompt)
        pyperclip.copy("") 
            
        return response
        
    except pyautogui.FailSafeException:
        return "My safety mechanism was triggered. Please move your mouse away from the corners of the screen."
    except Exception as e:
        logger.error(f"Screen Reader Error: {e}")
        return "I encountered an error while trying to read your screen."
    
def auto_build_and_test(ai_brain, voice_prompt):
    workspace_dir = r"D:\projects\AI_Workspace"
    os.makedirs(workspace_dir, exist_ok=True)
    
    logger.info("Drafting initial code...")
    
    # --- PREVENT INVISIBLE HANGS ---
    safe_prompt = voice_prompt + """ 
    CRITICAL: This code will be executed in a headless automated testing environment. 
    DO NOT use input() prompts, infinite while-loops, or GUI windows (like tkinter or pygame) 
    unless specifically asked. Hardcode test variables instead so the script can run to completion."""
    
    filename, code_content, status = ai_brain.generate_code(safe_prompt)
    # ... rest of the function remains the same
    
    if not code_content or not filename:
        return status

    filepath = os.path.join(workspace_dir, filename)
    
    # We only auto-execute Python files for safety
    if not filename.endswith(".py"):
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(code_content)
        subprocess.Popen(['code', filepath], shell=True)
        return f"I wrote {filename}, but I currently only run automated tests on Python scripts."

    max_retries = 3
    for attempt in range(max_retries):
        logger.info(f"🔄 Test Attempt {attempt + 1}/{max_retries}...")
        
        # Save the current iteration of the code
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(code_content)
            
        # 2. Execute the code invisibly in the background
        try:
            # capture_output catches prints and errors, timeout stops infinite while-loops
            result = subprocess.run(['python', filepath], capture_output=True, text=True, timeout=5)
            
            # 3. Check the results
            if result.returncode == 0:
                logger.info("✅ Code executed successfully!")
                subprocess.Popen(['code', filepath], shell=True)
                
                # If it took him multiple tries, brag about it
                if attempt > 0:
                    return f"I ran into some bugs, but I successfully fixed them. The working script is now open."
                return f"Success. I wrote and tested {filename} and it runs perfectly."
                
            else:
                # The code crashed! Grab the exact error message
                error_msg = result.stderr.strip()
                logger.warning(f"❌ Execution Failed:\n{error_msg}")
                
                if attempt < max_retries - 1:
                    # Pass the error back to the brain for a rewrite
                    code_content = ai_brain.fix_code(code_content, error_msg)
                
        except subprocess.TimeoutExpired:
            logger.warning("⏱️ Script timed out.")
            return f"I wrote the script, but it timed out or got stuck in an infinite loop during testing."
            
    return "I tried to fix the code three times, but I couldn't resolve all the errors. I have saved the final attempt for you to review."

def edit_active_window(ai_brain, voice_prompt):
    try:
        logger.info("Grabing code from active window for editing...")
        
        # 1. Grab the current code
        pyautogui.hotkey('ctrl', 'a')
        time.sleep(0.2)
        pyautogui.hotkey('ctrl', 'c')
        time.sleep(0.2)
        
        existing_code = pyperclip.paste()
        
        # Safety Check: Did we actually copy code?
        if not isinstance(existing_code, str) or len(existing_code.strip()) < 5:
            return "I couldn't read the code. Please make sure your code editor is open and focused."
            
        # 2. Send to the AI Brain
        updated_code = ai_brain.edit_code(existing_code, voice_prompt)
        
        if not updated_code:
            return "I encountered an error while trying to rewrite the code."
            
        # 3. Inject the new code back into the IDE
        pyperclip.copy(updated_code)
        time.sleep(0.2)
        
        # Ensure the window is still highlighted/focused, then paste
        pyautogui.hotkey('ctrl', 'a')
        time.sleep(0.2)
        pyautogui.hotkey('ctrl', 'v')
        
        # Clear the clipboard so massive scripts don't sit in your RAM
        pyperclip.copy("") 
        
        return "I have updated the file."
        
    except Exception as e:
        logger.error(f"Macro Error: {e}")
        return "My keyboard macro failed to execute."

def fix_active_window(ai_brain, voice_prompt):
    try:
        logger.info("Grabbing broken code from active window...")
        
        # 1. Grab the broken code
        pyautogui.hotkey('ctrl', 'a')
        time.sleep(0.2)
        pyautogui.hotkey('ctrl', 'c')
        time.sleep(0.2)
        
        broken_code = pyperclip.paste()
        
        # Safety Check
        if not isinstance(broken_code, str) or len(broken_code.strip()) < 5:
            return "I couldn't read the code. Please make sure your code editor is open."
            
        # 2. Send to the AI Brain
        explanation, fixed_code = ai_brain.resolve_and_explain(broken_code, voice_prompt)
        
        # If it failed to fix it, just speak the error message
        if not fixed_code:
            return explanation 
            
        # 3. Inject the fixed code back into the IDE
        pyperclip.copy(fixed_code)
        time.sleep(0.2)
        
        pyautogui.hotkey('ctrl', 'a')
        time.sleep(0.2)
        pyautogui.hotkey('ctrl', 'v')
        
        pyperclip.copy("") 
        
        # 4. Return the explanation so the TTS engine can speak it out loud!
        return explanation
        
    except Exception as e:
        logger.error(f"Macro Error: {e}")
        return "My debugging macro failed to execute."

from PIL import ImageGrab

def solve_and_paste_at_cursor(ai_brain, voice_prompt):
    """Dynamically switches between inline-completion and full-generation based on clipboard."""
    try:
        # 1. Check the clipboard (Engine just cleared it, so it's either empty or BRAND NEW code)
        starter_code = pyperclip.paste().strip()
        
        # 2. Take the screenshot to read the problem statement
        logger.info("📸 Taking a screenshot to read the problem constraints...")
        screenshot = ImageGrab.grab()
        
        extraction_prompt = """Read the programming problem visible on this screen. 
        Extract the exact requirements, constraints, inputs, and expected outputs.
        Return ONLY the problem summary."""
        
        problem_statement = ai_brain.vision_query(screenshot, extraction_prompt)
        
        if not problem_statement or "couldn't analyze" in problem_statement.lower():
            return "I couldn't clearly read a problem statement on your screen."
            
        logger.info("🧠 Generating code solution...")
        
        # 3. DYNAMIC PROMPT ROUTING
        if starter_code:
            logger.info(f"📋 Found {len(starter_code)} characters of starter code. Using inline-completion.")
            prompt_for_coder = f"""Solve this problem: {problem_statement}
            
            User Constraints: {voice_prompt}
            
            EXISTING STARTER CODE (From Clipboard):
            {starter_code}
            
            CRITICAL ARCHITECTURE INSTRUCTIONS:
            1. The user already has the STARTER CODE in their editor. Their cursor is positioned exactly where the missing logic needs to go.
            2. You MUST output ONLY the new lines of code needed to solve the problem (the inner logic).
            3. DO NOT repeat the class definitions, method signatures, boilerplate, or imports provided in the starter code.
            4. Output ONLY the raw, functional code. No markdown formatting, no backticks, no conversational text."""
        else:
            logger.info("📋 No starter code detected. Generating full standalone solution.")
            prompt_for_coder = f"""Solve this problem: {problem_statement}
            
            User Constraints: {voice_prompt}
            
            CRITICAL ARCHITECTURE INSTRUCTIONS:
            1. Write the complete, standalone code to solve this problem.
            2. Output ONLY the raw, functional code. No markdown formatting, no backticks, no conversational text. I am pasting this directly into my IDE."""
        
        _, code_content, _ = ai_brain.generate_code(prompt_for_coder)
        
        if not code_content:
            return "I couldn't generate the code for that."

        # Aggressively strip any stray markdown
        clean_code = code_content.replace("```python", "").replace("```java", "").replace("```cpp", "").replace("```", "").strip()

        logger.info("⌨️ Typing solution to active window...")
        time.sleep(0.5)
        pyautogui.write(clean_code, interval=0.01)
        
        return "I have written the solution for you."

    except Exception as e:
        logger.error(f"Typing Error: {e}")
        return "I encountered a critical error while trying to type the code."