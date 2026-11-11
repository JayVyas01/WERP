from werp_shared.config import SharedSettings


class AIServiceSettings(SharedSettings):
    gemini_api_key: str
    gemini_model: str = "gemini-3.5-flash"
    gemini_max_tokens: int = 2048
    templates_enabled: bool = False
    training_data_logging: bool = True
    port: int = 8001
    log_level: str = "INFO"


settings = AIServiceSettings()
