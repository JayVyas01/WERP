from werp_shared.config import SharedSettings


class AIServiceSettings(SharedSettings):
    gemini_api_key: str
    gemini_model: str = "gemini-3.5-flash"
    # Tried in order when a model is overloaded, too slow or out of quota.
    gemini_fallback_models: str = "gemini-2.5-flash,gemini-3.6-flash"
    gemini_max_tokens: int = 2048
    templates_enabled: bool = False
    training_data_logging: bool = True
    port: int = 8001
    log_level: str = "INFO"


settings = AIServiceSettings()
