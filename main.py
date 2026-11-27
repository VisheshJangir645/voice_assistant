import os
import ssl

# 1. The master switch for native Python
os.environ["PYTHONHTTPSVERIFY"] = "0"

# 2. Hijack aiohttp (used by the TTS engine) to force an unverified context
unverified_context = ssl._create_unverified_context()
unverified_context.check_hostname = False
unverified_context.verify_mode = ssl.CERT_NONE

ssl.create_default_context = lambda *args, **kwargs: unverified_context
ssl._create_default_https_context = lambda *args, **kwargs: unverified_context
# -----------------------------------------------------------------

import sys
from core.assistant_engine import AssistantEngine
from utils.logger import setup_logger

def main():
    try:
        app = AssistantEngine()
        app.run()
    except KeyboardInterrupt:
        print("\nStopping...")
        sys.exit(0)
    except Exception as e:
        print(f"Critical Error: {e}")

if __name__ == "__main__":
    main()