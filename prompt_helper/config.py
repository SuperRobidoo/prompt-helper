import os

from dotenv import load_dotenv

load_dotenv()

GITHUB_TOKEN: str = os.environ.get("GITHUB_TOKEN", "")
COPILOT_MODEL: str = os.environ.get("COPILOT_MODEL", "gpt-4.1")
COPILOT_BASE_URL: str = os.environ.get(
    "COPILOT_BASE_URL", "https://models.inference.ai.azure.com"
)
