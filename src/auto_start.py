#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
开机自启动工具模块
"""

import os
import sys
import winreg

class AutoStartManager:
    """开机自启动管理器"""
    
    def __init__(self):
        self.app_name = "didi"
        self.reg_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    
    def is_auto_start_enabled(self):
        """检查是否已启用开机自启动"""
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.reg_path, 0, winreg.KEY_READ)
            value, _ = winreg.QueryValueEx(key, self.app_name)
            winreg.CloseKey(key)
            return True if value else False
        except FileNotFoundError:
            return False
        except Exception:
            return False
    
    def set_auto_start(self, enable):
        """设置开机自启动"""
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.reg_path, 0, winreg.KEY_WRITE)
            
            if enable:
                # 获取当前脚本路径
                if getattr(sys, 'frozen', False):
                    # 打包后的可执行文件
                    exe_path = sys.executable
                    command = f'"{exe_path}"'
                else:
                    # 开发模式下的脚本路径
                    script_path = os.path.abspath(sys.argv[0])
                    # 获取 Python 解释器路径（使用 pythonw.exe 避免显示命令行窗口）
                    python_exe = sys.executable
                    if python_exe.endswith('python.exe'):
                        python_exe = python_exe.replace('python.exe', 'pythonw.exe')
                    # 构建命令：pythonw.exe "脚本路径"
                    command = f'"{python_exe}" "{script_path}"'
                
                # 添加启动项
                winreg.SetValueEx(key, self.app_name, 0, winreg.REG_SZ, command)
                winreg.CloseKey(key)
                return True
            else:
                # 删除启动项
                try:
                    winreg.DeleteValue(key, self.app_name)
                except FileNotFoundError:
                    pass
                winreg.CloseKey(key)
                return True
        except Exception as e:
            return False