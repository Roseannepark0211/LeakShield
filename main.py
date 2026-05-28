"""LeakShield 主入口 - 用于打包"""

import socket
import sys
import threading
import time
import webbrowser
from http.server import ThreadingHTTPServer
from pathlib import Path

# Add current directory to path for imports
if getattr(sys, 'frozen', False):
    # Running as compiled exe
    base_dir = Path(sys.executable).parent
else:
    # Running as script
    base_dir = Path(__file__).parent

sys.path.insert(0, str(base_dir))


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

    # Import modules
    try:
        from tray.api_server import init_modules, APIHandler
    except ImportError as e:
        print(f"[-] 导入模块失败: {e}")
        print("[-] 请确保程序完整")
        input("按 Enter 退出...")
        return

    # Initialize modules
    print("[*] 初始化模块...")
    try:
        init_modules()
        print("[+] 模块初始化成功")
    except Exception as e:
        print(f"[-] 初始化失败: {e}")
        input("按 Enter 退出...")
        return

    # Start API server
    port = 18088
    print(f"[*] 启动API服务器 (端口 {port})...")
    try:
        server = ThreadingHTTPServer(('0.0.0.0', port), APIHandler)
        local_ip = get_local_ip()
        APIHandler._ALLOWED_ORIGINS = {
            f'http://127.0.0.1:{port}',
            f'http://localhost:{port}',
            f'http://{local_ip}:{port}',
        }
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        print("[+] API服务器已启动")
    except Exception as e:
        print(f"[-] 启动失败: {e}")
        print(f"[-] 请检查端口 {port} 是否被占用")
        input("按 Enter 退出...")
        return

    # Get access URLs
    local_ip = get_local_ip()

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
    print("[*] 正在打开浏览器...")
    webbrowser.open(f"http://127.0.0.1:{port}")

    print("[*] 程序运行中，按 Ctrl+C 退出")
    print()

    # Keep running
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[*] 正在关闭...")
        server.shutdown()
        print("[+] 已退出")


if __name__ == "__main__":
    main()
