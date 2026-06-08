from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    server_host: str = "0.0.0.0"
    server_port: int = 8000
    debug: bool = False
    log_level: str = "INFO"
