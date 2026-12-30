#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Web 服务器模块
提供 HTTP API 和 WebSocket 实时推送，供网页端查看和操作
"""

import os
import json
import time
import threading
import webbrowser
from datetime import datetime

try:
    from flask import Flask, jsonify, request, send_from_directory
    from flask_socketio import SocketIO, emit
    _HAS_FLASK = True
except ImportError:
    _HAS_FLASK = False

# Web 服务器默认端口（仅绑定本机回环地址 127.0.0.1）
DEFAULT_PORT = 9521


class WebServer:
    """Web 服务器 - 提供网页访问入口"""

    def __init__(self, memo_manager, process_monitor, auto_start_manager,
                 system_info, notifier, quote_manager=None, timer_getter=None,
                 settings_getter=None, settings_setter=None):
        """
        初始化 Web 服务器

        Args:
            memo_manager: 备忘管理器实例
            process_monitor: 进程监控器实例
            auto_start_manager: 开机自启动管理器实例
            system_info: 系统信息实例
            notifier: 通知器实例
            quote_manager: 语录管理器实例
            timer_getter: 获取定时通知状态的回调 () -> bool
            settings_getter: 获取设置的回调 () -> dict
            settings_setter: 保存设置的回调 (dict) -> None
        """
        self.memo_manager = memo_manager
        self.process_monitor = process_monitor
        self.auto_start_manager = auto_start_manager
        self.system_info = system_info
        self.notifier = notifier
        self.quote_manager = quote_manager
        self.timer_getter = timer_getter
        self.settings_getter = settings_getter
        self.settings_setter = settings_setter

        self.app = None
        self.socketio = None
        self.thread = None
        self.running = False
        self.port = DEFAULT_PORT
        self._lock = threading.Lock()

        self._available = _HAS_FLASK

    @property
    def available(self):
        return self._available

    def _build_app(self):
        """构建 Flask 应用"""
        import sys
        if getattr(sys, 'frozen', False):
            base_dir = sys._MEIPASS
        else:
            base_dir = os.path.dirname(os.path.dirname(__file__))
        web_dir = os.path.abspath(os.path.join(base_dir, 'web'))

        app = Flask(__name__,
                    static_folder=web_dir,
                    static_url_path='')
        app.config['SECRET_KEY'] = 'didi-notifier-secret'
        socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

        # ── 静态页面 ──
        @app.route('/')
        def index():
            return send_from_directory(web_dir, 'index.html')

        # ── 系统状态 ──
        @app.route('/api/status')
        def api_status():
            try:
                timer_enabled = self.timer_getter() if self.timer_getter else True
                return jsonify({
                    'uptime': self.system_info.format_uptime(),
                    'notify_method': '系统托盘' if self.notifier.is_system_tray_available() else '消息框',
                    'tray_available': self.notifier.is_system_tray_available(),
                    'timer_enabled': timer_enabled,
                    'auto_start': self.auto_start_manager.is_auto_start_enabled(),
                    'timestamp': time.time()
                })
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        # ── 设置 ──
        @app.route('/api/settings', methods=['GET'])
        def api_get_settings():
            try:
                if self.settings_getter:
                    return jsonify(self.settings_getter())
                return jsonify({})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/settings', methods=['POST'])
        def api_set_settings():
            try:
                data = request.get_json(force=True)
                if self.settings_setter:
                    self.settings_setter(data)
                return jsonify({'success': True})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        # ── 备忘 ──
        @app.route('/api/memos', methods=['GET'])
        def api_get_memos():
            try:
                with self._lock:
                    memos = self.memo_manager.get_all_memos()
                    stats = self.memo_manager.get_statistics()
                return jsonify({'memos': memos, 'stats': stats})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/memos', methods=['POST'])
        def api_create_memo():
            try:
                data = request.get_json(force=True)
                title = data.get('title', '').strip()
                content = data.get('content', '').strip()
                reminder_time = data.get('reminder_time')
                recurrence = data.get('recurrence')

                if not title:
                    return jsonify({'error': '标题不能为空'}), 400
                if not reminder_time:
                    return jsonify({'error': '提醒时间不能为空'}), 400

                with self._lock:
                    memo = self.memo_manager.create_memo(title, content, float(reminder_time), recurrence=recurrence)
                self._broadcast_memos_update()
                return jsonify({'success': True, 'memo': memo})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/memos/<int:memo_id>', methods=['DELETE'])
        def api_delete_memo(memo_id):
            try:
                with self._lock:
                    ok = self.memo_manager.delete_memo(memo_id)
                if not ok:
                    return jsonify({'error': '备忘不存在'}), 404
                self._broadcast_memos_update()
                return jsonify({'success': True})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/memos/<int:memo_id>/resolve', methods=['POST'])
        def api_resolve_memo(memo_id):
            try:
                with self._lock:
                    ok = self.memo_manager.resolve_memo(memo_id)
                if not ok:
                    return jsonify({'error': '备忘不存在'}), 404
                self._broadcast_memos_update()
                return jsonify({'success': True})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/memos/<int:memo_id>/reopen', methods=['POST'])
        def api_reopen_memo(memo_id):
            try:
                with self._lock:
                    ok = self.memo_manager.reopen_memo(memo_id)
                if not ok:
                    return jsonify({'error': '备忘不存在'}), 404
                self._broadcast_memos_update()
                return jsonify({'success': True})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/memos/<int:memo_id>/advance', methods=['POST'])
        def api_advance_memo(memo_id):
            try:
                with self._lock:
                    ok = self.memo_manager.advance_recurrence(memo_id)
                if not ok:
                    return jsonify({'error': '递推失败，备忘不存在或无周期'}), 400
                self._broadcast_memos_update()
                return jsonify({'success': True})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/memos/<int:memo_id>/stop_recurrence', methods=['POST'])
        def api_stop_recurrence(memo_id):
            try:
                with self._lock:
                    ok = self.memo_manager.stop_recurrence(memo_id)
                if not ok:
                    return jsonify({'error': '停止失败，备忘不存在'}), 400
                self._broadcast_memos_update()
                return jsonify({'success': True})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/memos/<int:memo_id>/postpone', methods=['POST'])
        def api_postpone_memo(memo_id):
            try:
                data = request.get_json(force=True)
                minutes = int(data.get('minutes', 30))
                with self._lock:
                    ok = self.memo_manager.postpone_memo(memo_id, minutes)
                if not ok:
                    return jsonify({'error': '备忘不存在'}), 404
                self._broadcast_memos_update()
                return jsonify({'success': True})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        # ── 语录 ──
        @app.route('/api/quotes', methods=['GET'])
        def api_get_quotes():
            try:
                if not self.quote_manager:
                    return jsonify({'quotes': []})
                return jsonify({'quotes': self.quote_manager.get_quotes()})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/quotes', methods=['POST'])
        def api_add_quote():
            try:
                if not self.quote_manager:
                    return jsonify({'error': '语录功能不可用'}), 400
                data = request.get_json(force=True)
                text = data.get('text', '')
                ok = self.quote_manager.add_quote(text)
                if not ok:
                    return jsonify({'error': '语录为空或已存在'}), 400
                return jsonify({'success': True})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/quotes/<int:index>', methods=['DELETE'])
        def api_delete_quote(index):
            try:
                if not self.quote_manager:
                    return jsonify({'error': '语录功能不可用'}), 400
                ok = self.quote_manager.remove_quote(index)
                if not ok:
                    return jsonify({'error': '语录不存在'}), 404
                return jsonify({'success': True})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        # ── 进程监控 ──
        @app.route('/api/processes', methods=['GET'])
        def api_get_processes():
            try:
                import psutil
                procs = []
                for proc in psutil.process_iter(['name', 'pid', 'create_time']):
                    try:
                        info = proc.info
                        procs.append({
                            'name': info['name'],
                            'pid': info['pid'],
                            'create_time': info['create_time']
                        })
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue
                return jsonify({'processes': procs})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/processes/monitored', methods=['GET'])
        def api_get_monitored():
            try:
                return jsonify({
                    'monitored': self.process_monitor.get_monitored_processes(),
                    'threshold': self.process_monitor.get_threshold_minutes(),
                    'idle_timeout': self.process_monitor.get_idle_timeout_minutes()
                })
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/processes/monitored', methods=['POST'])
        def api_set_monitored():
            try:
                data = request.get_json(force=True)
                names = data.get('names', [])
                self.process_monitor.set_monitored_processes(names)
                return jsonify({'success': True})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/processes/threshold', methods=['POST'])
        def api_set_threshold():
            try:
                data = request.get_json(force=True)
                minutes = int(data.get('minutes', 30))
                self.process_monitor.set_threshold(minutes)
                return jsonify({'success': True})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/processes/idle_timeout', methods=['POST'])
        def api_set_idle_timeout():
            try:
                data = request.get_json(force=True)
                minutes = int(data.get('minutes', 5))
                self.process_monitor.set_idle_timeout(minutes)
                return jsonify({'success': True})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/processes/stats', methods=['GET'])
        def api_get_stats():
            try:
                days = int(request.args.get('days', 7))
                stats = self.process_monitor.get_usage_stats(days=days)
                return jsonify(stats)
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        # ── 开机自启动 ──
        @app.route('/api/autostart', methods=['GET'])
        def api_get_autostart():
            try:
                return jsonify({'enabled': self.auto_start_manager.is_auto_start_enabled()})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        @app.route('/api/autostart', methods=['POST'])
        def api_set_autostart():
            try:
                data = request.get_json(force=True)
                enabled = bool(data.get('enabled', False))
                ok = self.auto_start_manager.set_auto_start(enabled)
                return jsonify({'success': ok})
            except Exception as e:
                return jsonify({'error': str(e)}), 500

        # ── Socket.IO ──
        @socketio.on('connect')
        def on_connect():
            pass

        self.app = app
        self.socketio = socketio

    def _broadcast_memos_update(self):
        """广播备忘更新事件"""
        if self.socketio:
            try:
                self.socketio.emit('memos_updated')
            except Exception:
                pass

    def emit_memo_alert(self, memo):
        """推送备忘提醒到网页"""
        if self.socketio:
            try:
                self.socketio.emit('memo_alert', memo)
            except Exception:
                pass

    def emit_process_alert(self, process_name, run_time_str):
        """推送进程提醒到网页"""
        if self.socketio:
            try:
                self.socketio.emit('process_alert', {
                    'process_name': process_name,
                    'run_time': run_time_str
                })
            except Exception:
                pass

    def start(self, port=DEFAULT_PORT):
        """启动 Web 服务器"""
        if not self._available:
            return False

        if self.running:
            return True

        self.port = port
        self._build_app()
        self.running = True

        self.thread = threading.Thread(
            target=self._run_server, daemon=True)
        self.thread.start()

        time.sleep(0.5)
        return True

    def _run_server(self):
        """服务器运行线程"""
        try:
            self.socketio.run(self.app, host='127.0.0.1',
                              port=self.port, debug=False,
                              use_reloader=False, allow_unsafe_werkzeug=True)
        except Exception as e:
            print(f"[Web] 服务器启动失败: {e}")
        finally:
            self.running = False

    def open_browser(self):
        """在默认浏览器中打开网页"""
        if self.running:
            webbrowser.open(f'http://127.0.0.1:{self.port}/')

    def stop(self):
        """停止 Web 服务器"""
        self.running = False
        if self.socketio:
            try:
                self.socketio.stop()
            except Exception:
                pass