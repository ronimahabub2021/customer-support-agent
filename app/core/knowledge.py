from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
KNOWLEDGE_FILE = BASE_DIR / "knowledge" / "business.md"


@lru_cache(maxsize=1)
def load_business_knowledge() -> str:
    """Load ShopBD business knowledge from Markdown file."""

    if not KNOWLEDGE_FILE.exists():
        raise FileNotFoundError(f"Business knowledge file not found: {KNOWLEDGE_FILE}")

    content = KNOWLEDGE_FILE.read_text(encoding="utf-8").strip()

    if not content:
        raise ValueError("Business knowledge file is empty.")

    return content
