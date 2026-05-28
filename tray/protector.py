"""Protection layer: Kill Switch, DNS enforcement, IP whitelist, HTTPS check."""

import logging
import socket
from typing import Optional

from tray.detector import IPDetector, LeakStatus
from tray import firewall
from tray.config import save_config

logger = logging.getLogger(__name__)


class Protector:
    def __init__(self, config: dict, detector: IPDetector):
        self.config = config
        self.detector = detector
        self._kill_switch_active = False
        self._known_proxy_ips: set[str] = set()
        self._dns_enforced = False

    @property
    def is_kill_switch_active(self) -> bool:
        return self._kill_switch_active

    # --- Kill Switch ---

    def check_and_protect(self, detection_result: dict) -> dict:
        """Check detection result and take protective action if needed."""
        actions_taken = []
        status = detection_result.get("status", LeakStatus.SAFE)

        if status == LeakStatus.DANGER:
            if not self._kill_switch_active:
                ok = firewall.enable_kill_switch(
                    self.config.get("proxy_process_name", "SakuraCat.exe")
                )
                if ok:
                    self._kill_switch_active = True
                    actions_taken.append("Kill Switch 已启用")
                else:
                    actions_taken.append("Kill Switch 启用失败！")
        elif status == LeakStatus.SAFE and self._kill_switch_active:
            ok = firewall.disable_kill_switch()
            if ok:
                self._kill_switch_active = False
                actions_taken.append("Kill Switch 已解除")
            else:
                actions_taken.append("Kill Switch 解除失败！")

        return {
            "kill_switch_active": self._kill_switch_active,
            "actions": actions_taken,
        }

    def manual_kill_switch_on(self) -> bool:
        """Manually enable kill switch."""
        ok = firewall.enable_kill_switch(
            self.config.get("proxy_process_name", "SakuraCat.exe")
        )
        if ok:
            self._kill_switch_active = True
        return ok

    def manual_kill_switch_off(self) -> bool:
        """Manually disable kill switch."""
        ok = firewall.disable_kill_switch()
        if ok:
            self._kill_switch_active = False
        return ok

    def emergency_disconnect(self) -> bool:
        """Emergency: disable network interface entirely."""
        interface = self.config.get("network_interface", "以太网")
        return firewall.disable_network_interface(interface)

    def emergency_reconnect(self) -> bool:
        """Re-enable network interface after emergency disconnect."""
        interface = self.config.get("network_interface", "以太网")
        return firewall.enable_network_interface(interface)

    # --- IP Whitelist ---

    def add_to_whitelist(self, ip: str) -> None:
        """Add an IP to the whitelist."""
        wl = self.config.get("ip_whitelist", [])
        if ip not in wl:
            wl.append(ip)
            self.config["ip_whitelist"] = wl
            save_config(self.config)
            logger.info(f"Added {ip} to whitelist")

    def remove_from_whitelist(self, ip: str) -> None:
        """Remove an IP from the whitelist."""
        wl = self.config.get("ip_whitelist", [])
        if ip in wl:
            wl.remove(ip)
            self.config["ip_whitelist"] = wl
            save_config(self.config)
            logger.info(f"Removed {ip} from whitelist")

    def get_whitelist(self) -> list[str]:
        """Get current whitelist."""
        return self.config.get("ip_whitelist", []).copy()

    # --- DNS Enforcement ---

    def check_dns_settings(self) -> dict:
        """Check if system DNS is pointing to proxy (127.0.0.1)."""
        try:
            system_dns = self._get_system_dns()
            result = {
                "system_dns": system_dns,
                "points_to_proxy": system_dns in ("127.0.0.1", "::1"),
                "dns_leak_detected": False,
                "resolved_ip": None,
            }

            test_domain = self.config.get("dns_check_domain", "google.com")
            try:
                resolved = socket.gethostbyname(test_domain)
                result["resolved_ip"] = resolved
                result["dns_leak_detected"] = self._is_domestic_ip(resolved)
            except socket.gaierror:
                pass

            return result
        except Exception as e:
            logger.error(f"DNS check failed: {e}")
            return {
                "system_dns": None,
                "points_to_proxy": False,
                "dns_leak_detected": False,
                "resolved_ip": None,
                "error": str(e),
            }

    def _get_system_dns(self) -> Optional[str]:
        """Get the current system DNS server."""
        try:
            import subprocess
            result = subprocess.run(
                ["ipconfig", "/all"],
                capture_output=True, text=True, timeout=5,
            )
            for line in result.stdout.split("\n"):
                if "DNS Servers" in line and ":" in line:
                    parts = line.split(":", 1)
                    if len(parts) == 2:
                        dns = parts[1].strip()
                        if dns and dns[0].isdigit():
                            return dns
            return None
        except Exception:
            return None

    def _is_domestic_ip(self, ip: str) -> bool:
        """Reuse domestic IP check from detector."""
        return self.detector._is_domestic_ip(ip)

    # --- HTTPS Check ---

    def get_https_advice(self) -> str:
        """Return advice about HTTPS enforcement."""
        return (
            "建议：\n"
            "1. 在浏览器中启用「始终使用安全连接」(HTTPS-Only Mode)\n"
            "2. 安装 HTTPS Everywhere 扩展\n"
            "3. 注意：代理提供商可以看到你访问的域名（即使HTTPS），\n"
            "   但看不到具体页面内容"
        )
