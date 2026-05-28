import copy
import json
import os
import sys
from pathlib import Path

DEFAULT_CONFIG = {
    # 代理设置
    "proxy_host": "127.0.0.1",
    "proxy_port": 7897,
    "proxy_protocol": "http",  # http / socks5

    # 检测设置
    "check_interval": 30,  # 秒
    "ip_api_url": "https://api.ipify.org?format=json",
    "ip_geo_api_url": "https://ip-api.com/json/{ip}?fields=status,message,country,countryCode,region,city,isp,org,as,query",
    "dns_check_domain": "google.com",

    # 代理链设置
    "chain_local_port": 18080,
    "chain_upstream_proxy": None,  # 第二跳代理，None表示只走SakuraCat

    # 防火墙设置
    "network_interface": "以太网",  # 用于断网命令的网络接口名
    "proxy_process_name": "SakuraCat.exe",

    # 白名单
    "ip_whitelist": [],  # 手动添加的可信出口IP

    # 日志
    "log_dir": "logs",
    "log_file": "leakshield.log",
}

# In PyInstaller frozen mode, __file__ points to temp _MEIPASS dir.
# Use executable directory for config persistence.
if getattr(sys, 'frozen', False):
    CONFIG_PATH = Path(sys.executable).parent / "config.json"
else:
    CONFIG_PATH = Path(__file__).parent.parent / "config.json"


def load_config() -> dict:
    """Load config from file, merge with defaults."""
    config = copy.deepcopy(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            user_config = json.load(f)
        config.update(user_config)
    return config


def save_config(config: dict) -> None:
    """Save config to file."""
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
