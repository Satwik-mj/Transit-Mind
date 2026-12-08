from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    environment: str = "development"
    api_key: str | None = None
    database_url: str = "postgresql+psycopg://transitmind:transitmind@localhost:5432/transitmind"
    redis_url: str = "redis://localhost:6379/0"
    crowd_low_max: float = 0.60
    crowd_medium_max: float = 0.85
    crowd_high_max: float = 1.00
    persistence_enabled: bool = False
    timestamp_skew_seconds: int = 300
    history_path: str = "simulator/data/history.csv"
    forecast_blend_live: float = 0.30
    api_port: int = 8000
    mdns_enabled: bool = True
    mdns_service_type: str = "_transitmind._tcp.local."
    mdns_service_name: str = "TransitMind API"
    allow_over_capacity: bool = True
    high_alert_ratio: float = 0.90
    admin_username: str = "TransitMindAdmin"
    admin_password: str = "Admin"
    auto_seed_demo: bool = False

settings = Settings()
