import os
import requests
import json
from loguru import logger

def test_kokoro():
    url = "http://localhost:8880/v1/models"
    try:
        response = requests.get(url, timeout=5)
        logger.info(f"Kokoro-TTS: SUCCESS (Status: {response.status_code})")
        logger.debug(f"Models: {response.json()}")
        return True
    except Exception as e:
        logger.error(f"Kokoro-TTS: FAILED to connect to {url}. Error: {e}")
        return False

def test_whisper():
    url = "http://localhost:9000/v1/models"
    try:
        response = requests.get(url, timeout=5)
        logger.info(f"Faster-Whisper: SUCCESS (Status: {response.status_code})")
        logger.debug(f"Models: {response.json()}")
        return True
    except Exception as e:
        logger.error(f"Faster-Whisper: FAILED to connect to {url}. Error: {e}")
        return False

def test_lm_studio():
    # Test configured URL, fallback to localhost
    lm_url = os.getenv("LM_STUDIO_URL", "http://localhost:1234/v1")
    url = f"{lm_url}/models"
    try:
        response = requests.get(url, timeout=5)
        logger.info(f"LM Studio ({url}): SUCCESS (Status: {response.status_code})")
        logger.debug(f"Models: {response.json()}")
        return True
    except Exception as e:
        logger.error(f"LM Studio ({url}): FAILED. Error: {e}")
        return False

def test_comfyui():
    url = "http://localhost:8188/system_info"
    try:
        response = requests.get(url, timeout=5)
        logger.info(f"ComfyUI: SUCCESS (Status: {response.status_code})")
        return True
    except Exception as e:
        # Fallback to checking root page
        try:
            response = requests.get("http://localhost:8188/", timeout=5)
            logger.info(f"ComfyUI: SUCCESS on root (Status: {response.status_code})")
            return True
        except Exception as e2:
            logger.error(f"ComfyUI: FAILED to connect to {url}. Error: {e2}")
            return False

if __name__ == "__main__":
    logger.info("Starting connection tests for local services...")
    
    k = test_kokoro()
    w = test_whisper()
    lm = test_lm_studio()
    c = test_comfyui()
    
    logger.info("--- Test Results Summary ---")
    logger.info(f"Kokoro-TTS (8880): {'ACTIVE' if k else 'INACTIVE'}")
    logger.info(f"Faster-Whisper (9000): {'ACTIVE' if w else 'INACTIVE'}")
    logger.info(f"LM Studio (1234): {'ACTIVE' if lm else 'INACTIVE'}")
    logger.info(f"ComfyUI (8188): {'ACTIVE' if c else 'INACTIVE'}")
