"""IP_cover 启动脚本 - 启动API服务器并打开网页"""

import subprocess
import sys
import time
import webbrowser
from pathlib import Path

def main():
    print("=" * 50)
    print("IP_cover - IP泄漏检测与防护工具")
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
            print("[+] API服务器已启动: http://127.0.0.1:18088")
        else:
            print("[-] API服务器启动失败")
            return
    except Exception:
        print("[-] API服务器连接失败，请检查端口18088是否被占用")
        return

    # Open web page
    web_path = Path(__file__).parent / "web" / "index.html"
    print(f"[*] 打开检测页面: {web_path}")
    webbrowser.open(str(web_path))

    print()
    print("=" * 50)
    print("IP_cover 已启动!")
    print("- 网页检测页面已在浏览器中打开")
    print("- API服务器运行在 http://127.0.0.1:18088")
    print("- 按 Ctrl+C 退出")
    print("=" * 50)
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
