from pathlib import Path
import os
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
dotenv_path = BASE_DIR / '.env'

if dotenv_path.exists():
    load_dotenv(dotenv_path)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_API_URL = os.getenv("GEMINI_API_URL", "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent")

DEFAULT_OUTPUT_DIR = str(BASE_DIR / "outputs")
os.makedirs(DEFAULT_OUTPUT_DIR, exist_ok=True)
