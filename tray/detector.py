"""IP leak detection module."""

import logging
import re
from dataclasses import dataclass
from typing import Optional

import requests

logger = logging.getLogger(__name__)


@dataclass
class IPInfo:
    ip: str
    country: str = ""
    country_code: str = ""
    city: str = ""
    isp: str = ""
    org: str = ""


class LeakStatus:
    SAFE = "safe"
    WARNING = "warning"
    DANGER = "danger"


class IPDetector:
    def __init__(self, config: dict):
        self.config = config
        self._proxy_url = (
            f"{config['proxy_protocol']}://"
            f"{config['proxy_host']}:{config['proxy_port']}"
        )

    def get_proxy_ip(self) -> Optional[str]:
        """Get IP as seen through the proxy."""
        # Try international service through proxy
        try:
            resp = requests.get(
                self.config["ip_api_url"],
                proxies={"http": self._proxy_url, "https": self._proxy_url},
                timeout=8,
            )
            resp.raise_for_status()
            return resp.json().get("ip")
        except Exception:
            pass
        # Fallback to domestic service through proxy
        try:
            resp = requests.get(
                "https://ip.3322.net",
                proxies={"http": self._proxy_url, "https": self._proxy_url},
                timeout=8,
            )
            ip = resp.text.strip()
            if re.match(r"^\d+\.\d+\.\d+\.\d+$", ip):
                return ip
        except Exception as e:
            logger.warning(f"Failed to get proxy IP: {e}")
        return None

    def get_direct_ip(self) -> Optional[str]:
        """Get IP with direct connection (no proxy)."""
        # Try international service directly
        try:
            resp = requests.get(
                self.config["ip_api_url"],
                proxies={"http": None, "https": None},
                timeout=8,
            )
            resp.raise_for_status()
            return resp.json().get("ip")
        except Exception:
            pass
        # Fallback to domestic service (works in China without proxy)
        try:
            resp = requests.get(
                "https://ip.3322.net",
                proxies={"http": None, "https": None},
                timeout=8,
            )
            ip = resp.text.strip()
            if re.match(r"^\d+\.\d+\.\d+\.\d+$", ip):
                return ip
        except Exception:
            pass
        # Try another domestic service
        try:
            resp = requests.get(
                "https://myip.ipip.net",
                proxies={"http": None, "https": None},
                timeout=8,
            )
            match = re.search(r"(\d+\.\d+\.\d+\.\d+)", resp.text)
            if match:
                return match.group(1)
        except Exception as e:
            logger.warning(f"Failed to get direct IP: {e}")
        return None

    def get_geo_info(self, ip: str) -> Optional[IPInfo]:
        """Get geolocation info for an IP. Tries multiple APIs."""
        # Try ipapi.co first
        try:
            resp = requests.get(f"https://ipapi.co/{ip}/json/", timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                return IPInfo(
                    ip=data.get("ip", ip),
                    country=data.get("country_name", ""),
                    country_code=data.get("country_code", ""),
                    city=data.get("city", ""),
                    isp=data.get("org", ""),
                    org=data.get("org", ""),
                )
        except Exception:
            pass
        # Fallback to ip-api.com
        try:
            url = self.config["ip_geo_api_url"].format(ip=ip)
            resp = requests.get(url, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") != "success":
                return None
            return IPInfo(
                ip=data.get("query", ip),
                country=data.get("country", ""),
                country_code=data.get("countryCode", ""),
                city=data.get("city", ""),
                isp=data.get("isp", ""),
                org=data.get("org", ""),
            )
        except Exception as e:
            logger.warning(f"Failed to get geo info for {ip}: {e}")
            return None

    def test_proxy_functionality(self) -> bool:
        """Test if proxy can access blocked sites (Google). Returns True if working."""
        try:
            resp = requests.get(
                "https://www.google.com",
                proxies={"http": self._proxy_url, "https": self._proxy_url},
                timeout=8,
            )
            return resp.status_code == 200
        except Exception:
            return False

    def detect_leak(self) -> dict:
        """Run full leak detection. Returns detection result dict."""
        proxy_ip = self.get_proxy_ip()
        direct_ip = self.get_direct_ip()

        leak_detected = False
        status = LeakStatus.SAFE
        reason = ""

        if proxy_ip is None and direct_ip is None:
            status = LeakStatus.WARNING
            reason = "无法获取任何IP信息，请检查网络连接"
        elif proxy_ip is None:
            status = LeakStatus.WARNING
            reason = "无法通过代理获取IP，代理可能未运行"
        elif direct_ip is None:
            status = LeakStatus.SAFE
            reason = "直连被阻断，代理正常工作"
        elif proxy_ip == direct_ip:
            # IP相同，但代理可能仍在工作（透明代理模式）
            # 测试代理是否能访问被墙网站
            if self.test_proxy_functionality():
                status = LeakStatus.SAFE
                reason = f"出口IP相同({proxy_ip})，但代理功能正常（透明代理模式）"
            else:
                leak_detected = True
                status = LeakStatus.DANGER
                reason = f"代理出口IP与直连IP相同({proxy_ip})，代理未生效！"
        elif self._is_domestic_ip(proxy_ip):
            leak_detected = True
            status = LeakStatus.DANGER
            reason = f"代理出口IP({proxy_ip})为国内IP，代理可能断连"
        else:
            whitelist = self.config.get("ip_whitelist", [])
            if whitelist and proxy_ip not in whitelist:
                status = LeakStatus.WARNING
                reason = f"代理出口IP({proxy_ip})不在白名单中"
            else:
                status = LeakStatus.SAFE
                reason = "代理正常工作"

        return {
            "proxy_ip": proxy_ip,
            "direct_ip": direct_ip,
            "leak_detected": leak_detected,
            "status": status,
            "reason": reason,
        }

    def _is_domestic_ip(self, ip: str) -> bool:
        """Simple check if IP looks like a domestic (China) IP."""
        if not ip:
            return False
        parts = ip.split(".")
        if len(parts) != 4:
            return False
        first = int(parts[0])

        # Major China IP allocations (first-octet ranges)
        domestic_first_octets = {
            1,          # 1.0.0.0/8 (partial, but commonly Chinese ISP)
            14,         # 14.0.0.0/8 (partial, China Telecom)
            27,         # 27.0.0.0/8 (partial)
            36,         # 36.0.0.0/8 (China Unicom/Telecom)
            39,         # 39.0.0.0/8 (partial)
            42,         # 42.0.0.0/8 (China Telecom)
            49,         # 49.0.0.0/8 (partial)
            58, 59, 60, 61,  # China Telecom/Unicom
            100, 101,   # China Telecom
            106,        # China Telecom
            110, 111,   # China Telecom/Unicom
            112, 113,   # China Telecom/Unicom
            114, 115,   # China Telecom/Unicom
            116, 117, 118, 119,  # China Telecom/Unicom/Mobile
            120, 121, 122, 123, 124, 125,  # China Unicom/Mobile
            127,        # 127.0.0.0/8 (partial, domestic)
            183,        # China Telecom
            202,        # China
            210, 211,   # China
            220, 221, 222, 223,  # China Telecom/Mobile
        }
        return first in domestic_first_octets
