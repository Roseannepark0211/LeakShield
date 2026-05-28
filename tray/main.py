"""Main system tray application for LeakShield."""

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


class LeakShieldApp:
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
            "LeakShield",
            self._icons["gray"],
            "LeakShield - 初始化中...",
            menu=self._build_menu(),
        )

    def _show_message(self, title: str, message: str):
        """Show a message box in a separate thread (non-blocking)."""
        import ctypes
        threading.Thread(
            target=lambda: ctypes.windll.user32.MessageBoxW(0, message, title, 0x40),
            daemon=True
        ).start()

    def _build_menu(self) -> pystray.Menu:
        """Build the tray context menu."""
        return pystray.Menu(
            pystray.MenuItem("立即检测", self._action_check_now),
            pystray.MenuItem("查看详情", self._action_show_details),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "持续监控" + (" [开]" if self._monitoring else " [关]"),
                self._action_toggle_monitoring,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Kill Switch", pystray.Menu(
                pystray.MenuItem(
                    "启用" + (" ✓" if self.protector.is_kill_switch_active else ""),
                    self._action_kill_switch_on,
                ),
                pystray.MenuItem(
                    "解除" + (" ✓" if not self.protector.is_kill_switch_active else ""),
                    self._action_kill_switch_off,
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("紧急断网", self._action_emergency_disconnect),
                pystray.MenuItem("恢复网络", self._action_emergency_reconnect),
            )),
            pystray.MenuItem(
                "代理链" + (" [开]" if self.proxy_chain.is_running else " [关]"),
                self._action_chain_toggle,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("打开检测页面", self._action_open_web),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("退出", self._action_quit),
        )

    def _refresh_menu(self):
        """Force refresh the tray menu."""
        try:
            self._icon.menu = self._build_menu()
            self._icon.update_menu()
        except Exception:
            pass

    def run(self):
        """Start the application."""
        self.logger.info("LeakShield started")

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
        self._icon.title = f"LeakShield - {result['reason'][:50]}"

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
            self._show_message("查看详情", "暂无检测数据，请先运行检测")
            return
        r = self._last_result
        details = (
            f"代理IP: {r['proxy_ip'] or 'N/A'}\n"
            f"直连IP: {r['direct_ip'] or 'N/A'}\n"
            f"状态: {r['status']}\n"
            f"原因: {r['reason']}"
        )
        self.logger.info(f"Details: {details}")
        self._show_message("检测详情", details)

    def _action_toggle_monitoring(self, icon, item):
        self._monitoring = not self._monitoring
        self.logger.info(f"Monitoring: {'ON' if self._monitoring else 'OFF'}")
        self._refresh_menu()

    def _action_kill_switch_on(self, icon, item):
        ok = self.protector.manual_kill_switch_on()
        self.logger.info(f"Kill Switch manual ON: {'OK' if ok else 'FAILED'}")
        self._show_message("Kill Switch", "已启用" if ok else "启用失败")
        self._refresh_menu()

    def _action_kill_switch_off(self, icon, item):
        ok = self.protector.manual_kill_switch_off()
        self.logger.info(f"Kill Switch manual OFF: {'OK' if ok else 'FAILED'}")
        self._show_message("Kill Switch", "已解除" if ok else "解除失败")
        self._refresh_menu()

    def _action_emergency_disconnect(self, icon, item):
        ok = self.protector.emergency_disconnect()
        self.logger.warning(f"Emergency disconnect: {'OK' if ok else 'FAILED'}")
        self._show_message("紧急断网", "网络已断开" if ok else "操作失败")

    def _action_emergency_reconnect(self, icon, item):
        ok = self.protector.emergency_reconnect()
        self.logger.info(f"Emergency reconnect: {'OK' if ok else 'FAILED'}")
        self._show_message("恢复网络", "网络已恢复" if ok else "操作失败")

    def _action_chain_toggle(self, icon, item):
        if self.proxy_chain.is_running:
            self.proxy_chain.stop()
            self.logger.info("Proxy chain stopped")
            self._show_message("代理链", "已关闭")
        else:
            self.proxy_chain.start()
            self.logger.info("Proxy chain started")
            self._show_message("代理链", "已开启，监听 127.0.0.1:18080")
        self._refresh_menu()

    def _action_open_web(self, icon, item):
        web_path = Path(__file__).parent.parent / "web" / "index.html"
        import subprocess
        subprocess.Popen(["cmd", "/c", "start", str(web_path)], shell=True)
        self.logger.info("Opened web detection page")

    def _action_quit(self, icon, item):
        self.logger.info("LeakShield shutting down")
        if self.protector.is_kill_switch_active:
            self.logger.warning("Kill Switch still active on exit!")
        icon.stop()


def main():
    app = LeakShieldApp()
    app.run()


if __name__ == "__main__":
    main()
