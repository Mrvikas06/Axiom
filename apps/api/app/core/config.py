from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://veritas:veritas_secret@localhost:5432/veritas"
    sync_database_url: str = "postgresql+psycopg2://veritas:veritas_secret@localhost:5432/veritas"
    redis_url: str = "redis://localhost:6379/0"

    anthropic_api_key: str = ""
    openai_api_key: str = ""
    tavily_api_key: str = ""
    exa_api_key: str = ""
    serper_api_key: str = ""
    jina_api_key: str = ""

    veritas_demo_mode: bool = True
    veritas_default_depth: str = "standard"
    veritas_max_critic_rounds: int = 2
    veritas_default_budget_tokens: int = 120000
    embedding_dim: int = 384


settings = Settings()
