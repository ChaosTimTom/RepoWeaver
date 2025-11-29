import os
import sys
import platform
from pathlib import Path

APP_NAME = "RepoWeaver"

def get_app_data_path() -> Path:
    system = platform.system()
    if system == "Windows":
        base_path = os.environ.get("LOCALAPPDATA")
        if not base_path:
            base_path = os.path.expanduser("~\\AppData\\Local")
        path = Path(base_path) / APP_NAME
    elif system == "Darwin":
        path = Path.home() / "Library" / "Application Support" / APP_NAME
    else: # Linux/Unix
        path = Path.home() / ".local" / "share" / APP_NAME
    
    return path

def get_chroma_path() -> Path:
    return get_app_data_path() / "chroma"

def get_logs_path() -> Path:
    return get_app_data_path() / "logs"

def get_config_path() -> Path:
    return get_app_data_path() / "config.json"

def get_first_run_marker() -> Path:
    return get_app_data_path() / "first_run_done"

def ensure_paths():
    get_app_data_path().mkdir(parents=True, exist_ok=True)
    get_chroma_path().mkdir(parents=True, exist_ok=True)
    get_logs_path().mkdir(parents=True, exist_ok=True)
