"""Main system tray application for IP_cover."""

import asyncio
import logging
import threading
import time
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

from tray.config import load_config, save_config
from tray.detector import IPDetector, LeakStatus
from tray.logger_setup import setup_logger, log_detection_result
from tray.notifier import notify_leak, notify_warning
from tray.protector import Protector
from tray.proxy_chain import ProxyChainServer
from tray import firewall


def create_icon_image(color: str) -> Image.Image:
    """Create a simple colored circle icon."""
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    color_map = {
        "green": (0, 180, 0),
        "yellow": (220, 180, 0),
        "red": (220, 0, 0),
        "gray": (128, 128, 128),
    }
    rgb = color_map.get(color, (128, 128, 128))
    draw.ellipse([4, 4, 60, 60], fill=rgb)
    return img


class IPCoverApp:
    def __init__(self):
        self.config = load_config()
        self.logger = setup_logger(self.config)
        self.detector = IPDetector(self.config)
        self.protector = Protector(self.config, self.detector)
        self.proxy_chain = ProxyChainServer(self.config)

        self._last_result = None
        self._monitoring = True
        self._monitor_thread = None

        # Icons
        self._icons = {
            "green": create_icon_image("green"),
            "yellow": create_icon_image("yellow"),
            "red": create_icon_image("red"),
            "gray": create_icon_image("gray"),
        }

        self._icon = pystray.Icon(
            "IP_cover",
            self._icons["gray"],
            "IP_cover - 初始化中...",
            menu=self._build_menu(),
        )

    def _build_menu(self) -> pystray.Menu:
        """Build the tray context menu."""
        chain_status = "开启" if self.proxy_chain.is_running else "关闭"
        ks_status = "已启用" if self.protector.is_kill_switch_active else "未启用"

        return pystray.Menu(
            pystray.MenuItem("立即检测", self._action_check_now),
            pystray.MenuItem("查看详情", self._action_show_details, enabled=lambda _: self._last_result is not None),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "持续监控",
                self._action_toggle_monitoring,
                checked=lambda _: self._monitoring,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(f"Kill Switch ({ks_status})", pystray.Menu(
                pystray.MenuItem("手动启用", self._action_kill_switch_on),
                pystray.MenuItem("手动解除", self._action_kill_switch_off),
                pystray.MenuItem("紧急断网", self._action_emergency_disconnect),
                pystray.MenuItem("恢复网络", self._action_emergency_reconnect),
            )),
            pystray.MenuItem(f"代理链 ({chain_status})", pystray.Menu(
                pystray.MenuItem(
                    "启用/关闭",
                    self._action_chain_toggle,
                    checked=lambda _: self.proxy_chain.is_running,
                ),
            )),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("打开检测页面", self._action_open_web),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("退出", self._action_quit),
        )

    def run(self):
        """Start the application."""
        self.logger.info("IP_cover started")

        # Start monitoring thread
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()

        # Run tray icon (blocks)
        self._icon.run()

    def _monitor_loop(self):
        """Background monitoring loop."""
        while True:
            if self._monitoring:
                try:
                    self._run_detection()
                except Exception as e:
                    self.logger.error(f"Detection error: {e}")
            time.sleep(self.config.get("check_interval", 30))

    def _run_detection(self):
        """Run a single detection cycle."""
        result = self.detector.detect_leak()
        self._last_result = result
        log_detection_result(self.logger, result)

        # Update icon
        icon_color = {
            LeakStatus.SAFE: "green",
            LeakStatus.WARNING: "yellow",
            LeakStatus.DANGER: "red",
        }.get(result["status"], "gray")

        self._icon.icon = self._icons[icon_color]
        self._icon.title = f"IP_cover - {result['reason'][:50]}"

        # Run protection
        protection = self.protector.check_and_protect(result)
        for action in protection["actions"]:
            self.logger.info(f"Protection action: {action}")

        # Notify
        if result["status"] == LeakStatus.DANGER:
            notify_leak(result["proxy_ip"], result["direct_ip"], result["reason"])
        elif result["status"] == LeakStatus.WARNING:
            notify_warning(result["reason"])

    # --- Menu Actions ---

    def _action_check_now(self, icon, item):
        threading.Thread(target=self._run_detection, daemon=True).start()

    def _action_show_details(self, icon, item):
        if not self._last_result:
            return
        r = self._last_result
        details = (
            f"代理IP: {r['proxy_ip'] or 'N/A'}\n"
            f"直连IP: {r['direct_ip'] or 'N/A'}\n"
            f"状态: {r['status']}\n"
            f"原因: {r['reason']}"
        )
        self.logger.info(f"Details: {details}")
        notify_warning(details)

    def _action_toggle_monitoring(self, icon, item):
        self._monitoring = not self._monitoring
        self.logger.info(f"Monitoring: {'ON' if self._monitoring else 'OFF'}")
        self._icon.menu = self._build_menu()

    def _action_kill_switch_on(self, icon, item):
        ok = self.protector.manual_kill_switch_on()
        self.logger.info(f"Kill Switch manual ON: {'OK' if ok else 'FAILED'}")
        self._icon.menu = self._build_menu()

    def _action_kill_switch_off(self, icon, item):
        ok = self.protector.manual_kill_switch_off()
        self.logger.info(f"Kill Switch manual OFF: {'OK' if ok else 'FAILED'}")
        self._icon.menu = self._build_menu()

    def _action_emergency_disconnect(self, icon, item):
        ok = self.protector.emergency_disconnect()
        self.logger.warning(f"Emergency disconnect: {'OK' if ok else 'FAILED'}")

    def _action_emergency_reconnect(self, icon, item):
        ok = self.protector.emergency_reconnect()
        self.logger.info(f"Emergency reconnect: {'OK' if ok else 'FAILED'}")

    def _action_chain_toggle(self, icon, item):
        if self.proxy_chain.is_running:
            async def _stop():
                await self.proxy_chain.stop()
            threading.Thread(target=lambda: asyncio.run(_stop()), daemon=True).start()
            self.logger.info("Proxy chain stopping...")
        else:
            async def _start():
                await self.proxy_chain.start()
            threading.Thread(target=lambda: asyncio.run(_start()), daemon=True).start()
            self.logger.info("Proxy chain starting...")
        # Rebuild menu to update checkmark
        self._icon.menu = self._build_menu()

    def _action_open_web(self, icon, item):
        web_path = Path(__file__).parent.parent / "web" / "index.html"
        import subprocess
        subprocess.Popen(["cmd", "/c", "start", str(web_path)], shell=True)
        self.logger.info("Opened web detection page")

    def _action_quit(self, icon, item):
        self.logger.info("IP_cover shutting down")
        if self.protector.is_kill_switch_active:
            self.logger.warning("Kill Switch still active on exit!")
        icon.stop()


def main():
    app = IPCoverApp()
    app.run()


if __name__ == "__main__":
    main()
