import json
import os
from config import Config
from utils.logger import setup_logger

logger = setup_logger("Memory")

# The permanent brain file will be saved right next to your main.py
MEMORY_FILE = Config.MEMORY_PATH

def save_fact(fact):
    """Saves a new fact to the permanent JSON database."""
    memories = get_all_facts()
    if fact in memories:
        return "I already remember that."
    memories.append(fact)
    
    try:
        with open(MEMORY_FILE, "w") as f:
            json.dump(memories, f, indent=4)
        logger.info(f"💾 Saved new memory: {fact}")
        return "I will remember that."
    except Exception as e:
        logger.error(f"Memory Save Error: {e}")
        return "I had trouble saving that to my memory banks."

def get_all_facts():
    # 1. Check if the file exists AND if it has actual data inside it (> 0 bytes)
    if not os.path.exists(MEMORY_FILE) or os.stat(MEMORY_FILE).st_size == 0:
        return []
        
    try:
        with open(MEMORY_FILE, "r") as f:
            return json.load(f)
    except json.JSONDecodeError:
        # 2. Catch corrupted/bad JSON so it doesn't crash the engine
        logger.warning("Memory file is corrupted or improperly formatted. Starting fresh.")
        return []
    except Exception as e:
        logger.error(f"Memory Read Error: {e}")
        return []