import json
import os
import shutil
import subprocess
import sys
import time
from typing import Dict

import requests
from tenacity import retry, stop_after_attempt, wait_fixed

from logger import get_logger
from paths import (
    ensure_paths,
    get_config_path,
    get_first_run_marker,
)

LOG = get_logger()

REQUIRED_MODELS = ["qwen2.5-coder:14b", "nomic-embed-text"]
OLLAMA_API = "http://127.0.0.1:11434"


def ensure_config_defaults() -> Dict[str, str]:
    """Create a config file if missing and return the loaded config."""
    config_path = get_config_path()
    default_config = {
        "port": 19191,
        "models": {
            "chat": REQUIRED_MODELS[0],
            "embedding": REQUIRED_MODELS[1],
        },
        "feature_flags": {
            "graph": True,
            "wizard": True,
        },
    }

    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except json.JSONDecodeError:
            LOG.warning("Invalid config.json detected; rewriting with defaults.")

    config_path.parent.mkdir(parents=True, exist_ok=True)
    with open(config_path, "w", encoding="utf-8") as fh:
        json.dump(default_config, fh, indent=2)

    return default_config


def write_first_run_marker():
    marker = get_first_run_marker()
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("done", encoding="utf-8")


def first_run_completed() -> bool:
    return get_first_run_marker().exists()


def ollama_in_path() -> bool:
    return shutil.which("ollama") is not None


def check_ollama_running() -> bool:
    try:
        response = requests.get(f"{OLLAMA_API}/api/tags", timeout=2)
        return response.status_code == 200
    except requests.RequestException:
        return False


@retry(stop=stop_after_attempt(5), wait=wait_fixed(2))
def wait_for_ollama():
    if not check_ollama_running():
        raise RuntimeError("Ollama not reachable yet")


def start_ollama_service() -> bool:
    if check_ollama_running():
        LOG.info("Ollama already running.")
        return True

    if not ollama_in_path():
        LOG.error("Ollama executable not found in PATH.")
        return False

    LOG.info("Attempting to launch ollama serve...")

    creationflags = 0
    if os.name == "nt":
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS

    try:
        subprocess.Popen(
            ["ollama", "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
        )
        wait_for_ollama()
        LOG.info("Ollama service is running.")
        return True
    except Exception as exc:  # broad on purpose to log unexpected issues
        LOG.error("Failed to start Ollama: %s", exc)
        return False


def list_models() -> Dict[str, dict]:
    try:
        response = requests.get(f"{OLLAMA_API}/api/tags", timeout=5)
        response.raise_for_status()
        data = response.json()
        models = {item.get("name"): item for item in data.get("models", [])}
        return models
    except requests.RequestException:
        return {}


def pull_model(model: str) -> bool:
    LOG.info("Pulling model %s", model)
    try:
        process = subprocess.Popen(
            ["ollama", "pull", model],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if not process.stdout:
            return False

        for line in process.stdout:
            LOG.info("OLLAMA | %s", line.strip())

        return process.wait() == 0
    except Exception as exc:
        LOG.error("Failed to pull %s: %s", model, exc)
        return False


def ensure_models() -> Dict[str, bool]:
    results: Dict[str, bool] = {}
    if not check_ollama_running():
        LOG.warning("Ollama not running; skipping model check.")
        return {model: False for model in REQUIRED_MODELS}

    existing = list_models()
    for model in REQUIRED_MODELS:
        if model in existing:
            results[model] = True
            continue
        LOG.info("Model %s missing; attempting pull.", model)
        results[model] = pull_model(model)

    return results


def run_bootstrap(force: bool = False) -> Dict[str, object]:
    ensure_paths()
    config = ensure_config_defaults()

    status = {
        "force": force,
        "ollama_in_path": ollama_in_path(),
        "ollama_running": check_ollama_running(),
        "models": {},
        "first_run": not first_run_completed(),
        "config": config,
    }

    if (status["first_run"] or force) and status["ollama_in_path"]:
        started = start_ollama_service()
        status["ollama_running"] = started or check_ollama_running()

    if status["ollama_running"]:
        status["models"] = ensure_models()
    else:
        status["models"] = {model: False for model in REQUIRED_MODELS}

    if status["ollama_running"] and all(status["models"].values()):
        write_first_run_marker()
        status["first_run"] = False

    return status


if __name__ == "__main__":
    force_flag = "--force" in sys.argv
    result = run_bootstrap(force=force_flag)
    print(json.dumps(result, indent=2))
