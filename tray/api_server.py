"""Local API server for LeakShield web interface."""

import json
import logging
import os
import socket
import threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from tray.config import load_config
from tray.detector import IPDetector, LeakStatus
from tray.protector import Protector
from tray.proxy_chain import ProxyChainServer
from tray.logger_setup import setup_logger

logger = logging.getLogger(__name__)

# Global state
_config = None
_detector = None
_protector = None
_proxy_chain = None
_last_result = None


def init_modules():
    global _config, _detector, _protector, _proxy_chain
    _config = load_config()
    setup_logger(_config)
    _detector = IPDetector(_config)
    _protector = Protector(_config, _detector)
    _proxy_chain = ProxyChainServer(_config)


class APIHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # Suppress default logging

    _ALLOWED_ORIGINS = None  # Set by start_api_server

    def _is_allowed_origin(self):
        origin = self.headers.get('Origin', '')
        if not origin:
            return True  # Same-origin or non-browser client
        allowed = self._ALLOWED_ORIGINS or set()
        return origin in allowed

    def _set_json_headers(self, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        if self._is_allowed_origin():
            origin = self.headers.get('Origin', '')
            self.send_header('Access-Control-Allow-Origin', origin or '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def _set_html_headers(self, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()

    def _read_body(self):
        try:
            length = int(self.headers.get('Content-Length', 0))
        except (ValueError, TypeError):
            return {'_error': 'Invalid Content-Length'}
        if length < 0 or length > 1_048_576:  # 1MB cap
            return {'_error': 'Content-Length out of range'}
        if length > 0:
            try:
                return json.loads(self.rfile.read(length))
            except (json.JSONDecodeError, ValueError):
                return {'_error': 'Invalid JSON'}
        return {}

    def _send_json(self, data, status=200):
        self._set_json_headers(status)
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def do_OPTIONS(self):
        self._set_json_headers(204)

    def do_GET(self):
        path = urlparse(self.path).path

        # API endpoints
        if path == '/api/status':
            self._handle_status()
            return
        elif path == '/api/detect':
            self._handle_detect()
            return
        elif path == '/api/details':
            self._handle_details()
            return

        # Serve web page
        if path == '/' or path == '/index.html':
            web_path = Path(__file__).parent.parent / 'web' / 'index.html'
            if web_path.exists():
                self._set_html_headers()
                with open(web_path, 'rb') as f:
                    self.wfile.write(f.read())
                return

        self._send_json({'error': 'Not found'}, 404)

    def do_POST(self):
        path = urlparse(self.path).path

        if path == '/api/kill-switch':
            self._handle_kill_switch()
        elif path == '/api/proxy-chain':
            self._handle_proxy_chain()
        elif path == '/api/whitelist':
            self._handle_whitelist()
        else:
            self._send_json({'error': 'Not found'}, 404)

    def _is_admin(self):
        try:
            import ctypes
            return ctypes.windll.shell32.IsUserAnAdmin() != 0
        except Exception:
            return False

    def _handle_status(self):
        self._send_json({
            'monitoring': True,
            'kill_switch_active': _protector.is_kill_switch_active,
            'proxy_chain_running': _proxy_chain.is_running,
            'proxy_chain_address': _proxy_chain.local_address if _proxy_chain.is_running else None,
            'proxy_host': _config.get('proxy_host'),
            'proxy_port': _config.get('proxy_port'),
            'last_result': _last_result,
            'is_admin': self._is_admin(),
        })

    def _handle_detect(self):
        global _last_result
        result = _detector.detect_leak()
        _last_result = result

        # Get geo info if proxy IP available
        proxy_geo = None
        direct_geo = None
        if result['proxy_ip']:
            proxy_geo = _detector.get_geo_info(result['proxy_ip'])
        if result['direct_ip'] and result['direct_ip'] != result['proxy_ip']:
            direct_geo = _detector.get_geo_info(result['direct_ip'])

        # Run protection
        protection = _protector.check_and_protect(result)

        self._send_json({
            'result': result,
            'proxy_geo': {
                'country': proxy_geo.country,
                'country_code': proxy_geo.country_code,
                'city': proxy_geo.city,
                'isp': proxy_geo.isp,
                'org': proxy_geo.org,
            } if proxy_geo else None,
            'direct_geo': {
                'country': direct_geo.country,
                'country_code': direct_geo.country_code,
                'city': direct_geo.city,
                'isp': direct_geo.isp,
            } if direct_geo else None,
            'protection': protection,
        })

    def _handle_details(self):
        if not _last_result:
            self._send_json({'error': '暂无检测数据'}, 404)
            return

        r = _last_result
        proxy_geo = None
        if r['proxy_ip']:
            proxy_geo = _detector.get_geo_info(r['proxy_ip'])

        self._send_json({
            'result': r,
            'proxy_geo': {
                'country': proxy_geo.country,
                'country_code': proxy_geo.country_code,
                'city': proxy_geo.city,
                'isp': proxy_geo.isp,
                'org': proxy_geo.org,
                'ip': proxy_geo.ip,
            } if proxy_geo else None,
        })

    def _handle_kill_switch(self):
        body = self._read_body()
        if '_error' in body:
            self._send_json({'error': body['_error']}, 400)
            return
        action = body.get('action')

        # Check admin privileges for firewall operations
        if not self._is_admin():
            self._send_json({
                'success': False,
                'message': '需要管理员权限！请以管理员身份运行 start.py',
                'need_admin': True,
            })
            return

        if action == 'enable':
            ok = _protector.manual_kill_switch_on()
            self._send_json({'success': ok, 'message': 'Kill Switch 已启用' if ok else '启用失败'})
        elif action == 'disable':
            ok = _protector.manual_kill_switch_off()
            self._send_json({'success': ok, 'message': 'Kill Switch 已解除' if ok else '解除失败'})
        elif action == 'emergency_disconnect':
            ok = _protector.emergency_disconnect()
            self._send_json({'success': ok, 'message': '网络已断开' if ok else '操作失败'})
        elif action == 'emergency_reconnect':
            ok = _protector.emergency_reconnect()
            self._send_json({'success': ok, 'message': '网络已恢复' if ok else '操作失败'})
        else:
            self._send_json({'error': '无效操作'}, 400)

    def _handle_proxy_chain(self):
        body = self._read_body()
        if '_error' in body:
            self._send_json({'error': body['_error']}, 400)
            return
        action = body.get('action')

        if action == 'enable':
            _proxy_chain.start()
            self._send_json({
                'success': True,
                'message': f'代理链已开启，监听 {_proxy_chain.local_address}',
                'running': _proxy_chain.is_running,
                'address': _proxy_chain.local_address,
            })
        elif action == 'disable':
            _proxy_chain.stop()
            self._send_json({
                'success': True,
                'message': '代理链已关闭',
                'running': _proxy_chain.is_running,
            })
        else:
            self._send_json({'error': '无效操作'}, 400)

    def _handle_whitelist(self):
        body = self._read_body()
        if '_error' in body:
            self._send_json({'error': body['_error']}, 400)
            return
        action = body.get('action')
        ip = body.get('ip')

        if action == 'add' and ip:
            _protector.add_to_whitelist(ip)
            self._send_json({'success': True, 'whitelist': _protector.get_whitelist()})
        elif action == 'remove' and ip:
            _protector.remove_from_whitelist(ip)
            self._send_json({'success': True, 'whitelist': _protector.get_whitelist()})
        elif action == 'list':
            self._send_json({'whitelist': _protector.get_whitelist()})
        else:
            self._send_json({'error': '无效操作'}, 400)


def get_local_ip():
    """Get the local IP address for LAN access."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(('8.8.8.8', 80))
            return s.getsockname()[0]
    except Exception:
        return '127.0.0.1'


def start_api_server(port=18088, lan_access=True):
    """Start the API server in a background thread."""
    init_modules()
    host = '0.0.0.0' if lan_access else '127.0.0.1'
    server = ThreadingHTTPServer((host, port), APIHandler)

    # Set allowed CORS origins
    local_ip = get_local_ip()
    allowed = {f'http://127.0.0.1:{port}', f'http://localhost:{port}'}
    if lan_access:
        allowed.add(f'http://{local_ip}:{port}')
    APIHandler._ALLOWED_ORIGINS = allowed
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    logger.info(f"API server started on http://127.0.0.1:{port}")
    if lan_access:
        logger.info(f"LAN access: http://{local_ip}:{port}")

    return server, local_ip


if __name__ == '__main__':
    init_modules()
    port = 18088
    server = ThreadingHTTPServer(('0.0.0.0', port), APIHandler)
    local_ip = get_local_ip()

    APIHandler._ALLOWED_ORIGINS = {
        f'http://127.0.0.1:{port}',
        f'http://localhost:{port}',
        f'http://{local_ip}:{port}',
    }

    print("=" * 50)
    print("LeakShield API Server")
    print("=" * 50)
    print(f"本机访问: http://127.0.0.1:{port}")
    print(f"手机访问: http://{local_ip}:{port}")
    print("=" * 50)
    print("手机和电脑需在同一WiFi网络下")
    print("=" * 50)

    server.serve_forever()
