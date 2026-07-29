"""
VigilNetra Configuration Manager.
Loads settings from environment variables and .env file with sensible defaults.
"""

from typing import Optional

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict
    HAS_PYDANTIC_SETTINGS = True
except ImportError:
    from pydantic import BaseModel as BaseSettings
    SettingsConfigDict = None
    HAS_PYDANTIC_SETTINGS = False


class Settings(BaseSettings):
    # System Metadata
    PROJECT_NAME: str = "VigilNetra Automotive Black Box"
    VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    SECRET_KEY: str = "vigilnetra-default-secret-key"

    # API Server Settings
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True

    # Camera & Video Buffer
    CAMERA_INDEX: int = 0
    CAMERA_FPS: int = 15
    FRAME_WIDTH: int = 640
    FRAME_HEIGHT: int = 360
    RING_BUFFER_DURATION_SEC: int = 600

    # Sensors & Thresholds
    IMU_IMPACT_THRESHOLD_G: float = 3.5
    PANIC_BUTTON_GPIO_PIN: int = 18
    BUZZER_GPIO_PIN: int = 24

    # Hardware Serial Ports
    GPS_SERIAL_PORT: str = "/dev/ttyUSB0"
    GPS_BAUDRATE: int = 9600
    GSM_SERIAL_PORT: str = "/dev/ttyUSB1"
    GSM_BAUDRATE: int = 115200
    EMERGENCY_CONTACT_NUMBER: str = "+1234567890"

    # Database
    DATABASE_URL: str = "sqlite:///./database/vigilnetra.db"

    # Telemetry & MQTT Broker
    MQTT_ENABLED: bool = True
    MQTT_BROKER_HOST: str = "localhost"
    MQTT_BROKER_PORT: int = 1883
    MQTT_TOPIC_TELEMETRY: str = "vigilnetra/vehicle/telemetry"
    MQTT_TOPIC_ALERTS: str = "vigilnetra/vehicle/alerts"

    # Cloud Sync
    FIREBASE_ENABLED: bool = False
    FIREBASE_CREDENTIALS_PATH: str = "./config/firebase-key.json"
    FIREBASE_STORAGE_BUCKET: str = "vigilnetra-blackbox.appspot.com"

    if HAS_PYDANTIC_SETTINGS:
        model_config = SettingsConfigDict(
            env_file=".env",
            env_file_encoding="utf-8",
            extra="ignore"
        )


settings = Settings()
