#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通知功能模块
负责发送系统托盘通知和消息框通知
支持通知队列机制，确保所有通知都能显示
"""

import queue
import threading
import time

from .quote_manager import QuoteManager

class Notifier:
    """通知器类 - 支持队列机制"""
    
    # 队列配置
    MAX_QUEUE_SIZE = 10  # 队列最大容量
    NOTIFICATION_DELAY = 10  # 通知间隔（秒），避免系统限制
    
    def __init__(self, quote_manager=None):
        self.toaster = None
        self._init_toaster()

        # 语录管理器（未显式传入时懒创建，保证 Notifier 可独立使用）
        self.quote_manager = quote_manager if quote_manager is not None else QuoteManager()

        # 消息框回调（由主线程注入，避免在 worker 线程跨线程操作 Tk）
        self._messagebox_caller = None
        
        # 初始化通知队列
        self.notification_queue = queue.Queue(maxsize=self.MAX_QUEUE_SIZE)
        self.queue_full_count = 0
        
        # 启动工作线程
        self._start_worker_thread()
    
    def _init_toaster(self):
        """初始化通知器"""
        try:
            from win10toast import ToastNotifier
            self.toaster = ToastNotifier()
        except ImportError:
            pass
    
    def _start_worker_thread(self):
        """启动通知处理工作线程"""
        def worker():
            """队列处理线程"""
            while True:
                try:
                    # 从队列获取通知（阻塞等待）
                    title, message, duration = self.notification_queue.get()
                    
                    # 发送通知
                    self._send_single_notification(title, message, duration)
                    
                    # 通知队列任务完成
                    self.notification_queue.task_done()
                    
                    # 添加通知间隔，避免系统限制
                    time.sleep(self.NOTIFICATION_DELAY)
                    
                except Exception as e:
                    # 处理异常，继续运行
                    time.sleep(1)
        
        # 创建守护线程
        worker_thread = threading.Thread(target=worker, daemon=True)
        worker_thread.start()
    
    def set_messagebox_caller(self, caller):
        """注入消息框回调（在主线程执行），避免 worker 线程跨线程操作 Tk

        Args:
            caller: 可调用对象，签名为 (title, message) -> None
        """
        self._messagebox_caller = caller

    def _show_messagebox(self, title, message):
        """通过主线程回调弹出消息框（若可用），否则降级为控制台输出"""
        if self._messagebox_caller:
            try:
                self._messagebox_caller(title, message)
                return True
            except Exception:
                pass
        # 无主线程回调时，降级为控制台输出，避免跨线程操作 Tk
        print(f"[通知] {title}: {message}")
        return False

    def _send_single_notification(self, title, message, duration=10):
        """发送单个通知（内部方法）"""
        if self.toaster:
            try:
                self.toaster.show_toast(
                    title,
                    message,
                    duration=duration,
                    threaded=True
                )
                return True, "系统托盘通知"
            except Exception:
                pass
        
        # 备用方案：使用消息框
        if self._show_messagebox(title, message):
            return True, "消息框通知"
        return False, "发送失败"
    
    def send_notification(self, title, message, duration=10):
        """发送通知（通过队列）"""
        try:
            # 尝试将通知加入队列
            self.notification_queue.put(
                (title, message, duration),
                block=False  # 非阻塞模式
            )
            
            # 返回队列状态信息
            queue_size = self.notification_queue.qsize()
            return True, f"系统托盘通知 (队列: {queue_size}条)"
            
        except queue.Full:
            # 队列已满
            self.queue_full_count += 1
            
            # 直接使用消息框发送（备用方案）
            if self._show_messagebox(title, message):
                return True, f"消息框通知 (队列已满，已丢弃: {self.queue_full_count}条)"
            return False, f"发送失败(队列已满)"
    
    def send_timer_notification(self, uptime_str):
        """发送定时提醒通知（升级为语录提醒）"""
        return self.send_inspirational_notification(uptime_str)

    def send_inspirational_notification(self, uptime_str=None):
        """发送语录定时提醒（每次随机选取一条语录）

        Args:
            uptime_str: 可选，系统运行时间字符串，附带显示在通知中

        Returns:
            发送结果
        """
        quote = self.quote_manager.get_random_quote()
        if not quote:
            # 语录被全部删除时的兜底文案
            quote = "今天也要元气满满地加油！"
        title = "⏰ 半小时语录提醒"
        if uptime_str:
            message = f"{quote}\n\n💻 电脑已运行 {uptime_str}"
        else:
            message = quote
        return self.send_notification(title, message)

    def send_process_notification(self, process_name, run_time_str):
        """发送进程运行时间提醒（附带随机语录）

        Args:
            process_name: 进程名称
            run_time_str: 进程运行时间字符串

        Returns:
            发送结果
        """
        quote = self.quote_manager.get_random_quote()
        title = "进程运行时间提醒"
        message = f"进程 '{process_name}' 已运行{run_time_str}\n请注意适当休息"
        if quote:
            message += f"\n\n💬 {quote}"
        return self.send_notification(title, message)
    
    def send_test_notification(self):
        """发送测试通知"""
        return self.send_notification("测试通知", "这是一条测试通知")
    
    def is_system_tray_available(self):
        """检查系统托盘通知是否可用"""
        return self.toaster is not None
    
    def get_queue_size(self):
        """获取当前队列大小"""
        return self.notification_queue.qsize()
    
    def get_queue_full_count(self):
        """获取队列已满的次数"""
        return self.queue_full_count