#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
备忘提醒弹窗模块
包含未解决、已解决、推迟三个选项
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

class MemoAlert:
    """备忘提醒弹窗类"""
    
    def __init__(self, parent, memo_manager, memo_data):
        """
        初始化备忘提醒弹窗
        
        Args:
            parent: 父窗口（可为 None）
            memo_manager: 备忘管理器实例
            memo_data: 要提醒的备忘数据
        """
        self.parent = parent
        self.memo_manager = memo_manager
        self.memo_data = memo_data
        self.result = None

        # 立即标记为已通知，防止检查线程重复弹出同一备忘
        self.memo_manager.mark_as_notified(self.memo_data['id'])

        # 判断是否周期性备忘
        # 注意：递推延迟到用户「完成本次」或「关闭弹窗」时才进行，
        # 避免弹窗打开就预递推，导致后续「解决」操作跳过下一期
        self._is_recurring = bool(self.memo_data.get('recurrence'))

        self.alert = tk.Toplevel(parent)
        self.alert.title("备忘提醒")
        self.alert.geometry("480x380")
        self.alert.resizable(False, False)
        if parent:
            self.alert.transient(parent)

        # 设置窗口始终置顶
        self.alert.attributes('-topmost', True)
        self.alert.lift()
        self.alert.focus_force()

        # 禁用关闭按钮，同时确保窗口意外关闭时重置通知状态
        self.alert.protocol("WM_DELETE_WINDOW", self._on_force_close)

        # 保存一个可用的窗口用于 wait_window
        self._wait_root = parent if parent else self.alert
        
        # 设置ttk样式为楷体并美化
        self.style = ttk.Style()
        self.style.configure("KaiTi.TButton", font=("楷体", 11), padding=5)
        self.style.map("KaiTi.TButton",
                       background=[('active', '#e8f4f8'), ('pressed', '#d0e8f0')],
                       foreground=[('active', 'dark blue')])
        self.style.configure("KaiTi.TLabelframe", font=("楷体", 11), background="#f5f8fa")
        self.style.configure("KaiTi.TLabelframe.Label", font=("楷体", 11, "bold"), foreground="#1a5276")
        
        # 设置弹窗背景
        self.alert.configure(bg="#f0f4f8")
        
        self.setup_ui()
    
    def setup_ui(self):
        """设置UI界面"""
        # 标题
        title_label = tk.Label(
            self.alert, 
            text="📅 备忘提醒",
            font=("楷体", 16, "bold"),
            fg="dark blue",
            bg="#f0f4f8"
        )
        title_label.pack(pady=(15, 10))
        
        # 备忘信息框架
        info_frame = ttk.LabelFrame(self.alert, text="备忘信息", padding=10, style="KaiTi.TLabelframe")
        info_frame.pack(pady=10, padx=20, fill="x")
        
        # 标题显示
        title_text = self.memo_data.get('title', '无标题')
        title_display = tk.Label(
            info_frame,
            text=f"标题: {title_text}",
            font=("楷体", 12, "bold"),
            fg="dark green",
            wraplength=350,
            justify="left"
        )
        title_display.pack(anchor="w", pady=(0, 5))
        
        # 内容显示
        content_text = self.memo_data.get('content', '无内容')
        content_display = tk.Label(
            info_frame,
            text=f"内容: {content_text}",
            font=("楷体", 11),
            fg="dark gray",
            wraplength=350,
            justify="left"
        )
        content_display.pack(anchor="w", pady=(0, 5))
        
        # 时间信息
        reminder_time = self.memo_manager.format_reminder_time(self.memo_data)
        time_display = tk.Label(
            info_frame,
            text=f"提醒时间: {reminder_time}",
            font=("楷体", 9),
            fg="gray"
        )
        time_display.pack(anchor="w")
        
        # 操作按钮框架
        action_frame = ttk.LabelFrame(self.alert, text="请选择操作", padding=10, style="KaiTi.TLabelframe")
        action_frame.pack(pady=10, padx=20, fill="x")
        
        # 按钮说明
        explanation = tk.Label(
            action_frame,
            text="请选择如何处理此备忘：",
            font=("楷体", 9),
            fg="dark gray"
        )
        explanation.pack(pady=(0, 10))
        
        # 操作按钮 - 使用pack布局确保按钮始终可见
        button_frame = ttk.Frame(action_frame)
        button_frame.pack(fill="x", pady=(0, 10))

        if self._is_recurring:
            # 周期备忘：完成本次 / 推迟 / 停止重复
            recurrence_label = self.memo_manager.get_recurrence_label(self.memo_data.get('recurrence'))
            self.info_label = tk.Label(
                action_frame,
                text=f"⏱ 周期提醒 · {recurrence_label} · 已自动排至下一期",
                font=("楷体", 9),
                fg="dark green"
            )
            self.info_label.pack(pady=(0, 5))

            self.unsolved_button = ttk.Button(
                button_frame,
                text="推迟半小时",
                command=self.on_unsolved,
                width=16,
                style="KaiTi.TButton"
            )
            self.unsolved_button.pack(side="left", fill="x", expand=True, padx=5, pady=5)

            self.close_button = ttk.Button(
                button_frame,
                text="完成本次",
                command=self.on_done,
                width=16,
                style="KaiTi.TButton"
            )
            self.close_button.pack(side="left", fill="x", expand=True, padx=5, pady=5)

            self.stop_button = ttk.Button(
                button_frame,
                text="停止重复",
                command=self.on_stop,
                width=16,
                style="KaiTi.TButton"
            )
            self.stop_button.pack(side="left", fill="x", expand=True, padx=5, pady=5)
        else:
            # 一次性备忘：推迟半小时 / 已解决 / 重新设置
            self.unsolved_button = ttk.Button(
                button_frame,
                text="未解决(推迟半小时)",
                command=self.on_unsolved,
                width=16,
                style="KaiTi.TButton"
            )
            self.unsolved_button.pack(side="left", fill="x", expand=True, padx=5, pady=5)

            self.solved_button = ttk.Button(
                button_frame,
                text="已解决(删除备忘)",
                command=self.on_solved,
                width=16,
                style="KaiTi.TButton"
            )
            self.solved_button.pack(side="left", fill="x", expand=True, padx=5, pady=5)

            self.postpone_button = ttk.Button(
                button_frame,
                text="推迟 (重新设置)",
                command=self.on_postpone,
                width=16,
                style="KaiTi.TButton"
            )
            self.postpone_button.pack(side="left", fill="x", expand=True, padx=5, pady=5)
        
        # 状态显示
        self.status_label = tk.Label(
            self.alert,
            text="等待操作...",
            font=("楷体", 9),
            fg="blue"
        )
        self.status_label.pack(pady=10)
    
    def _on_force_close(self):
        """窗口被强制关闭时"""
        if self._is_recurring:
            # 周期备忘：视为忽略本次，递推到下一期
            self.memo_manager.advance_recurrence(self.memo_data['id'])
        else:
            # 一次性备忘：重置通知状态，检查线程会再次弹出
            self.memo_manager.update_memo(self.memo_data['id'], notified=False)
        self.alert.destroy()

    def disable_buttons(self):
        """禁用所有按钮，防止重复操作"""
        for attr in ['unsolved_button', 'solved_button', 'postpone_button', 'close_button', 'stop_button']:
            btn = getattr(self, attr, None)
            if btn:
                btn.config(state="disabled")
    
    def on_unsolved(self):
        """未解决按钮点击事件（推迟半小时）"""
        try:
            # 推迟半小时（postpone_memo 内部已设置 notified=False，无需再标记）
            success = self.memo_manager.postpone_memo(self.memo_data['id'], minutes=30)
            if success:
                self.status_label.config(text="已推迟半小时", fg="green")
                self.result = "postponed"

                # 禁用按钮
                self.disable_buttons()

                # 2秒后关闭窗口
                self.alert.after(2000, self.alert.destroy)
            else:
                self.status_label.config(text="操作失败，请重试", fg="red")
        except Exception as e:
            self.status_label.config(text=f"操作失败: {str(e)}", fg="red")
    
    def on_solved(self):
        """已解决按钮点击事件（删除备忘）"""
        try:
            # 确认删除
            confirm = messagebox.askyesno(
                "确认删除",
                "确定要将此备忘标记为已解决并删除吗？"
            )
            
            if confirm:
                # 标记为已解决并禁用
                success = self.memo_manager.resolve_memo(self.memo_data['id'])
                if success:
                    self.status_label.config(text="备忘已解决并删除", fg="green")
                    self.result = "resolved"
                    
                    # 禁用按钮
                    self.disable_buttons()
                    
                    # 2秒后关闭窗口
                    self.alert.after(2000, self.alert.destroy)
                else:
                    self.status_label.config(text="操作失败，请重试", fg="red")
        except Exception as e:
            self.status_label.config(text=f"操作失败: {str(e)}", fg="red")
    
    def on_postpone(self):
        """推迟按钮点击事件（重新设置时间）"""
        try:
            self.result = "reopen"
            self.alert.destroy()

            from .memo_dialog import MemoDialog
            dialog = MemoDialog(self.parent, self.memo_manager, self.memo_data)
            dialog_result = dialog.show()

            # MemoDialog 保存时已重置 notified=False
            # 检查线程会在下一轮自动处理：
            #   - 新时间未到 → 不会弹，等到期后再弹
            #   - 新时间已到 → 立即弹出提醒
            if dialog_result not in ["created", "updated"]:
                # 用户取消了推迟操作，重置 notified=False 以便下次检查线程能再次弹出
                self.memo_manager.update_memo(self.memo_data['id'], notified=False)
        except Exception as e:
            messagebox.showerror("错误", f"重新设置失败: {str(e)}")
            self.memo_manager.update_memo(self.memo_data['id'], notified=False)

    def on_done(self):
        """完成本次（周期备忘递推到下一期）"""
        if self._is_recurring:
            self.memo_manager.advance_recurrence(self.memo_data['id'])
        self.status_label.config(text="已完成本次，下次提醒已排期", fg="green")
        self.result = "resolved"
        self.disable_buttons()
        self.alert.after(2000, self.alert.destroy)

    def on_stop(self):
        """停止重复提醒（周期备忘永久停止）"""
        try:
            confirm = messagebox.askyesno("确认停止", "确定要停止此周期提醒吗？\n将不再重复提醒。")
            if confirm:
                self.memo_manager.stop_recurrence(self.memo_data['id'])
                self.status_label.config(text="周期提醒已停止", fg="green")
                self.result = "resolved"
                self.disable_buttons()
                self.alert.after(2000, self.alert.destroy)
        except Exception as e:
            self.status_label.config(text=f"操作失败: {str(e)}", fg="red")

    def show(self):
        """显示提醒弹窗并等待结果"""
        if self._wait_root:
            self._wait_root.wait_window(self.alert)
        return self.result