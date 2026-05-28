import pytest
from unittest.mock import patch, MagicMock
from tray.detector import IPDetector, IPInfo, LeakStatus


class TestIPDetector:
    def setup_method(self):
        self.config = {
            "proxy_host": "127.0.0.1",
            "proxy_port": 7890,
            "proxy_protocol": "http",
            "ip_api_url": "https://api.ipify.org?format=json",
            "ip_geo_api_url": "https://ip-api.com/json/{ip}?fields=status,message,country,countryCode,region,city,isp,org,as,query",
            "dns_check_domain": "google.com",
            "ip_whitelist": [],
        }
        self.detector = IPDetector(self.config)

    @patch("tray.detector.requests.get")
    def test_get_proxy_ip_success(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"ip": "1.2.3.4"}
        mock_resp.raise_for_status = MagicMock()
        mock_get.return_value = mock_resp

        ip = self.detector.get_proxy_ip()
        assert ip == "1.2.3.4"
        mock_get.assert_called_once()

    @patch("tray.detector.requests.get")
    def test_get_direct_ip_success(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"ip": "5.6.7.8"}
        mock_resp.raise_for_status = MagicMock()
        mock_get.return_value = mock_resp

        ip = self.detector.get_direct_ip()
        assert ip == "5.6.7.8"

    @patch("tray.detector.requests.get")
    def test_get_ip_failure_returns_none(self, mock_get):
        mock_get.side_effect = Exception("Connection refused")

        ip = self.detector.get_proxy_ip()
        assert ip is None

    @patch("tray.detector.requests.get")
    def test_get_geo_info(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "status": "success",
            "country": "Japan",
            "countryCode": "JP",
            "city": "Tokyo",
            "isp": "Example ISP",
            "org": "Example Org",
            "query": "1.2.3.4",
        }
        mock_resp.raise_for_status = MagicMock()
        mock_get.return_value = mock_resp

        info = self.detector.get_geo_info("1.2.3.4")
        assert info is not None
        assert info.country == "Japan"
        assert info.ip == "1.2.3.4"

    @patch("tray.detector.requests.get")
    def test_detect_leak_no_leak(self, mock_get):
        # proxy IP is overseas (outside domestic ranges), direct IP is domestic
        def side_effect(url, **kwargs):
            mock_resp = MagicMock()
            mock_resp.raise_for_status = MagicMock()
            proxies = kwargs.get("proxies", {})
            if proxies.get("http"):
                # proxy call - use IP outside domestic ranges
                mock_resp.json.return_value = {"ip": "154.1.2.3"}
            else:
                # direct call
                mock_resp.json.return_value = {"ip": "114.114.114.114"}
            return mock_resp

        mock_get.side_effect = side_effect
        result = self.detector.detect_leak()
        assert result["proxy_ip"] == "154.1.2.3"
        assert result["direct_ip"] == "114.114.114.114"
        assert result["leak_detected"] is False

    @patch("tray.detector.requests.get")
    def test_detect_leak_same_ip(self, mock_get):
        # proxy IP and direct IP are the same -> leak
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"ip": "114.114.114.114"}
        mock_resp.raise_for_status = MagicMock()
        mock_get.return_value = mock_resp

        result = self.detector.detect_leak()
        assert result["leak_detected"] is True
