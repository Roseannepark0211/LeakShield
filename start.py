"""LeakShield 启动脚本 - 启动API服务器并打开网页"""

import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path


def get_local_ip():
    """Get the local IP address for LAN access."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(('8.8.8.8', 80))
            return s.getsockname()[0]
    except Exception:
        return '127.0.0.1'


def main():
    print("=" * 50)
    print("LeakShield - IP泄漏检测与防护工具")
    print("=" * 50)
    print()

    # Start API server
    print("[*] 启动API服务器...")
    api_process = subprocess.Popen(
        [sys.executable, "-m", "tray.api_server"],
        cwd=Path(__file__).parent,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0,
    )

    # Wait for server to start
    time.sleep(2)

    # Check if server started
    import requests
    try:
        r = requests.get("http://127.0.0.1:18088/api/status", timeout=2)
        if r.status_code == 200:
            print("[+] API服务器已启动")
        else:
            print("[-] API服务器启动失败")
            api_process.terminate()
            return
    except Exception:
        print("[-] API服务器连接失败，请检查端口18088是否被占用")
        api_process.terminate()
        return

    # Get access URLs
    local_ip = get_local_ip()
    port = 18088

    print()
    print("=" * 50)
    print("访问地址:")
    print(f"  本机: http://127.0.0.1:{port}")
    print(f"  手机: http://{local_ip}:{port}")
    print("=" * 50)
    print("手机和电脑需在同一WiFi网络下")
    print("=" * 50)
    print()

    # Open web page in browser
    webbrowser.open(f"http://127.0.0.1:{port}")

    print("[*] 按 Ctrl+C 退出")
    print()

    # Keep running
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[*] 正在关闭...")
        api_process.terminate()
        print("[+] 已退出")


if __name__ == "__main__":
    main()
