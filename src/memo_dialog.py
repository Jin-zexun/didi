#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
备忘设置对话框模块 - 支持自定义备忘内容和时间设置
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, timedelta
import time

class MemoDialog:
    """备忘设置对话框类"""
    
    def __init__(self, parent, memo_manager, memo_data=None):
        """
        初始化备忘设置对话框
        
        Args:
            parent: 父窗口
            memo_manager: 备忘管理器实例
            memo_data: 要编辑的备忘数据（None表示新建）
        """
        self.parent = parent
        self.memo_manager = memo_manager
        self.memo_data = memo_data
        self.result = None
        
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("设置备忘" if memo_data else "新建备忘")
        self.dialog.geometry("520x650")
        self.dialog.resizable(True, True)
        if parent:
            self.dialog.transient(parent)
            self.dialog.grab_set()
        
        # 保存一个可用的窗口用于 wait_window（parent 可能为 None）
        self._wait_root = parent if parent else self.dialog
        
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
        self.style.configure("KaiTi.TLabelframe", font=("楷体", 11), background="#f5f8fa")
        self.style.configure("KaiTi.TLabelframe.Label", font=("楷体", 11, "bold"), foreground="#1a5276")
        
        # 设置对话框背景
        self.dialog.configure(bg="#f0f4f8")
        
        self.setup_ui()
    
    def setup_ui(self):
        """设置UI界面"""
        # 主容器框架，确保按钮始终可见
        main_frame = ttk.Frame(self.dialog)
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        # 标题输入
        tk.Label(main_frame, text="备忘标题:", font=("楷体", 12, "bold")).pack(pady=(0, 5), anchor="w")
        self.title_entry = ttk.Entry(main_frame, width=40, font=("楷体", 11))
        self.title_entry.pack(pady=(0, 15), fill="x")
        
        # 内容输入
        tk.Label(main_frame, text="备忘内容:", font=("楷体", 12, "bold")).pack(pady=(0, 5), anchor="w")
        
        # 内容区域使用固定高度，确保按钮可见
        content_frame = ttk.Frame(main_frame)
        content_frame.pack(fill="both", expand=True, pady=(0, 15))
        
        self.content_text = tk.Text(content_frame, width=40, height=6, font=("楷体", 11), wrap="word")
        scrollbar = ttk.Scrollbar(content_frame, orient="vertical", command=self.content_text.yview)
        self.content_text.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side="right", fill="y")
        self.content_text.pack(side="left", fill="both", expand=True)

        # 周期设置
        recurrence_frame = ttk.LabelFrame(main_frame, text="🔄 重复周期", padding=10, style="KaiTi.TLabelframe")
        recurrence_frame.pack(fill="x", pady=(0, 15))

        self.recurrence_var = tk.StringVar(value="none")
        recurrence_options = ttk.Frame(recurrence_frame)
        recurrence_options.pack(fill="x")
        tk.Radiobutton(recurrence_options, text="不重复", variable=self.recurrence_var,
                       value="none", font=("楷体", 10), bg="#f5f8fa").pack(side="left", padx=5)
        tk.Radiobutton(recurrence_options, text="每天", variable=self.recurrence_var,
                       value="daily", font=("楷体", 10), bg="#f5f8fa").pack(side="left", padx=5)
        tk.Radiobutton(recurrence_options, text="每周", variable=self.recurrence_var,
                       value="weekly", font=("楷体", 10), bg="#f5f8fa").pack(side="left", padx=5)
        tk.Radiobutton(recurrence_options, text="每月", variable=self.recurrence_var,
                       value="monthly", font=("楷体", 10), bg="#f5f8fa").pack(side="left", padx=5)
        tk.Radiobutton(recurrence_options, text="每年", variable=self.recurrence_var,
                       value="yearly", font=("楷体", 10), bg="#f5f8fa").pack(side="left", padx=5)

        # 提醒时间设置
        time_frame = ttk.LabelFrame(main_frame, text="📅 提醒时间设置", padding=10, style="KaiTi.TLabelframe")
        time_frame.pack(fill="x", pady=(0, 15))
        
        # 日期和时间选择
        datetime_frame = ttk.Frame(time_frame)
        datetime_frame.pack(fill="x", pady=5)
        
        # 日期选择
        date_label = tk.Label(datetime_frame, text="日期:", font=("楷体", 10))
        date_label.grid(row=0, column=0, padx=(0, 10), sticky="w")
        
        self.year_var = tk.StringVar(value=str(datetime.now().year))
        self.month_var = tk.StringVar(value=str(datetime.now().month))
        self.day_var = tk.StringVar(value=str(datetime.now().day))
        
        ttk.Entry(datetime_frame, textvariable=self.year_var, width=6, font=("楷体", 10)).grid(row=0, column=1, padx=2)
        tk.Label(datetime_frame, text="年", font=("楷体", 9)).grid(row=0, column=2, padx=2)
        ttk.Entry(datetime_frame, textvariable=self.month_var, width=4, font=("楷体", 10)).grid(row=0, column=3, padx=2)
        tk.Label(datetime_frame, text="月", font=("楷体", 9)).grid(row=0, column=4, padx=2)
        ttk.Entry(datetime_frame, textvariable=self.day_var, width=4, font=("楷体", 10)).grid(row=0, column=5, padx=2)
        tk.Label(datetime_frame, text="日", font=("楷体", 9)).grid(row=0, column=6, padx=2)
        
        # 时间选择
        time_label = tk.Label(datetime_frame, text="时间:", font=("楷体", 10))
        time_label.grid(row=1, column=0, padx=(0, 10), sticky="w", pady=(8, 0))
        
        self.hour_var = tk.StringVar(value=str(datetime.now().hour))
        self.minute_var = tk.StringVar(value=str(datetime.now().minute))
        
        ttk.Entry(datetime_frame, textvariable=self.hour_var, width=4, font=("楷体", 10)).grid(row=1, column=1, padx=2, pady=(8, 0))
        tk.Label(datetime_frame, text="时", font=("楷体", 9)).grid(row=1, column=2, padx=2, pady=(8, 0))
        ttk.Entry(datetime_frame, textvariable=self.minute_var, width=4, font=("楷体", 10)).grid(row=1, column=3, padx=2, pady=(8, 0))
        tk.Label(datetime_frame, text="分", font=("楷体", 9)).grid(row=1, column=4, padx=2, pady=(8, 0))
        
        # 当前时间提示
        current_time_label = tk.Label(datetime_frame, text=f"当前时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}", 
                                     font=("楷体", 8), fg="gray")
        current_time_label.grid(row=1, column=5, columnspan=2, padx=(10, 0), pady=(8, 0), sticky="w")
        
        # 快速设置按钮
        quick_frame = ttk.Frame(time_frame)
        quick_frame.pack(fill="x", pady=(8, 0))
        
        tk.Label(quick_frame, text="快速设置", font=("楷体", 9)).pack(side="left", padx=(0, 10))
        
        ttk.Button(quick_frame, text="5分钟后", command=lambda: self.set_quick_time(5), width=8, style="KaiTi.TButton").pack(side="left", padx=2)
        ttk.Button(quick_frame, text="30分钟后", command=lambda: self.set_quick_time(30), width=8, style="KaiTi.TButton").pack(side="left", padx=2)
        ttk.Button(quick_frame, text="1小时后", command=lambda: self.set_quick_time(60), width=8, style="KaiTi.TButton").pack(side="left", padx=2)
        ttk.Button(quick_frame, text="明天此时", command=lambda: self.set_quick_time(24*60), width=8, style="KaiTi.TButton").pack(side="left", padx=2)
        
        # 按钮框架 - 固定在底部，确保始终可见
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill="x", pady=(20, 0))
        
        # 使用更明显的按钮
        ttk.Button(button_frame, text="确定保存", command=self.on_confirm, width=15, style="KaiTi.TButton").grid(row=0, column=0, padx=10)
        ttk.Button(button_frame, text="取消", command=self.on_cancel, width=15, style="KaiTi.TButton").grid(row=0, column=1, padx=10)
        
        # 设置按钮框架居中
        button_frame.grid_columnconfigure(0, weight=1)
        button_frame.grid_columnconfigure(1, weight=1)
        
        # 设置默认焦点到标题输入框
        self.title_entry.focus_set()
        
        # 绑定回车键到确定按钮
        self.dialog.bind('<Return>', lambda event: self.on_confirm())
        
        # 如果是编辑模式，填充现有数据
        if self.memo_data:
            self.fill_existing_data()
    
    def fill_existing_data(self):
        """填充现有备忘数据"""
        if not self.memo_data:
            return
        
        # 填充标题和内容
        self.title_entry.insert(0, self.memo_data.get('title', ''))
        self.content_text.insert("1.0", self.memo_data.get('content', ''))
        
        # 填充时间
        reminder_time = self.memo_data.get('reminder_time', time.time())
        reminder_dt = datetime.fromtimestamp(reminder_time)
        
        self.year_var.set(str(reminder_dt.year))
        self.month_var.set(str(reminder_dt.month))
        self.day_var.set(str(reminder_dt.day))
        self.hour_var.set(str(reminder_dt.hour))
        self.minute_var.set(str(reminder_dt.minute))

        # 填充周期
        rec = self.memo_data.get('recurrence', 'none')
        if rec:
            self.recurrence_var.set(rec)
    
    def set_quick_time(self, minutes: int):
        """快速设置提醒时间"""
        target_time = datetime.now() + timedelta(minutes=minutes)
        
        self.year_var.set(str(target_time.year))
        self.month_var.set(str(target_time.month))
        self.day_var.set(str(target_time.day))
        self.hour_var.set(str(target_time.hour))
        self.minute_var.set(str(target_time.minute))
    
    def get_reminder_time(self) -> float:
        """获取提醒时间（时间戳）"""
        try:
            year = int(self.year_var.get())
            month = int(self.month_var.get())
            day = int(self.day_var.get())
            hour = int(self.hour_var.get())
            minute = int(self.minute_var.get())
            
            # 验证日期有效性
            reminder_dt = datetime(year, month, day, hour, minute)
            
            # 检查是否在过去
            if reminder_dt < datetime.now():
                messagebox.showwarning("时间错误", "提醒时间不能在过去！")
                return None
            
            return reminder_dt.timestamp()
            
        except ValueError:
            messagebox.showerror("输入错误", "请输入有效的日期和时间！")
            return None
    
    def on_confirm(self):
        """确认按钮点击事件"""
        title = self.title_entry.get().strip()
        content = self.content_text.get("1.0", "end-1c").strip()
        reminder_time = self.get_reminder_time()
        
        if not title:
            messagebox.showwarning("输入错误", "请输入备忘标题！")
            return
        
        if not content:
            messagebox.showwarning("输入错误", "请输入备忘内容！")
            return
        
        if reminder_time is None:
            return

        # 获取周期设置
        recurrence = self.recurrence_var.get()
        if recurrence == 'none':
            recurrence = None

        # 创建或更新备忘
        if self.memo_data:
            # 更新现有备忘（重置 notified 以便检查线程能再次检测）
            success = self.memo_manager.update_memo(
                self.memo_data['id'],
                title=title,
                content=content,
                reminder_time=reminder_time,
                postpone_time=reminder_time,
                notified=False,
                recurrence=recurrence,
                snooze_until=None
            )
            if success:
                self.result = "updated"
            else:
                messagebox.showerror("错误", "更新备忘失败")
                return
        else:
            # 创建新备忘
            memo = self.memo_manager.create_memo(title, content, reminder_time, recurrence=recurrence)
            if memo:
                self.result = "created"
            else:
                messagebox.showerror("错误", "创建备忘失败")
                return
        
        self.dialog.destroy()
    
    def on_cancel(self):
        """取消按钮点击事件"""
        self.result = "cancelled"
        self.dialog.destroy()
    
    def show(self):
        """显示对话框并等待结果"""
        if self._wait_root:
            self._wait_root.wait_window(self.dialog)
        return self.result