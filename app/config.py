from dotenv import load_dotenv
import os

load_dotenv()

class settings:
  GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
  GROQ_API_KEY = os.getenv("GROQ_API_KEY")

Settings = settings()