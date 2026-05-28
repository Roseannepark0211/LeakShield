# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

LeakShield — IP泄漏检测与防护工具，通过本地API服务器+网页界面提供跨平台检测和控制。

## Architecture

```
start.py              # 一键启动脚本
tray/
  api_server.py       # 本地HTTP API服务器 (端口18088)
  detector.py         # IP泄漏检测核心
  protector.py        # 保护层 (Kill Switch / DNS检查 / 白名单)
  firewall.py         # Windows防火墙规则管理
  proxy_chain.py      # 本地代理链服务器
  config.py           # 配置系统
  logger_setup.py     # 日志配置
web/
  index.html          # 网页检测界面 (含控制面板)
```

## Commands

```bash
# 安装依赖
pip install -r requirements.txt

# 一键启动 (推荐)
python start.py

# 或分别启动
python -m tray.api_server    # 启动API服务器
start web/index.html          # 打开网页

# 运行测试
python -m pytest tests/ -v
```

## API Endpoints

- `GET /api/status` — 获取当前状态
- `GET /api/detect` — 运行IP泄漏检测
- `GET /api/details` — 获取最近检测详情
- `POST /api/kill-switch` — 控制Kill Switch (action: enable/disable)
- `POST /api/proxy-chain` — 控制代理链 (action: enable/disable)
- `POST /api/whitelist` — 管理IP白名单

## Config

首次运行会在项目根目录生成 `config.json`，可修改：
- `proxy_host` / `proxy_port` — 代理地址（默认 127.0.0.1:7897）
- `check_interval` — 检测间隔秒数（默认 30）
- `network_interface` — 断网命令的网络接口名（默认 "以太网"）
- `ip_whitelist` — 可信出口IP白名单
