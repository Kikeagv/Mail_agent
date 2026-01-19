import json
import os
from pathlib import Path
from typing import Optional
from pydantic import BaseModel

class ConfigModel(BaseModel):
    fastmail_token: str
    jmap_url: str = "https://api.fastmail.com/jmap/session"
    openai_base_url: str = "https://api.openai.com/v1"
    openai_api_key: str
    model_name: str = "gpt-4o"

class ConfigManager:
    def __init__(self, config_path: Optional[str] = None):
        if config_path:
            self.config_path = Path(config_path)
        else:
            self.config_path = Path.home() / ".config" / "mail-agent" / "config.json"

        self.config: Optional[ConfigModel] = None

    def load_config(self) -> bool:
        """Loads config from disk. Returns True if successful, False if file not found or invalid."""
        if not self.config_path.exists():
            return False

        try:
            with open(self.config_path, "r") as f:
                data = json.load(f)
            self.config = ConfigModel(**data)
            return True
        except (json.JSONDecodeError, ValueError) as e:
            print(f"Error loading config: {e}")
            return False

    def save_config(self, config_data: ConfigModel):
        """Saves config to disk."""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_path, "w") as f:
            f.write(config_data.model_dump_json(indent=4))
        self.config = config_data

    def get_config(self) -> Optional[ConfigModel]:
        if not self.config:
            self.load_config()
        return self.config
