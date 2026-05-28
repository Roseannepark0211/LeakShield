# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

IP_cover — IP泄漏检测与防护工具，用于在使用代理工具时检测并防止真实IP泄漏。

## Architecture

- `tray/` — Windows系统托盘程序（Python + pystray），后台常驻监控
- `web/` — 跨平台Web检测页面（单HTML文件），手机/平板手动检测
- `tray/config.py` — 配置系统，支持 `config.json` 覆盖默认值
- `tray/detector.py` — IP泄漏检测（代理IP vs 直连IP对比）
- `tray/protector.py` — 保护层（Kill Switch / DNS检查 / 白名单）
- `tray/firewall.py` — Windows防火墙规则管理
- `tray/proxy_chain.py` — 本地代理链服务器
- `tray/notifier.py` — Windows通知
- `tray/logger_setup.py` — 日志配置
- `tray/main.py` — 托盘程序入口

## Commands

```bash
# 安装依赖
pip install -r requirements.txt

# 运行托盘程序
python -m tray.main

# 运行测试
python -m pytest tests/ -v

# 打开Web检测页面（浏览器直接打开）
start web/index.html
```

## Config

首次运行会在项目根目录生成 `config.json`，可修改：
- `proxy_host` / `proxy_port` — 代理地址（默认 127.0.0.1:7890）
- `check_interval` — 检测间隔秒数（默认 30）
- `network_interface` — 断网命令的网络接口名（默认 "以太网"）
- `ip_whitelist` — 可信出口IP白名单
