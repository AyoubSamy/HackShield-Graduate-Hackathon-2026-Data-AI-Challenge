from app.core.config import Settings


def test_settings_defaults_and_validation() -> None:
    settings = Settings()
    assert settings.vision_service_url == "http://vision-service:8001"
    assert settings.http_timeout == 10

    configured = Settings(vision_service_url="http://vision:8001", http_timeout=2.5)
    assert configured.vision_service_url == "http://vision:8001"
    assert configured.http_timeout == 2.5
