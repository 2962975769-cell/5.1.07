import os
import json
from pathlib import Path


class Config:
    _instance = None
    _config_data = {}
    
    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_config()
        return cls._instance
    
    def _load_config(self):
        config_path = Path(__file__).parent / "config.json"
        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                self._config_data = json.load(f)
        else:
            self._config_data = self._get_default_config()
            self._save_config()
    
    def _save_config(self):
        config_path = Path(__file__).parent / "config.json"
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(self._config_data, f, ensure_ascii=False, indent=2)
    
    def _get_default_config(self):
        return {
            "user": {
                "name": "张大爷",
                "age": 75,
                "emergency_contact": {
                    "name": "儿子",
                    "phone": "13800138000"
                }
            },
            "camera": {
                "device_index": 0,
                "width": 640,
                "height": 480,
                "fps": 30
            },
            "gesture": {
                "wave_threshold": 0.7,
                "ok_threshold": 0.7,
                "detection_interval": 0.5
            },
            "fall": {
                "detection_enabled": True,
                "fall_threshold": 0.8,
                "notification_delay": 3
            },
            "medicine": {
                "reminder_enabled": True,
                "schedules": [
                    {"time": "08:00", "name": "降压药"},
                    {"time": "12:00", "name": "降糖药"},
                    {"time": "20:00", "name": "维生素"}
                ]
            },
            "speech": {
                "provider": "baidu",
                "language": "zh-CN",
                "offline_enabled": False
            },
            "baidu_api": {
                "app_id": "",
                "api_key": "",
                "secret_key": ""
            },
            "database": {
                "path": str(Path(__file__).parent.parent / "data" / "health.db")
            },
            "behavior": {
                "inactivity_threshold_minutes": 60,
                "normal_activity_hours": [6, 22]
            }
        }
    
    def get(self, key, default=None):
        keys = key.split(".")
        value = self._config_data
        try:
            for k in keys:
                value = value[k]
            return value
        except (KeyError, TypeError):
            return default
    
    def set(self, key, value):
        keys = key.split(".")
        config = self._config_data
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        config[keys[-1]] = value
        self._save_config()
