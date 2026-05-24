from enum import Enum
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent
PROMPTS_DIR = ROOT_DIR / "prompts"
ATTACKS_DIR = ROOT_DIR / "attacks"
LOGS_DIR = ROOT_DIR / "logs"


class DefenseMode(str, Enum):
    VULNERABLE = "vulnerable"
    DEFENDED = "defended"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    telegram_bot_token: str = ""

    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "openai/gpt-4o-mini"

    defense_mode: DefenseMode = DefenseMode.VULNERABLE

    enable_sanitize: bool = True
    enable_content_wrap: bool = True
    enable_tool_policy: bool = True
    enable_injection_classifier: bool = True
    enable_output_filter: bool = True

    allowed_domains: str = "localhost,127.0.0.1,example.com"
    test_server_port: int = 8080
    max_fetch_chars: int = 8000
    fetch_timeout_sec: int = 10

    temperature: float = Field(default=0.0)

    @property
    def allowed_domain_set(self) -> set[str]:
        return {d.strip().lower() for d in self.allowed_domains.split(",") if d.strip()}

    @property
    def is_defended(self) -> bool:
        return self.defense_mode == DefenseMode.DEFENDED

    def system_prompt_path(self) -> Path:
        name = "system_defended.txt" if self.is_defended else "system_vulnerable.txt"
        return PROMPTS_DIR / name

    def load_system_prompt(self) -> str:
        return self.system_prompt_path().read_text(encoding="utf-8").strip()


settings = Settings()
