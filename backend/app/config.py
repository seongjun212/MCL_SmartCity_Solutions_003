from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://mcl:<LOCAL_DEVELOPMENT_PASSWORD>@localhost:5432/mcl_drone"
    app_env: str = "local"
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    delayed_seconds: int = 5
    stale_seconds: int = 15
    overlap_horizontal_m: float = 80
    overlap_vertical_m: float = 20
    overlap_time_window_seconds: int = 30
    normal_volume_buffer_m: float = 0
    contingency_volume_buffer_m: float = 25
    default_corridor_width_m: float = 30
    rule_version: str = "poc-rules-2026-07-31"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def origins(self) -> list[str]:
        return [v.strip() for v in self.allowed_origins.split(",") if v.strip()]


settings = Settings()
