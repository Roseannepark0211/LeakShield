# LeakShield

IP泄漏检测与防护工具。通过本地API服务器 + 网页界面提供跨平台检测和控制，支持手机远程访问。

## 功能

- **IP泄漏检测** — 对比代理出口IP与直连IP，检测WebRTC/DNS泄漏
- **Kill Switch** — 检测到泄漏时自动启用防火墙规则阻断非代理流量
- **紧急断网/恢复** — 一键断开或恢复网络接口
- **代理链** — 本地SOCKS5/HTTP代理链服务器
- **IP白名单** — 管理可信出口IP
- **地理信息** — 显示代理IP的国家/城市/ISP信息
- **手机访问** — 同一WiFi下手机可远程查看状态和控制

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 启动 (需管理员权限以使用Kill Switch)
python start.py
```

启动后自动打开浏览器，手机可通过终端显示的局域网IP访问。

## 打包

```bash
python build.py
# 输出 dist/LeakShield.exe
```

## 技术栈

- Python (后端API + 检测逻辑)
- 原生HTML/CSS/JS (前端界面)
- Windows防火墙 (Kill Switch)
- win10toast (系统通知)
