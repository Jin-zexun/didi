#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
didi - 主入口文件
支持单实例运行检测
"""

import sys
import os
import platform

# 只在非Windows平台上导入fcntl
if platform.system() != 'Windows':
    import fcntl

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src import SystemInfo, Notifier, MainWindow, QuoteManager

def check_single_instance():
    """检查程序是否已经在运行"""
    # 创建锁文件路径
    lock_file_path = os.path.join(
        os.path.dirname(__file__), 
        'instance.lock'
    )
    
    # 尝试创建锁文件
    try:
        # 打开文件（不存在则创建）
        lock_file = open(lock_file_path, 'w')
        
        if platform.system() == 'Windows':
            # Windows平台使用不同的锁定方式
            import msvcrt
            try:
                # 尝试锁定文件
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
                # 如果成功，保存文件对象引用，防止被垃圾回收
                sys.lock_file = lock_file
                return True
            except Exception:
                # 文件已被锁定，说明程序已在运行
                lock_file.close()
                return False
        else:
            # Unix/Linux平台使用fcntl
            try:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                sys.lock_file = lock_file
                return True
            except BlockingIOError:
                lock_file.close()
                return False
                
    except Exception as e:
        print(f"[警告] 无法创建锁文件: {e}")
        return True  # 如果无法创建锁，允许启动

def show_already_running_message():
    """显示程序已在运行的提示"""
    try:
        import tkinter as tk
        from tkinter import messagebox
        
        # 创建隐藏的根窗口
        root = tk.Tk()
        root.withdraw()
        
        # 显示提示消息
        messagebox.showinfo(
            "didi",
            "程序已经在运行中！\n\n请查看系统托盘区域。"
        )
        
        root.destroy()
    except Exception:
        # 如果tkinter不可用，显示命令行提示
        print("[提示] 程序已经在运行中！请查看系统托盘区域。")

def main():
    """主函数"""
    # 检查单实例
    if not check_single_instance():
        show_already_running_message()
        sys.exit(0)
    
    print("=" * 50)
    print("didi - 主入口")
    print("=" * 50)
    print("正在初始化...")
    
    try:
        # 创建系统信息对象
        print("[初始化] 系统信息模块...")
        system_info = SystemInfo()
        print(f"[成功] 开机时间: {system_info.format_boot_time()}")
        
        # 创建语录管理器
        print("[初始化] 语录模块...")
        quote_manager = QuoteManager()
        print(f"[成功] 语录: {len(quote_manager.get_quotes())} 条")

        # 创建通知器对象
        print("[初始化] 通知器模块...")
        notifier = Notifier(quote_manager=quote_manager)
        notify_method = "系统托盘" if notifier.is_system_tray_available() else "消息框"
        print(f"[成功] 通知方式: {notify_method}")
        
        # 创建主窗口
        print("[初始化] 主窗口...")
        app = MainWindow(system_info, notifier, quote_manager=quote_manager)
        print(f"[成功] 托盘支持: {'是' if app.tray_available else '否'}")
        
        # 运行程序
        print("[启动] didi...")
        print("[提示] 程序正在运行，请查看系统托盘")
        
        # 根据设置决定是否显示主窗口
        try:
            import json
            
            # 使用绝对路径加载设置文件
            settings_path = os.path.join(os.path.dirname(__file__), 'settings.json')
            
            if os.path.exists(settings_path):
                with open(settings_path, 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                
                if not settings.get('show_on_startup', True):
                    # 最小化到托盘
                    app.minimize_to_tray()
        except Exception as e:
            print(f"加载设置时出错: {e}")
        
        app.run()
        
        print("[退出] 程序正常退出")
        
    except Exception as e:
        # 打印详细错误信息
        print(f"[错误] 启动失败: {e}")
        import traceback
        traceback.print_exc()
        input("按回车键退出...")
        sys.exit(1)

if __name__ == "__main__":
    main()