from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "sqlite:///./career_scout.db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    tavily_api_key: str = ""
    brave_api_key: str = ""
    bing_api_key: str = ""
    max_upload_mb: int = 10
    verify_urls_during_scan: bool = True
    max_verify_urls: int = 8
    base_dir: Path = BASE_DIR

    model_config = SettingsConfigDict(env_file=str(BASE_DIR / ".env"), extra="ignore")

    @property
    def configured_search_providers(self) -> list[str]:
        providers = []
        if self.tavily_api_key.strip():
            providers.append("Tavily")
        if self.brave_api_key.strip():
            providers.append("Brave")
        if self.bing_api_key.strip():
            providers.append("Bing")
        return providers

    @property
    def search_configured(self) -> bool:
        return bool(self.configured_search_providers)

    @property
    def llm_configured(self) -> bool:
        return bool(self.openai_api_key.strip())

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
