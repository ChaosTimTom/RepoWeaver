import logging
import logging.handlers
from pathlib import Path
from paths import get_logs_path

LOG_NAME = "RepoWeaver"

configured = False

def configure_logger():
    global configured
    if configured:
        return logging.getLogger(LOG_NAME)

    log_dir = get_logs_path()
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"{LOG_NAME.lower()}.log"

    logger = logging.getLogger(LOG_NAME)
    logger.setLevel(logging.INFO)

    handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8"
    )

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    handler.setFormatter(formatter)

    console = logging.StreamHandler()
    console.setFormatter(formatter)

    logger.addHandler(handler)
    logger.addHandler(console)

    configured = True
    return logger

def get_logger():
    return configure_logger()
