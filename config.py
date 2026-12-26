# config.py - ORIGINAL (No Diarization)
import os
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables
load_dotenv()

class Config:
    """Configuration class for the SOAP Note Assistant with Grok"""
    
    # xAI/Grok Configuration
    XAI_API_KEY = os.getenv("XAI_API_KEY")
    if not XAI_API_KEY:
        raise ValueError("XAI_API_KEY not found in environment variables")
    
    # Model Configuration
    WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "base")
    GROK_MODEL = os.getenv("GROK_MODEL", "openai/gpt-oss-120b")
    
    # Grok API endpoint
    GROK_API_BASE = "https://api.groq.com/openai/v1"
    
    # Consultation Settings
    CONSULTATION_DURATION_LIMIT = int(os.getenv("CONSULTATION_DURATION_LIMIT", 90))
    LANGUAGE = os.getenv("LANGUAGE", "en")
    
    # Output Settings
    OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "soap_notes_output"))
    
    # Temperature for AI generation
    TEMPERATURE = float(os.getenv("TEMPERATURE", 0.3))
    MAX_TOKENS = int(os.getenv("MAX_TOKENS", 2000))
    
    # Create output directory if it doesn't exist
    OUTPUT_DIR.mkdir(exist_ok=True)
    
    @classmethod
    def validate(cls):
        """Validate configuration"""
        if not cls.XAI_API_KEY:
            raise ValueError("xAI API key is required")
        return True

# Test configuration
if __name__ == "__main__":
    print("✅ Configuration loaded successfully!")
    print(f"Output Directory: {Config.OUTPUT_DIR}")
    print(f"Whisper Model: {Config.WHISPER_MODEL_SIZE}")
    print(f"Grok Model: {Config.GROK_MODEL}")
    print(f"API Base: {Config.GROK_API_BASE}")