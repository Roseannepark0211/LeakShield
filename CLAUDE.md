# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

LeakShield — IP泄漏检测与防护工具，通过本地API服务器+网页界面提供跨平台检测和控制。

## Architecture

```
main.py               # 打包后的入口 (PyInstaller)
start.py              # 开发用启动脚本 (启动API+打开浏览器)
build.py              # PyInstaller 打包脚本
create_icon.py        # 图标生成工具
tray/
  api_server.py       # 本地HTTP API服务器 (端口18088, 监听0.0.0.0)
  detector.py         # IP泄漏检测核心 (proxy vs direct IP比较)
  protector.py        # 保护层 (Kill Switch / DNS检查 / 白名单)
  firewall.py         # Windows防火墙规则管理
  proxy_chain.py      # 本地代理链服务器
  config.py           # 配置系统 (config.json + 默认值合并)
  logger_setup.py     # 日志配置
  notifier.py         # Windows通知 (win10toast)
  main.py             # 系统托盘模式入口 (遗留, 当前主用web模式)
web/
  index.html          # 网页检测界面 (含控制面板, 手机适配)
```

## Commands

```bash
# 安装依赖
pip install -r requirements.txt

# 一键启动 (推荐, 启动API服务器+打开浏览器)
python start.py

# 或分别启动
python -m tray.api_server    # 启动API服务器 (端口18088)
start web/index.html          # 打开网页

# 打包成exe
python build.py               # 输出 dist/LeakShield.exe

# 运行测试
python -m pytest tests/ -v
```

## LAN / 手机访问

API服务器监听 `0.0.0.0:18088`，手机和电脑在同一WiFi下可通过 `http://<电脑局域网IP>:18088` 访问。网页已做移动端适配。

## API Endpoints

- `GET /api/status` — 获取当前状态 (含kill_switch、proxy_chain、is_admin)
- `GET /api/detect` — 运行IP泄漏检测 (返回result + geo信息 + protection)
- `GET /api/details` — 获取最近检测详情
- `POST /api/kill-switch` — 控制Kill Switch (action: enable/disable/emergency_disconnect/emergency_reconnect, 需管理员权限)
- `POST /api/proxy-chain` — 控制代理链 (action: enable/disable)
- `POST /api/whitelist` — 管理IP白名单 (action: add/remove/list)

## Config

首次运行会在项目根目录生成 `config.json`，与 `tray/config.py` 中的 `DEFAULT_CONFIG` 合并：
- `proxy_host` / `proxy_port` — 代理地址（默认 127.0.0.1:7897）
- `proxy_protocol` — 代理协议（默认 http，支持 socks5）
- `check_interval` — 检测间隔秒数（默认 30）
- `network_interface` — 断网命令的网络接口名（默认 "以太网"）
- `proxy_process_name` — 代理进程名（默认 "SakuraCat.exe"）
- `ip_whitelist` — 可信出口IP白名单
- `chain_local_port` — 代理链本地端口（默认 18080）
