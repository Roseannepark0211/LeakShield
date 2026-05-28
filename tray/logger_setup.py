"""Logging configuration for LeakShield."""

import logging
from pathlib import Path


def setup_logger(config: dict) -> logging.Logger:
    """Configure logging to file and console."""
    log_dir = Path(__file__).parent.parent / config.get("log_dir", "logs")
    log_dir.mkdir(exist_ok=True)
    log_file = log_dir / config.get("log_file", "leakshield.log")

    logger = logging.getLogger("leakshield")
    logger.setLevel(logging.DEBUG)

    # Clear existing handlers to prevent accumulation
    logger.handlers.clear()

    # File handler
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(
        "[%(asctime)s] [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))

    # Console handler
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(logging.Formatter(
        "[%(levelname)s] %(message)s",
    ))

    logger.addHandler(fh)
    logger.addHandler(ch)
    return logger


def log_detection_result(logger: logging.Logger, result: dict) -> None:
    """Log a detection result in the standard format."""
    level = result.get("status", "unknown")
    proxy_ip = result.get("proxy_ip", "N/A")
    direct_ip = result.get("direct_ip", "N/A")
    reason = result.get("reason", "")

    log_level = {
        "safe": logging.INFO,
        "warning": logging.WARNING,
        "danger": logging.ERROR,
    }.get(level, logging.INFO)

    logger.log(
        log_level,
        f"代理IP={proxy_ip} 直连IP={direct_ip} "
        f"状态={level} 原因={reason}",
    )
