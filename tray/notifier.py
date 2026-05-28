"""Notification and alert module for Windows."""

import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Try to import win10toast, fallback to print if not available
try:
    from win10toast import ToastNotifier
    _toaster = ToastNotifier()
    HAS_TOAST = True
except ImportError:
    HAS_TOAST = False
    logger.warning("win10toast not available, using console fallback")


def notify(title: str, message: str, level: str = "info") -> None:
    """Show a Windows notification."""
    icon_map = {
        "safe": None,
        "warning": None,
        "danger": None,
    }

    if HAS_TOAST:
        try:
            _toaster.show_toast(
                title,
                message,
                duration=5,
                threaded=True,
            )
        except Exception as e:
            logger.error(f"Toast notification failed: {e}")
            print(f"[{level.upper()}] {title}: {message}")
    else:
        print(f"[{level.upper()}] {title}: {message}")


def notify_leak(proxy_ip: Optional[str], direct_ip: Optional[str], reason: str) -> None:
    """Send a leak detection notification."""
    title = "IP_cover - 检测到IP泄漏！"
    message = f"{reason}\n代理IP: {proxy_ip or 'N/A'}\n直连IP: {direct_ip or 'N/A'}"
    notify(title, message, level="danger")


def notify_warning(reason: str) -> None:
    """Send a warning notification."""
    title = "IP_cover - 警告"
    notify(title, reason, level="warning")


def notify_safe() -> None:
    """No notification for safe status (avoid spam)."""
    pass
