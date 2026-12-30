#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
进程监控管理器模块
"""

import os
import json
import time
import ctypes
import threading
from datetime import datetime

class ProcessMonitor:
    """进程监控管理器"""
    
    def __init__(self, notifier):
        """
        初始化进程监控管理器
        
        Args:
            notifier: 通知器实例
        """
        self.notifier = notifier
        self.data_file = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data', 'monitor_config.json'))
        self.history_file = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data', 'process_history.json'))
        self.monitored_processes = []  # 监控的进程列表
        self.monitor_interval = 30  # 检查间隔（秒）
        self.alert_threshold = 1800  # 提醒间隔（秒），默认30分钟
        self.idle_timeout = 300  # 闲置超时（秒），默认5分钟
        self.running = False
        self.thread = None

        # 闲置检测（Windows）
        self._idle_since = None     # 当前闲置开始时间
        self._was_idle = False

        # 记录每个进程的上次提醒时间
        self.last_alert_times = {}

        # 提醒回调（供外部扩展，如推送到 Web）
        self.on_alert = None

        # 活跃会话记录：{进程名: {'start': 启动时间戳, 'last_seen': 最后一次看到的时间戳}}
        self.active_sessions = {}

        # 历史会话（从文件加载）
        self.history_sessions = []

        self._history_lock = threading.Lock()
        # 保护 monitored_processes / alert_threshold / idle_timeout 的并发读写
        self._lock = threading.RLock()
        
        self._ensure_data_dir()
        self.load_config()
        self.load_history()
    
    def _ensure_data_dir(self):
        """确保数据目录存在"""
        data_dir = os.path.dirname(self.data_file)
        if not os.path.exists(data_dir):
            os.makedirs(data_dir)
    
    def load_config(self):
        """加载监控配置"""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.monitored_processes = config.get('processes', [])
                    self.alert_threshold = config.get('threshold', 1800)
                    self.idle_timeout = config.get('idle_timeout', 300)
            except (json.JSONDecodeError, KeyError):
                self.monitored_processes = []
                self.alert_threshold = 1800

    def load_history(self):
        """加载历史使用记录"""
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.history_sessions = data.get('sessions', [])
            except (json.JSONDecodeError, KeyError):
                self.history_sessions = []
        else:
            self.history_sessions = []

    def save_history(self):
        """保存历史使用记录"""
        try:
            self._ensure_data_dir()
            with self._history_lock:
                with open(self.history_file, 'w', encoding='utf-8') as f:
                    json.dump({'sessions': self.history_sessions}, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"[进程监控] 保存历史失败: {e}")
            return False

    def _record_session(self, process_name, start_time, end_time, flush=True):
        """记录一次进程使用会话

        flush=False 时只追加到内存，不立即写盘，便于批量结算后统一保存。
        返回是否实际记录了会话（时长 >= 10 秒）。
        """
        duration = max(0, end_time - start_time)
        # 不足 10 秒的会话忽略（可能是误判）
        if duration < 10:
            return False
        date_str = datetime.fromtimestamp(start_time).strftime('%Y-%m-%d')
        session = {
            'process': process_name,
            'start': start_time,
            'end': end_time,
            'duration': duration,
            'date': date_str
        }
        with self._history_lock:
            self.history_sessions.append(session)
            # 只保留最近 90 天的数据
            cutoff = time.time() - 90 * 86400
            self.history_sessions = [s for s in self.history_sessions if s['start'] >= cutoff]
        if flush:
            self.save_history()
        return True

    def _effective_end(self, session):
        """计算进程会话的有效结束时间（扣除闲置时长）

        进程在用户持续闲置期间结束时，当前闲置段尚未结算到 idle_acc，
        这里按进程生命期与当前闲置段的重叠部分补扣，避免统计虚高。
        """
        idle_acc = session.get('idle_acc', 0)
        if self._idle_since is not None:
            overlap_start = max(session['start'], self._idle_since)
            idle_acc += max(0, session['last_seen'] - overlap_start)
        return session['last_seen'] - idle_acc

    def get_usage_stats(self, days=7):
        """
        获取使用统计

        Args:
            days: 统计最近多少天

        Returns:
            dict: 按日期和进程分组的统计数据
        """
        cutoff = time.time() - days * 86400
        with self._history_lock:
            sessions = [s for s in self.history_sessions if s['start'] >= cutoff]

            # 按日期分组
            by_date = {}
            for s in sessions:
                d = s['date']
                if d not in by_date:
                    by_date[d] = {}
                proc = s['process']
                if proc not in by_date[d]:
                    by_date[d][proc] = {'duration': 0, 'sessions': 0}
                by_date[d][proc]['duration'] += s['duration']
                by_date[d][proc]['sessions'] += 1

            # 按进程汇总
            by_process = {}
            for s in sessions:
                proc = s['process']
                if proc not in by_process:
                    by_process[proc] = {'duration': 0, 'sessions': 0, 'dates': {}}
                by_process[proc]['duration'] += s['duration']
                by_process[proc]['sessions'] += 1
                d = s['date']
                if d not in by_process[proc]['dates']:
                    by_process[proc]['dates'][d] = 0
                by_process[proc]['dates'][d] += s['duration']

        # 按日期降序排列
        sorted_dates = sorted(by_date.keys(), reverse=True)

        return {
            'days': days,
            'by_date': {d: by_date[d] for d in sorted_dates},
            'by_process': by_process,
            'total_sessions': len(sessions)
        }
    
    def save_config(self):
        """保存监控配置"""
        try:
            self._ensure_data_dir()
            with self._lock:
                config = {
                    'processes': list(self.monitored_processes),
                    'threshold': self.alert_threshold,
                    'idle_timeout': self.idle_timeout
                }
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"[进程监控] 保存配置失败: {e}")
            return False
    
    def set_threshold(self, minutes):
        """设置提醒阈值（分钟）"""
        with self._lock:
            self.alert_threshold = minutes * 60
            self.save_config()

    def set_idle_timeout(self, minutes):
        """设置闲置超时（分钟），0 表示禁用闲置检测"""
        with self._lock:
            self.idle_timeout = minutes * 60
            self.save_config()

    def get_idle_timeout_minutes(self):
        """获取闲置超时（分钟）"""
        with self._lock:
            return self.idle_timeout // 60

    def get_monitored_processes(self):
        """获取监控进程列表（返回副本，避免并发修改）"""
        with self._lock:
            return list(self.monitored_processes)

    def set_monitored_processes(self, names):
        """批量设置监控进程列表（一次性替换并保存）"""
        with self._lock:
            self.monitored_processes = list(names)
            self.save_config()

    def _get_idle_seconds(self):
        """获取用户闲置时间（秒），Windows 平台通过 GetLastInputInfo 实现"""
        try:
            class LASTINPUTINFO(ctypes.Structure):
                _fields_ = [
                    ("cbSize", ctypes.c_uint),
                    ("dwTime", ctypes.c_uint)
                ]
            lii = LASTINPUTINFO()
            lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
            if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
                millis = ctypes.windll.kernel32.GetTickCount() - lii.dwTime
                return millis / 1000.0
        except Exception:
            pass
        return 0
    
    def get_threshold_minutes(self):
        """获取阈值（分钟）"""
        with self._lock:
            return self.alert_threshold // 60
    
    def start_monitoring(self):
        """开始监控"""
        if self.running:
            return
        
        self.running = True
        self.thread = threading.Thread(target=self._monitor_worker, daemon=True)
        self.thread.start()
    
    def stop_monitoring(self):
        """停止监控"""
        self.running = False
        if self.thread:
            self.thread.join()

        # 程序退出时，保存还在运行的会话（内部会补扣当前闲置段）
        recorded = False
        for name, session in list(self.active_sessions.items()):
            effective_end = self._effective_end(session)
            if self._record_session(name, session['start'], effective_end, flush=False):
                recorded = True
        self.active_sessions.clear()
        self._idle_since = None
        if recorded:
            self.save_history()
    
    def _monitor_worker(self):
        """监控工作线程"""
        while self.running:
            try:
                self._check_processes()
            except Exception as e:
                pass
            
            # 等待下次检查
            for _ in range(self.monitor_interval):
                if not self.running:
                    break
                time.sleep(1)
    
    def _check_processes(self):
        """检查所有监控的进程"""
        try:
            import psutil
            current_time = time.time()

            # 读取配置副本，避免监控过程中配置被其他线程修改
            with self._lock:
                monitored = list(self.monitored_processes)
                idle_timeout = self.idle_timeout
                alert_threshold = self.alert_threshold

            # ── 闲置检测 ──
            if idle_timeout > 0:
                idle_seconds = self._get_idle_seconds()
                idle_now = idle_seconds >= idle_timeout

                if idle_now and self._idle_since is None:
                    # 刚刚进入闲置：回溯闲置开始时间 = 现在 - 已闲置秒数 + 超时阈值
                    self._idle_since = current_time - idle_seconds + idle_timeout
                elif not idle_now and self._idle_since is not None:
                    # 用户回来了：结算这段闲置时间
                    idle_duration = current_time - self._idle_since
                    self._idle_since = None
                    for session in self.active_sessions.values():
                        session['idle_acc'] = session.get('idle_acc', 0) + idle_duration

            # ── 收集当前正在运行的监控进程 ──
            running = {}  # {进程名: create_time}
            for proc in psutil.process_iter(['name', 'create_time']):
                try:
                    info = proc.info
                    name = info['name']
                    if name in monitored and name not in running:
                        running[name] = info['create_time']
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

            # ── 处理新出现的进程 ──
            for name, create_time in running.items():
                if name not in self.active_sessions:
                    self.active_sessions[name] = {
                        'start': create_time,
                        'last_seen': current_time,
                        'idle_acc': 0
                    }
                else:
                    self.active_sessions[name]['last_seen'] = current_time

            # ── 处理消失的进程（会话结束） ──
            recorded = False
            for name in list(self.active_sessions.keys()):
                if name not in running:
                    session = self.active_sessions.pop(name)
                    effective_end = self._effective_end(session)
                    if self._record_session(name, session['start'], effective_end, flush=False):
                        recorded = True
            if recorded:
                self.save_history()

            # ── 提醒逻辑 ──
            for process_name in running:
                create_time = running[process_name]
                run_time = current_time - create_time

                # 获取上次提醒时间，默认0（从未提醒过）
                last_alert_time = self.last_alert_times.get(process_name, 0)

                # 检查是否需要提醒（进程运行时间达到阈值，且距离上次提醒已超过设定间隔）
                if run_time >= alert_threshold and (current_time - last_alert_time) >= alert_threshold:
                    # 发送通知
                    run_time_str = self._format_time(run_time)
                    self.notifier.send_process_notification(process_name, run_time_str)

                    # 调用外部回调（如推送到 Web）
                    if self.on_alert:
                        try:
                            self.on_alert(process_name, run_time_str)
                        except Exception:
                            pass

                    # 更新上次提醒时间
                    self.last_alert_times[process_name] = current_time
        except Exception as e:
            pass
    
    def _format_time(self, seconds):
        """格式化时间"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        
        parts = []
        if hours > 0:
            parts.append(f"{hours}小时")
        if minutes > 0:
            parts.append(f"{minutes}分钟")
        
        return "".join(parts) if parts else "小于1分钟"