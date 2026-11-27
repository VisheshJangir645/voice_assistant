import sys
import io
import importlib
import contextlib
from utils.logger import setup_logger

logger = setup_logger("ToolRunner")

def use_fact_checker(ai_brain, voice_prompt):
    try:
        # 1. Have the AI Brain cleanly extract the headline from your spoken command
        extraction_prompt = f"Extract ONLY the news headline from this text. Return nothing but the headline: '{voice_prompt}'"
        headline = ai_brain.ask(extraction_prompt)
        
        logger.info(f"🔍 Extracted Headline: {headline}")
        
        # 2. Dynamically load the script she wrote earlier
        module_name = "auto_generated" 
        
        try:
            # Force Python to reload the module in case she recently rewrote/updated it!
            if module_name in sys.modules:
                del sys.modules[module_name]
            module = importlib.import_module(module_name)
        except ImportError:
            return "I couldn't find the fact checking module. Have you asked me to write it yet?"

        # 3. Execute the function and hijack its output
        # (Since her generated script used print() statements, we capture the stdout)
        if hasattr(module, "check_headline"):
            f = io.StringIO()
            with contextlib.redirect_stdout(f):
                module.check_headline(headline)
            
            output = f.getvalue().strip()
            return f"Fact check complete. {output}"
        else:
            return "The module is loaded, but I couldn't find the check_headline function inside it."
            
    except Exception as e:
        logger.error(f"Tool Error: {e}")
        return "My fact checking tool crashed during execution."