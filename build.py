"""LeakShield 打包脚本 - 使用 PyInstaller 打包成 exe"""

import subprocess
import sys
from pathlib import Path


def main():
    print("=" * 50)
    print("LeakShield 打包工具")
    print("=" * 50)
    print()

    # Check PyInstaller
    try:
        import PyInstaller
        print(f"[+] PyInstaller 版本: {PyInstaller.__version__}")
    except ImportError:
        print("[*] 正在安装 PyInstaller...")
        subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller"], check=True)

    # Build command
    print("[*] 开始打包...")
    print()

    # Check if icon exists
    icon_path = Path(__file__).parent / "icon.ico"
    icon_arg = f"--icon={icon_path}" if icon_path.exists() else "--icon=NONE"

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",                    # Single exe file
        "--console",                    # Keep console for output
        "--name=LeakShield",            # Output name
        "--add-data=web;web",           # Include web folder
        "--add-data=tray;tray",         # Include tray module
        "--hidden-import=pystray",      # Required imports
        "--hidden-import=PIL",
        "--hidden-import=requests",
        "--hidden-import=aiohttp",
        "--hidden-import=python_socks",
        "--hidden-import=win10toast",
        icon_arg,                       # Icon
        "main.py",                      # Entry point
    ]

    # Run PyInstaller
    result = subprocess.run(cmd, cwd=Path(__file__).parent)

    if result.returncode == 0:
        print()
        print("=" * 50)
        print("[+] 打包成功!")
        print(f"[+] 输出文件: dist/LeakShield.exe")
        print("=" * 50)
        print()
        print("使用方法:")
        print("  双击 LeakShield.exe 启动")
        print("  或右键 → 以管理员身份运行 (Kill Switch功能需要)")
    else:
        print()
        print("[-] 打包失败，请检查错误信息")


if __name__ == "__main__":
    main()
