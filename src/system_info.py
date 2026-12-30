#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
系统信息模块
用于获取系统硬件、软件和性能信息
"""

import platform
import psutil
import time
from datetime import datetime

class SystemInfo:
    """系统信息收集类"""
    
    def __init__(self):
        self.os_info = platform.uname()
        self.cpu_count = psutil.cpu_count(logical=True)
        self.cpu_count_physical = psutil.cpu_count(logical=False)
        
    def get_os_info(self):
        """获取操作系统信息"""
        return {
            'system': self.os_info.system,
            'node': self.os_info.node,
            'release': self.os_info.release,
            'version': self.os_info.version,
            'machine': self.os_info.machine,
            'processor': self.os_info.processor
        }
    
    def get_cpu_info(self):
        """获取CPU信息"""
        cpu_percent = psutil.cpu_percent(interval=0.1, percpu=True)
        cpu_freq = psutil.cpu_freq()
        
        return {
            'count': self.cpu_count,
            'count_physical': self.cpu_count_physical,
            'percent': cpu_percent,
            'freq_current': cpu_freq.current if cpu_freq else 0,
            'freq_min': cpu_freq.min if cpu_freq else 0,
            'freq_max': cpu_freq.max if cpu_freq else 0
        }
    
    def get_memory_info(self):
        """获取内存信息"""
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        
        return {
            'total': mem.total,
            'available': mem.available,
            'used': mem.used,
            'percent': mem.percent,
            'swap_total': swap.total,
            'swap_used': swap.used,
            'swap_percent': swap.percent
        }
    
    def get_disk_info(self):
        """获取磁盘信息"""
        disk_partitions = psutil.disk_partitions()
        disk_usage = {}
        
        for partition in disk_partitions:
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                disk_usage[partition.device] = {
                    'mountpoint': partition.mountpoint,
                    'fstype': partition.fstype,
                    'total': usage.total,
                    'used': usage.used,
                    'free': usage.free,
                    'percent': usage.percent
                }
            except PermissionError:
                continue
        
        return disk_usage
    
    def get_network_info(self):
        """获取网络信息"""
        net_io = psutil.net_io_counters()
        net_connections = psutil.net_connections()
        
        return {
            'bytes_sent': net_io.bytes_sent,
            'bytes_recv': net_io.bytes_recv,
            'packets_sent': net_io.packets_sent,
            'packets_recv': net_io.packets_recv,
            'errin': net_io.errin,
            'errout': net_io.errout,
            'dropin': net_io.dropin,
            'dropout': net_io.dropout,
            'connections_count': len(net_connections)
        }
    
    def get_boot_time(self):
        """获取系统开机时间"""
        return psutil.boot_time()
    
    def format_boot_time(self):
        """格式化开机时间为可读字符串"""
        boot_time = self.get_boot_time()
        boot_datetime = datetime.fromtimestamp(boot_time)
        return boot_datetime.strftime("%Y-%m-%d %H:%M:%S")
    
    def get_uptime(self):
        """获取系统运行时间（秒）"""
        return time.time() - self.get_boot_time()
    
    def format_uptime(self):
        """格式化运行时间为可读字符串"""
        uptime = self.get_uptime()
        days = int(uptime // 86400)
        hours = int((uptime % 86400) // 3600)
        minutes = int((uptime % 3600) // 60)
        seconds = int(uptime % 60)
        
        parts = []
        if days > 0:
            parts.append(f"{days}天")
        if hours > 0:
            parts.append(f"{hours}时")
        if minutes > 0:
            parts.append(f"{minutes}分")
        parts.append(f"{seconds}秒")
        
        return "".join(parts)
    
    def get_system_status(self):
        """获取完整系统状态"""
        return {
            'os': self.get_os_info(),
            'cpu': self.get_cpu_info(),
            'memory': self.get_memory_info(),
            'disk': self.get_disk_info(),
            'network': self.get_network_info(),
            'boot_time': self.get_boot_time(),
            'timestamp': time.time()
        }
