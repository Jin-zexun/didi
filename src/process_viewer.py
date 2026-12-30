#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
进程查看器模块 - 显示电脑进程的启动时间
"""

import tkinter as tk
from tkinter import ttk, messagebox
import psutil
import time
from datetime import datetime

class ProcessViewer:
    """进程查看器类"""
    
    def __init__(self, parent, monitor_manager=None):
        """
        初始化进程查看器
        
        Args:
            parent: 父窗口
            monitor_manager: 进程监控管理器
        """
        self.parent = parent
        self.monitor_manager = monitor_manager
        self.dialog = None
        self.processes = []
        self.process_tree = None
        self._all_process_list = []
        
        self.setup_ui()
    
    def setup_ui(self):
        """设置UI界面"""
        self.dialog = tk.Toplevel(self.parent)
        self.dialog.title("进程启动时间查看器")
        self.dialog.geometry("850x550")
        self.dialog.resizable(True, True)
        self.dialog.transient(self.parent)
        self.dialog.grab_set()
        
        # 设置窗口居中显示
        self.dialog.update_idletasks()
        x = (self.dialog.winfo_screenwidth() - self.dialog.winfo_width()) // 2
        y = (self.dialog.winfo_screenheight() - self.dialog.winfo_height()) // 2
        self.dialog.geometry(f"+{x}+{y}")
        
        # 设置ttk样式为楷体并美化
        self.style = ttk.Style()
        self.style.configure("KaiTi.TButton", font=("楷体", 11), padding=5)
        self.style.map("KaiTi.TButton",
                       background=[('active', '#e8f4f8'), ('pressed', '#d0e8f0')],
                       foreground=[('active', 'dark blue')])
        self.style.configure("KaiTi.TCheckbutton", font=("楷体", 11))
        self.style.configure("KaiTi.TLabelframe", font=("楷体", 11), background="#f5f8fa")
        self.style.configure("KaiTi.TLabelframe.Label", font=("楷体", 11, "bold"), foreground="#1a5276")
        
        # 设置对话框背景
        self.dialog.configure(bg="#f0f4f8")
        
        # 标题
        title_label = tk.Label(
            self.dialog,
            text="📊 进程启动时间查看器",
            font=("楷体", 16, "bold"),
            fg="dark blue",
            bg="#f0f4f8"
        )
        title_label.pack(pady=(15, 10))
        
        # 选项框架
        options_frame = ttk.LabelFrame(self.dialog, text="显示选项", padding=10, style="KaiTi.TLabelframe")
        options_frame.pack(pady=(0, 10), fill="x")
        
        # 隐藏系统进程选项（默认开启）
        self.hide_system_var = tk.BooleanVar(value=True)
        hide_system_check = ttk.Checkbutton(
            options_frame,
            text="隐藏系统进程",
            variable=self.hide_system_var,
            command=self.refresh_processes,
            style="KaiTi.TCheckbutton"
        )
        hide_system_check.pack(side="left", padx=10)
        
        # 合并同名进程选项（默认开启）
        self.merge_same_name_var = tk.BooleanVar(value=True)
        merge_same_name_check = ttk.Checkbutton(
            options_frame,
            text="合并同名进程（显示运行时间最长的）",
            variable=self.merge_same_name_var,
            command=self.refresh_processes,
            style="KaiTi.TCheckbutton"
        )
        merge_same_name_check.pack(side="left", padx=10)
        
        # 按钮框架
        button_frame = ttk.Frame(self.dialog)
        button_frame.pack(pady=(0, 10))
        
        # 刷新按钮
        refresh_button = ttk.Button(
            button_frame,
            text="🔄 刷新进程列表",
            command=self.refresh_processes,
            width=15,
            style="KaiTi.TButton"
        )
        refresh_button.pack(side="left", padx=5)
        
        # 进程监控按钮
        monitor_button = ttk.Button(
            button_frame,
            text="👁 进程监控",
            command=self.open_monitor_config,
            width=15,
            style="KaiTi.TButton"
        )
        monitor_button.pack(side="left", padx=5)
        
        # 搜索框架
        search_frame = ttk.Frame(self.dialog)
        search_frame.pack(pady=(0, 5), fill="x", padx=20)
        
        search_label = tk.Label(search_frame, text="🔍 搜索:", font=("楷体", 11), bg="#f0f4f8")
        search_label.pack(side="left", padx=(0, 5))
        
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self.filter_process_list())
        search_entry = ttk.Entry(search_frame, textvariable=self.search_var, font=("楷体", 11), width=30)
        search_entry.pack(side="left")
        
        self.search_count_label = tk.Label(search_frame, text="", font=("楷体", 10), fg="gray", bg="#f0f4f8")
        self.search_count_label.pack(side="left", padx=10)
        
        # 进程列表框架
        tree_frame = ttk.Frame(self.dialog)
        tree_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        # 创建进程列表
        columns = ("pid", "name", "create_time", "run_time")
        self.process_tree = ttk.Treeview(tree_frame, columns=columns, show="headings")
        
        # 设置列标题
        self.process_tree.heading("pid", text="进程ID")
        self.process_tree.heading("name", text="进程名称")
        self.process_tree.heading("create_time", text="启动时间")
        self.process_tree.heading("run_time", text="运行时间")
        
        # 设置列宽度
        self.process_tree.column("pid", width=80, anchor="center")
        self.process_tree.column("name", width=300, anchor="w")
        self.process_tree.column("create_time", width=150, anchor="center")
        self.process_tree.column("run_time", width=120, anchor="center")
        
        # 添加滚动条
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.process_tree.yview)
        self.process_tree.configure(yscroll=scrollbar.set)
        
        scrollbar.pack(side="right", fill="y")
        self.process_tree.pack(side="left", fill="both", expand=True)
        
        # 状态标签
        self.status_label = tk.Label(
            self.dialog,
            text="就绪",
            font=("楷体", 9),
            fg="blue"
        )
        self.status_label.pack(pady=10)
        
        # 初始加载进程列表
        self.refresh_processes()
    
    def refresh_processes(self):
        """刷新进程列表"""
        try:
            self.status_label.config(text="正在加载进程信息...", fg="blue")
            self.dialog.update()
            
            # 清空现有列表
            for item in self.process_tree.get_children():
                self.process_tree.delete(item)
            
            # 获取所有进程
            self.processes = []
            current_time = time.time()
            
            # 批量获取进程信息，提高速度
            process_list = []
            
            for proc in psutil.process_iter(['pid', 'name', 'create_time']):
                try:
                    # 获取进程信息
                    info = proc.info
                    pid = info['pid']
                    name = info['name']
                    create_time = info['create_time']
                    
                    # 检查是否是系统进程
                    if self.hide_system_var.get():
                        # 系统进程判断规则：
                        # 1. PID <= 1000（Windows系统进程通常PID较小）
                        # 2. 进程名称包含system、service、svchost等关键词
                        if pid <= 1000 or any(keyword in name.lower() for keyword in ['system', 'service', 'svchost', 'winlogon', 'csrss', 'smss']):
                            continue
                    
                    # 格式化启动时间
                    create_time_str = datetime.fromtimestamp(create_time).strftime('%Y-%m-%d %H:%M:%S')
                    
                    # 计算运行时间
                    run_time_seconds = current_time - create_time
                    run_time_str = self.format_run_time(run_time_seconds)
                    
                    process_list.append({
                        'pid': pid,
                        'name': name,
                        'create_time': create_time,
                        'create_time_str': create_time_str,
                        'run_time_seconds': run_time_seconds,
                        'run_time_str': run_time_str
                    })
                    
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    continue
            
            # 合并同名进程
            if self.merge_same_name_var.get():
                merged_processes = {}
                for proc in process_list:
                    name = proc['name']
                    if name not in merged_processes or proc['run_time_seconds'] > merged_processes[name]['run_time_seconds']:
                        merged_processes[name] = proc
                process_list = list(merged_processes.values())
            
            # 按运行时间降序排序
            process_list.sort(key=lambda x: x['run_time_seconds'], reverse=True)
            
            # 添加到列表
            self._all_process_list = process_list
            self._populate_tree(process_list)
            
            total_count = len(self._all_process_list)
            self.search_count_label.config(text=f"共 {total_count} 个进程")
            
        except Exception as e:
            self.status_label.config(text=f"加载失败: {str(e)}", fg="red")
            messagebox.showerror("错误", f"加载进程信息失败: {str(e)}")
    
    def format_run_time(self, seconds):
        """格式化运行时间为可读字符串"""
        days = int(seconds // 86400)
        hours = int((seconds % 86400) // 3600)
        minutes = int((seconds % 3600) // 60)
        
        parts = []
        if days > 0:
            parts.append(f"{days}天")
        if hours > 0:
            parts.append(f"{hours}时")
        if minutes > 0:
            parts.append(f"{minutes}分")
        
        if not parts:
            return "<1分钟"
        
        return "".join(parts)
    
    def _populate_tree(self, process_list):
        """将进程列表填充到 treeview"""
        for item in self.process_tree.get_children():
            self.process_tree.delete(item)
        for proc in process_list:
            self.process_tree.insert(
                '', tk.END,
                values=(proc['pid'], proc['name'], proc['create_time_str'], proc['run_time_str'])
            )
        self.status_label.config(text=f"显示 {len(process_list)} 个进程", fg="green")
    
    def filter_process_list(self):
        """根据搜索关键词模糊筛选进程列表"""
        keyword = self.search_var.get().strip().lower()
        if not keyword:
            self._populate_tree(self._all_process_list)
            self.search_count_label.config(text=f"共 {len(self._all_process_list)} 个进程")
            return
        filtered = [p for p in self._all_process_list if keyword in p['name'].lower()]
        self._populate_tree(filtered)
        self.search_count_label.config(text=f"搜索 \"{self.search_var.get().strip()}\" · {len(filtered)}/{len(self._all_process_list)} 个进程")
    
    def open_monitor_config(self):
        """打开进程监控配置窗口"""
        if self.monitor_manager:
            MonitorConfigDialog(self.dialog, self.monitor_manager, self.get_current_process_names())
    
    def get_current_process_names(self):
        """获取当前显示的进程名称列表"""
        names = []
        for item in self.process_tree.get_children():
            values = self.process_tree.item(item)['values']
            if values and len(values) > 1:
                names.append(values[1])
        return names
    
    def show(self):
        """显示进程查看器"""
        self.dialog.wait_window()
        return True


class MonitorConfigDialog:
    """进程监控配置对话框"""
    
    def __init__(self, parent, monitor_manager, process_names):
        """
        初始化监控配置对话框
        
        Args:
            parent: 父窗口
            monitor_manager: 进程监控管理器
            process_names: 当前进程名称列表
        """
        self.parent = parent
        self.monitor_manager = monitor_manager
        self.process_names = process_names
        
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("进程监控配置")
        self.dialog.geometry("550x550")
        self.dialog.resizable(True, True)
        self.dialog.transient(parent)
        
        # 设置窗口居中显示
        self.dialog.update_idletasks()
        x = (self.dialog.winfo_screenwidth() - self.dialog.winfo_width()) // 2
        y = (self.dialog.winfo_screenheight() - self.dialog.winfo_height()) // 2
        self.dialog.geometry(f"+{x}+{y}")
        
        # 设置样式
        self.style = ttk.Style()
        self.style.configure("KaiTi.TButton", font=("楷体", 11), padding=5)
        self.style.configure("KaiTi.TCheckbutton", font=("楷体", 11))
        self.style.configure("KaiTi.TLabelframe", font=("楷体", 11), background="#f5f8fa")
        self.style.configure("KaiTi.TLabelframe.Label", font=("楷体", 11, "bold"), foreground="#1a5276")
        
        self.dialog.configure(bg="#f0f4f8")
        
        self.setup_ui()
    
    def setup_ui(self):
        """设置UI界面"""
        # 标题
        title_label = tk.Label(
            self.dialog,
            text="👁 进程监控配置",
            font=("楷体", 16, "bold"),
            fg="dark blue",
            bg="#f0f4f8"
        )
        title_label.pack(pady=(15, 10))
        
        # 时间阈值设置
        threshold_frame = ttk.LabelFrame(self.dialog, text="提醒时间设置", padding=10, style="KaiTi.TLabelframe")
        threshold_frame.pack(pady=(0, 10), fill="x", padx=20)
        
        threshold_label = tk.Label(threshold_frame, text="监控阈值（分钟）:", font=("楷体", 11))
        threshold_label.pack(side="left", padx=5)
        
        self.threshold_var = tk.IntVar(value=self.monitor_manager.get_threshold_minutes())
        threshold_entry = ttk.Entry(threshold_frame, textvariable=self.threshold_var, width=10, font=("楷体", 11))
        threshold_entry.pack(side="left", padx=5)
        
        save_threshold_btn = ttk.Button(
            threshold_frame,
            text="保存设置",
            command=self.save_threshold,
            style="KaiTi.TButton"
        )
        save_threshold_btn.pack(side="left", padx=10)
        
        # 进程列表框架
        process_frame = ttk.LabelFrame(self.dialog, text="选择要监控的进程", padding=10, style="KaiTi.TLabelframe")
        process_frame.pack(pady=(0, 10), fill="both", expand=True, padx=20)
        
        # 滚动框架
        scroll_frame = ttk.Frame(process_frame)
        scroll_frame.pack(fill="both", expand=True)
        
        # 进程列表
        self.check_vars = {}
        self.process_canvas = tk.Canvas(scroll_frame, bg="#f5f8fa")
        self.process_canvas.pack(side="left", fill="both", expand=True)
        
        self.process_listbox = tk.Frame(self.process_canvas, bg="#f5f8fa")
        self.process_canvas.create_window((0, 0), window=self.process_listbox, anchor="nw")
        
        # 添加滚动条
        scrollbar = ttk.Scrollbar(scroll_frame, orient="vertical", command=self.process_canvas.yview)
        scrollbar.pack(side="right", fill="y")
        self.process_canvas.configure(yscrollcommand=scrollbar.set)
        
        # 创建进程选择项
        self.create_process_checkboxes()
        
        # 绑定滚动事件
        self.process_listbox.bind("<Configure>", lambda e: self.process_canvas.configure(scrollregion=self.process_canvas.bbox("all")))
        
        # 绑定鼠标滚轮事件
        self.process_canvas.bind("<MouseWheel>", self.on_mouse_wheel)
        
        # 操作按钮
        button_frame = ttk.Frame(self.dialog)
        button_frame.pack(pady=(0, 10))
        
        select_all_btn = ttk.Button(
            button_frame,
            text="全选",
            command=self.select_all,
            width=10,
            style="KaiTi.TButton"
        )
        select_all_btn.pack(side="left", padx=5)
        
        deselect_all_btn = ttk.Button(
            button_frame,
            text="全不选",
            command=self.deselect_all,
            width=10,
            style="KaiTi.TButton"
        )
        deselect_all_btn.pack(side="left", padx=5)
        
        save_btn = ttk.Button(
            button_frame,
            text="保存监控",
            command=self.save_monitor,
            width=10,
            style="KaiTi.TButton"
        )
        save_btn.pack(side="left", padx=5)
        
        close_btn = ttk.Button(
            button_frame,
            text="关闭",
            command=self.dialog.destroy,
            width=10,
            style="KaiTi.TButton"
        )
        close_btn.pack(side="left", padx=5)
        
        # 已监控进程提示
        monitored_count = len(self.monitor_manager.get_monitored_processes())
        hint_label = tk.Label(
            self.dialog,
            text=f"已监控 {monitored_count} 个进程",
            font=("楷体", 10),
            fg="gray",
            bg="#f0f4f8"
        )
        hint_label.pack(pady=10)
    
    def create_process_checkboxes(self):
        """创建进程复选框"""
        monitored = self.monitor_manager.get_monitored_processes()
        for name in sorted(self.process_names):
            var = tk.BooleanVar(value=name in monitored)
            self.check_vars[name] = var
            
            cb = ttk.Checkbutton(
                self.process_listbox,
                text=name,
                variable=var,
                style="KaiTi.TCheckbutton"
            )
            cb.pack(anchor="w", padx=5)
    
    def select_all(self):
        """全选"""
        for var in self.check_vars.values():
            var.set(True)
    
    def deselect_all(self):
        """全不选"""
        for var in self.check_vars.values():
            var.set(False)
    
    def save_threshold(self):
        """保存阈值设置"""
        try:
            minutes = self.threshold_var.get()
            if minutes > 0:
                self.monitor_manager.set_threshold(minutes)
                messagebox.showinfo("成功", f"阈值已设置为 {minutes} 分钟")
            else:
                messagebox.showwarning("警告", "请输入大于0的数值")
        except ValueError:
            messagebox.showwarning("警告", "请输入有效的数字")
        except Exception as e:
            messagebox.showerror("保存失败", f"保存阈值时出错:\n{str(e)}")
    
    def save_monitor(self):
        """保存监控设置"""
        try:
            # 收集选中的进程并一次性替换保存
            selected = [name for name, var in self.check_vars.items() if var.get()]
            self.monitor_manager.set_monitored_processes(selected)

            messagebox.showinfo("成功", f"已设置监控 {len(selected)} 个进程")
            self.dialog.destroy()
        except Exception as e:
            messagebox.showerror("保存失败", f"保存监控配置时出错:\n{str(e)}")
    
    def on_mouse_wheel(self, event):
        """处理鼠标滚轮事件"""
        # Windows系统使用event.delta，Linux/Mac使用event.num
        if hasattr(event, 'delta'):
            # Windows系统
            self.process_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        else:
            # Linux/Mac系统
            if event.num == 4:
                self.process_canvas.yview_scroll(-1, "units")
            elif event.num == 5:
                self.process_canvas.yview_scroll(1, "units")