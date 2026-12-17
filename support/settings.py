from dataclasses import dataclass, field
from os import getenv
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Settings:
    knowledge_dir: Path = PACKAGE_DIR / "knowledge"
    ticket_db: Path = Path("data/support.sqlite3")
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = ""
    llm_api_key: str = field(default="", repr=False)

    @classmethod
    def from_env(cls):
        return cls(
            knowledge_dir=Path(getenv("SUPPORT_KNOWLEDGE_DIR", str(PACKAGE_DIR / "knowledge"))),
            ticket_db=Path(getenv("SUPPORT_TICKET_DB", "data/support.sqlite3")),
            llm_base_url=getenv("SUPPORT_LLM_BASE_URL", "https://api.openai.com/v1"),
            llm_model=getenv("SUPPORT_LLM_MODEL", ""),
            llm_api_key=getenv("SUPPORT_LLM_API_KEY", ""),
        )
