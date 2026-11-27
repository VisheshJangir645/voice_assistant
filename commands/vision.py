import mss
from PIL import Image
from utils.logger import setup_logger

logger = setup_logger("Vision")

def analyze_screen(ai_brain, voice_prompt):
    try:
        logger.info("📸 Capturing lightning-fast screenshot...")
        with mss.mss() as sct:
            # Grab the primary monitor instantly
            monitor = sct.monitors[1]
            sct_img = sct.grab(monitor)
            
            # Convert raw bytes directly to a PIL Image
            img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
            
        # Shrink to HD (720p equivalent) to make the upload instant
        img.thumbnail((1280, 720))
        
        logger.info(f"📤 Sending optimized image to AI Brain ({img.size})...")
        response = ai_brain.vision_query(img, voice_prompt)
        
        logger.info("✅ Vision response received.")
        return response
        
    except Exception as e:
        logger.error(f"Screenshot Error: {e}")
        return "I had trouble capturing your screen."