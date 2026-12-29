from werp_shared.config import SharedSettings


class BackendSettings(SharedSettings):
    whatsapp_verify_token: str = "test-token"
    whatsapp_access_token: str = "test-access"
    whatsapp_phone_number_id: str = "test-phone-id"
    whatsapp_webhook_secret: str = "test-secret"
    ai_service_url: str = "http://localhost:8001"
    # Covers Gemini failing over across up to three models (45s each).
    ai_extract_timeout: float = 150.0
    ai_classify_timeout: float = 10.0
    ai_query_timeout: float = 15.0
    dev_endpoints_enabled: bool = False
    port: int = 8000
    log_level: str = "INFO"


settings = BackendSettings()
