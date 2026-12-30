#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UI窗口模块
负责创建主界面和处理用户交互
支持系统托盘功能
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import time
import threading
import queue
from .memo_manager import MemoManager
from .memo_dialog import MemoDialog
from .memo_alert import MemoAlert
from .process_monitor import ProcessMonitor
from .auto_start import AutoStartManager
from .web_server import WebServer

class MainWindow:
    """主窗口类 - 支持系统托盘"""

    def __init__(self, system_info, notifier, quote_manager=None):
        self.system_info = system_info
        self.notifier = notifier
        self.quote_manager = quote_manager

        # 初始化备忘管理器
        self.memo_manager = MemoManager()

        # 初始化进程监控器
        self.process_monitor = ProcessMonitor(notifier)
        # 程序启动时自动开始监控
        self.process_monitor.start_monitoring()

        # 初始化开机自启动管理器
        self.auto_start_manager = AutoStartManager()

        self.root = tk.Tk()
        self.root.title("didi")
        self.root.geometry("520x610")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # 注入消息框回调，让通知器的备用消息框在主线程弹出（避免跨线程操作 Tk）
        self.notifier.set_messagebox_caller(self._show_notification_messagebox)

        # 先设置UI（创建所有变量）
        self.setup_ui()

        # 再设置托盘
        self.setup_tray()

        # 加载用户设置（依赖setup_ui创建的变量）
        self.load_settings()

        # 初始化 Web 服务器（供网页端访问）
        self.web_server = WebServer(
            memo_manager=self.memo_manager,
            process_monitor=self.process_monitor,
            auto_start_manager=self.auto_start_manager,
            system_info=self.system_info,
            notifier=self.notifier,
            quote_manager=self.quote_manager,
            timer_getter=lambda: getattr(self, 'timer_enabled', True),
            settings_getter=self._get_settings_dict,
            settings_setter=self._set_settings_dict
        )

        # 设置进程监控提醒回调，同步推送到网页
        self.process_monitor.on_alert = lambda name, rt: self.web_server.emit_process_alert(name, rt)

        # 单实例检测变量
        self.is_running = True

        # 备忘提醒弹窗队列（后台线程只入队，主线程负责弹出，避免跨线程操作 Tk）
        self._alert_queue = queue.Queue()
        self._processing_alerts = False

        # 启动后检查是否有到期的备忘
        self.root.after(500, self.check_initial_memos)

        # 启动备忘提醒队列轮询（主线程处理弹窗，避免跨线程操作 Tk）
        self.root.after(1000, self._poll_alert_queue)

        # 启动定时更新线程
        self.start_timer_updates()

        # 启动备忘检查线程
        self.start_memo_checker()

    def check_initial_memos(self):
        """检查并提醒初始到期的备忘"""
        due_memos = self.memo_manager.get_due_memos()
        for memo in due_memos:
            self.show_memo_alert(memo)

    def load_settings(self):
        """从文件加载用户设置"""
        try:
            import json
            import os

            # 使用绝对路径加载设置文件
            settings_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'settings.json')

            if os.path.exists(settings_path):
                with open(settings_path, 'r', encoding='utf-8') as f:
                    settings = json.load(f)

                self.show_on_startup_var.set(settings.get('show_on_startup', True))
                self.timer_var.set(settings.get('timer_enabled', True))
                self.timer_enabled = self.timer_var.get()

                if self.timer_enabled:
                    self.timer_status_label.config(text="定时通知: 已开启", fg="#8fcf8f")
                else:
                    self.timer_status_label.config(text="定时通知: 已关闭", fg="#e08080")
        except Exception as e:
            print(f"加载设置时出错: {e}")

    def save_settings(self):
        """保存用户设置到文件"""
        try:
            import json
            import os

            settings = {
                'show_on_startup': self.show_on_startup_var.get(),
                'timer_enabled': self.timer_var.get()
            }

            # 使用绝对路径保存设置文件
            settings_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'settings.json')
            with open(settings_path, 'w', encoding='utf-8') as f:
                json.dump(settings, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存设置时出错: {e}")

    def _get_settings_dict(self):
        """获取设置字典（供 Web 端调用）"""
        return {
            'show_on_startup': self.show_on_startup_var.get() if hasattr(self, 'show_on_startup_var') else True,
            'timer_enabled': self.timer_var.get() if hasattr(self, 'timer_var') else True
        }

    def _set_settings_dict(self, settings):
        """设置设置字典（供 Web 端调用）"""
        try:
            if 'timer_enabled' in settings:
                self.timer_var.set(bool(settings['timer_enabled']))
                self.timer_enabled = bool(settings['timer_enabled'])
                if self.timer_enabled:
                    self.timer_status_label.config(text="定时通知: 已开启", fg="#8fcf8f")
                else:
                    self.timer_status_label.config(text="定时通知: 已关闭", fg="#e08080")
            if 'show_on_startup' in settings:
                self.show_on_startup_var.set(bool(settings['show_on_startup']))
            self.save_settings()
        except Exception as e:
            print(f"从 Web 设置选项时出错: {e}")

    def open_web_panel(self):
        """打开网页控制面板"""
        if not self.web_server.available:
            messagebox.showwarning("提示", "未安装 Flask 依赖，网页功能不可用。\n请运行 launch.bat 安装依赖。")
            return

        if not self.web_server.running:
            ok = self.web_server.start()
            if not ok:
                messagebox.showerror("错误", "Web 服务器启动失败")
                return
            self.update_status("Web 服务器已启动")

        self.web_server.open_browser()
        self.update_status("已在浏览器中打开网页面板")

    def setup_ui(self):
        """设置UI界面"""
        # 初始化托盘可用标志（必须在使用前初始化）
        self.tray_available = False

        # ── 主题 & 根窗口 ──
        style = ttk.Style()
        try:
            style.theme_use('clam')
        except Exception:
            pass

        BG_COLOR = '#f5f7fa'
        CARD_BG = '#ffffff'
        PRIMARY = '#7ec8e3'
        PRIMARY_HOVER = '#5fb8d8'
        DANGER = '#f0b0b0'
        DANGER_HOVER = '#e49898'
        TEXT_SECONDARY = '#a0a0a0'
        SUCCESS = '#8fcf8f'

        self.root.configure(bg=BG_COLOR)

        # ── 顶部标题栏 ──
        header = tk.Frame(self.root, bg='#b8dcf0', height=64)
        header.pack(fill='x')
        header.pack_propagate(False)
        tk.Label(header, text='🔔  didi', font=('楷体', 18, 'bold'),
                 fg='#37474f', bg='#b8dcf0').pack(expand=True)

        # ── 内容区域 ──
        content = tk.Frame(self.root, bg=BG_COLOR)
        content.pack(fill='both', expand=True, padx=20, pady=10)

        def _make_card(parent):
            return tk.Frame(parent, bg=CARD_BG, highlightbackground='#d5dce6',
                           highlightthickness=1, padx=16, pady=12)

        def _section_title(parent, text):
            tk.Label(parent, text=text, font=('楷体', 12, 'bold'),
                     fg='#5fb8d8', bg=CARD_BG).pack(anchor='w', pady=(0, 6))

        # ── 按钮样式 ──
        style.configure('Primary.TButton', font=('楷体', 11), padding=8,
                        background=PRIMARY, foreground='#37474f', borderwidth=0)
        style.map('Primary.TButton',
                  background=[('active', PRIMARY_HOVER), ('pressed', '#4aa8c8')],
                  foreground=[('active', '#37474f'), ('pressed', '#37474f')])
        style.configure('Danger.TButton', font=('楷体', 11), padding=8,
                        background=DANGER, foreground='#37474f', borderwidth=0)
        style.map('Danger.TButton',
                  background=[('active', DANGER_HOVER), ('pressed', '#d88080')],
                  foreground=[('active', '#37474f'), ('pressed', '#37474f')])

        # ── 卡片 1：系统信息 ──
        card1 = _make_card(content)
        card1.pack(fill='x', pady=(0, 8))
        _section_title(card1, '📊 系统信息')

        self.uptime_label = tk.Label(card1,
            text=f'运行时间: {self.system_info.format_uptime()}',
            font=('楷体', 12), fg='#e89898', bg=CARD_BG)
        self.uptime_label.pack(anchor='w')

        notify_method = '系统托盘' if self.notifier.is_system_tray_available() else '消息框'
        tray_status = '支持' if self.tray_available else '不支持'
        self.env_label = tk.Label(card1,
            text=f'通知方式: {notify_method} | 托盘支持: {tray_status}',
            font=('楷体', 10), fg=TEXT_SECONDARY, bg=CARD_BG)
        self.env_label.pack(anchor='w', pady=(4, 0))

        # ── 卡片 2：定时通知设置 ──
        card2 = _make_card(content)
        card2.pack(fill='x', pady=(0, 8))
        _section_title(card2, '⚙️ 定时通知设置')

        self.timer_var = tk.BooleanVar(value=True)
        self.timer_checkbutton = tk.Checkbutton(card2, text='启用半小时定时通知',
            variable=self.timer_var, command=self.toggle_timer,
            font=('楷体', 11), bg=CARD_BG, activebackground=CARD_BG,
            fg='#202124', selectcolor=CARD_BG, cursor='hand2')
        self.timer_checkbutton.pack(anchor='w')

        self.timer_status_label = tk.Label(card2, text='定时通知: 已开启',
            font=('楷体', 9), fg=SUCCESS, bg=CARD_BG)
        self.timer_status_label.pack(anchor='w', pady=(4, 0))

        self.show_on_startup_var = tk.BooleanVar(value=True)
        tk.Checkbutton(card2, text='程序启动时弹出主界面',
            variable=self.show_on_startup_var, command=self.save_settings,
            font=('楷体', 11), bg=CARD_BG, activebackground=CARD_BG,
            fg='#202124', selectcolor=CARD_BG, cursor='hand2').pack(anchor='w', pady=(4, 0))

        self.auto_start_var = tk.BooleanVar(value=self.auto_start_manager.is_auto_start_enabled())
        tk.Checkbutton(card2, text='开机自启动',
            variable=self.auto_start_var, command=self.toggle_auto_start,
            font=('楷体', 11), bg=CARD_BG, activebackground=CARD_BG,
            fg='#202124', selectcolor=CARD_BG, cursor='hand2').pack(anchor='w', pady=(4, 0))

        # ── 卡片 3：快捷操作 ──
        card3 = _make_card(content)
        card3.pack(fill='x', pady=(0, 8))
        _section_title(card3, '🔧 快捷操作')

        btn_grid = tk.Frame(card3, bg=CARD_BG)
        btn_grid.pack(fill='x')

        # 行 0：备忘相关
        self.new_memo_button = ttk.Button(btn_grid, text='📝 新建备忘',
            command=self.new_memo, width=18, style='Primary.TButton')
        self.new_memo_button.grid(row=0, column=0, padx=4, pady=3)

        self.view_memos_button = ttk.Button(btn_grid, text='📋 查看备忘',
            command=self.view_memos, width=18, style='Primary.TButton')
        self.view_memos_button.grid(row=0, column=1, padx=4, pady=3)

        # 行 1：系统相关
        self.view_processes_button = ttk.Button(btn_grid, text='💻 查看进程',
            command=self.view_processes, width=18, style='Primary.TButton')
        self.view_processes_button.grid(row=1, column=0, padx=4, pady=3)

        self.minimize_to_tray_button = ttk.Button(btn_grid, text='🔽 最小化到托盘',
            command=self.minimize_to_tray, width=18, style='Primary.TButton')
        self.minimize_to_tray_button.grid(row=1, column=1, padx=4, pady=3)

        # 行 2：网页面板
        self.web_panel_button = ttk.Button(btn_grid, text='🌐 网页面板',
            command=self.open_web_panel, width=18, style='Primary.TButton')
        self.web_panel_button.grid(row=2, column=0, padx=4, pady=3)

        # 行 3：退出按钮跨两列居中
        self.quit_button = ttk.Button(btn_grid, text='⏻ 退出程序',
            command=self.quit_program, width=18, style='Danger.TButton')
        self.quit_button.grid(row=3, column=0, columnspan=2, padx=4, pady=3)

        # ── 底部状态栏 ──
        status_bar = tk.Frame(self.root, bg='#edf0f4', height=28)
        status_bar.pack(fill='x', side='bottom')
        status_bar.pack_propagate(False)
        self.status_label = tk.Label(status_bar, text='就绪',
            font=('楷体', 9), fg=TEXT_SECONDARY, bg='#edf0f4')
        self.status_label.pack(expand=True)

        self.timer_enabled = True
        self.last_notification_time = time.time()

    def setup_tray(self):
        """设置系统托盘 - 使用 pystray 库实现"""
        import traceback

        try:
            import pystray
            from PIL import Image, ImageDraw

            # 创建托盘图标
            self._create_tray_image()

            self.tray_icon = pystray.Icon(
                "didi",
                self.tray_image,
                "didi",
                menu=pystray.Menu(
                    pystray.MenuItem("打开网页面板", self._tray_open_web, default=True),
                    pystray.MenuItem("显示主界面", self._tray_show_window),
                    pystray.MenuItem("退出程序", self._tray_quit),
                )
            )

            # 在独立线程中运行托盘图标
            import threading
            self.tray_thread = threading.Thread(target=self.tray_icon.run, daemon=True)
            self.tray_thread.start()

            self.tray_available = True
            print("[成功] 系统托盘初始化完成（使用 pystray）")

        except ImportError:
            self.tray_available = False
            print("[提示] 无法导入 pystray 或 PIL（缺少依赖），程序将在消息框模式下运行")
            traceback.print_exc()
        except Exception as e:
            self.tray_available = False
            print(f"[提示] 系统托盘初始化失败: {e}")
            traceback.print_exc()

        # 更新环境信息标签（无论成功失败都刷新显示）
        self._update_env_label()

    def _create_tray_image(self):
        """创建托盘图标图像"""
        from PIL import Image, ImageDraw
        # 创建 64x64 的图标
        image = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
        dc = ImageDraw.Draw(image)

        # 绘制一个圆角矩形背景
        dc.rounded_rectangle([(4, 4), (60, 60)], radius=12, fill=(70, 130, 180, 255))

        # 绘制一个简单的铃铛图标
        # 铃铛主体
        dc.ellipse([(16, 12), (48, 40)], fill=(255, 255, 255, 255))
        # 铃铛底部
        dc.rectangle([(14, 28), (50, 36)], fill=(255, 255, 255, 255))
        # 铃铛顶部
        dc.rectangle([(28, 8), (36, 16)], fill=(255, 255, 255, 255))
        # 铃铛圆点
        dc.ellipse([(28, 38), (36, 48)], fill=(255, 255, 255, 255))

        self.tray_image = image

    def _tray_open_web(self, icon, item=None):
        """托盘菜单：打开网页面板"""
        self.root.after(0, self.open_web_panel)

    def _tray_show_window(self, icon, item=None):
        """托盘菜单：显示主界面"""
        try:
            self.root.after(0, self._restore_window)
        except Exception:
            pass

    def _restore_window(self):
        """恢复主窗口显示"""
        self.root.deiconify()
        self.root.state('normal')
        self.root.lift()
        self.root.focus_force()

    def _tray_quit(self, icon, item=None):
        """托盘菜单：退出程序"""
        icon.stop()
        self.root.after(0, self.quit_program)

    def _update_env_label(self):
        """刷新环境信息标签显示"""
        if hasattr(self, 'env_label'):
            notify_method = "系统托盘" if self.notifier.is_system_tray_available() else "消息框"
            tray_status = "支持" if self.tray_available else "不支持"
            self.env_label.config(text=f"通知方式: {notify_method} | 托盘支持: {tray_status}")

    def toggle_timer(self):
        """切换定时通知状态"""
        self.timer_enabled = self.timer_var.get()

        if self.timer_enabled:
            self.timer_status_label.config(text="定时通知: 已开启", fg="#8fcf8f")
            self.last_notification_time = time.time()
            self.update_status("定时通知已开启")
        else:
            self.timer_status_label.config(text="定时通知: 已关闭", fg="#e08080")
            self.update_status("定时通知已关闭")
        self.save_settings()

    def toggle_auto_start(self):
        """切换开机自启动状态"""
        enabled = self.auto_start_var.get()
        success = self.auto_start_manager.set_auto_start(enabled)
        if success:
            if enabled:
                self.update_status("已开启开机自启动")
            else:
                self.update_status("已关闭开机自启动")
        else:
            # 如果设置失败，恢复原来的状态
            self.auto_start_var.set(not enabled)
            messagebox.showwarning("提示", "无法修改开机自启动设置，可能需要管理员权限")

    def new_memo(self):
        """新建备忘"""
        from .memo_dialog import MemoDialog
        dialog = MemoDialog(self.root, self.memo_manager)
        result = dialog.show()

        if result in ["created", "updated"]:
            self.update_status("备忘已保存")
            # 检查是否需要立即提醒
            due_memos = self.memo_manager.get_due_memos()
            for memo in due_memos:
                self.show_memo_alert(memo)

    def show_memo_alert(self, memo):
        """显示备忘提醒弹窗"""
        # 同步推送到网页端
        try:
            self.web_server.emit_memo_alert(memo)
        except Exception:
            pass

        alert = MemoAlert(None, self.memo_manager, memo)
        result = alert.show()

        if result in [None, "postponed", "resolved"]:
            pass

    def _show_notification_messagebox(self, title, message):
        """在主线程弹出通知消息框（供 Notifier 备用方案调用，避免跨线程操作 Tk）"""
        def show():
            try:
                messagebox.showinfo(title, message)
            except Exception:
                pass
        self.root.after(0, show)

    def view_memos(self):
        """查看备忘列表"""
        view_window = tk.Toplevel(self.root)
        view_window.title("查看备忘")
        view_window.geometry("850x550")
        view_window.configure(bg='#f5f7fa')

        tk.Label(view_window, text='📋 备忘列表', font=('楷体', 16, 'bold'),
                 fg='#5fb8d8', bg='#f5f7fa').pack(pady=10)

        stats_frame = tk.Frame(view_window, bg='#f5f7fa')
        stats_frame.pack(pady=5)
        stats = self.memo_manager.get_statistics()
        tk.Label(stats_frame, text=f"总计: {stats['total']}个",
                 font=('楷体', 11), bg='#f5f7fa', fg='#202124').pack(side='left', padx=10)
        tk.Label(stats_frame, text=f"活跃: {stats['active']}个",
                 font=('楷体', 11), bg='#f5f7fa', fg='#8fcf8f').pack(side='left', padx=10)
        tk.Label(stats_frame, text=f"到期: {stats['due']}个",
                 font=('楷体', 11), bg='#f5f7fa', fg='#e89898').pack(side='left', padx=10)
        tk.Label(stats_frame, text=f"已解决: {stats['resolved']}个",
                 font=('楷体', 11), bg='#f5f7fa', fg='#a0a0a0').pack(side='left', padx=10)

        list_frame = tk.Frame(view_window, bg='#f5f7fa')
        list_frame.pack(pady=10, padx=20, fill='both', expand=True)

        list_frame.grid_columnconfigure(0, weight=1)
        list_frame.grid_columnconfigure(1, weight=1)

        left_frame = tk.Frame(list_frame, bg='#f5f7fa')
        left_frame.grid(row=0, column=0, sticky='nsew', padx=(0, 8))

        right_frame = tk.Frame(list_frame, bg='#f5f7fa')
        right_frame.grid(row=0, column=1, sticky='nsew', padx=(8, 0))

        left_text = tk.Text(left_frame, wrap='word', font=('楷体', 11),
                            bg='#ffffff', relief='solid', borderwidth=1)
        left_scroll = ttk.Scrollbar(left_frame, orient='vertical', command=left_text.yview)
        left_text.configure(yscrollcommand=left_scroll.set)

        right_text = tk.Text(right_frame, wrap='word', font=('楷体', 11),
                             bg='#ffffff', relief='solid', borderwidth=1)
        right_scroll = ttk.Scrollbar(right_frame, orient='vertical', command=right_text.yview)
        right_text.configure(yscrollcommand=right_scroll.set)

        left_text.tag_config('header', font=('楷体', 12, 'bold'), foreground='#5fb8d8')
        left_text.tag_config('red', foreground='#e89898')
        left_text.tag_config('orange', foreground='#f5c882')
        left_text.tag_config('gray', foreground='#a0a0a0')

        right_text.tag_config('header', font=('楷体', 12, 'bold'), foreground='#5fb8d8')
        right_text.tag_config('red', foreground='#e89898')
        right_text.tag_config('orange', foreground='#f5c882')
        right_text.tag_config('gray', foreground='#a0a0a0')

        # 未解决列表（左侧）
        unsolved_memos = [m for m in self.memo_manager.get_all_memos()
                         if m.get('status') != '已解决']

        if unsolved_memos:
            left_text.insert('end', '未解决\n', 'header')
            current_time = time.time()
            for memo in unsolved_memos:
                snooze_until = memo.get('snooze_until')
                if snooze_until is not None:
                    due_time = snooze_until
                else:
                    due_time = memo.get('postpone_time', memo['reminder_time'])
                status = '已到期' if due_time <= current_time else '未到期'
                left_text.insert('end', f"【{memo['id']}】{memo['title']}\n", 'red' if status == '已到期' else 'orange')
                left_text.insert('end', f"内容: {memo.get('content', '无')}\n")
                left_text.insert('end', f"时间: {self.memo_manager.format_reminder_time(memo)}\n")
                left_text.insert('end', f"状态: {status}\n")
                left_text.insert('end', '-' * 30 + '\n')
        else:
            left_text.insert('end', '暂无未解决备忘\n', 'gray')

        left_text.config(state='disabled')
        left_text.pack(side='left', fill='both', expand=True)
        left_scroll.pack(side='right', fill='y')

        # 已解决列表（右侧）
        resolved_memos = [m for m in self.memo_manager.get_all_memos()
                         if m.get('status') == '已解决']

        if resolved_memos:
            right_text.insert('end', '已解决\n', 'header')
            for memo in resolved_memos:
                right_text.insert('end', f"【{memo['id']}】{memo['title']}\n", 'gray')
                right_text.insert('end', f"内容: {memo.get('content', '无')}\n", 'gray')
                right_text.insert('end', f"时间: {self.memo_manager.format_reminder_time(memo)}\n", 'gray')
                right_text.insert('end', '-' * 30 + '\n', 'gray')
        else:
            right_text.insert('end', '暂无已解决备忘\n', 'gray')

        right_text.config(state='disabled')
        right_text.pack(side='left', fill='both', expand=True)
        right_scroll.pack(side='right', fill='y')

        delete_frame = tk.Frame(view_window, bg='#f5f7fa')
        delete_frame.pack(pady=10)

        tk.Label(delete_frame, text='删除备忘ID:', font=('楷体', 11),
                 fg='#202124', bg='#f5f7fa').pack(side='left', padx=5)
        delete_entry = ttk.Entry(delete_frame, width=10, font=('楷体', 11))
        delete_entry.pack(side='left', padx=5)

        def delete_memo_action():
            try:
                memo_id = int(delete_entry.get())
                if self.memo_manager.delete_memo(memo_id):
                    self.update_status(f'备忘 {memo_id} 已删除')
                    delete_entry.delete(0, 'end')
                    view_window.destroy()
                    self.view_memos()
                else:
                    messagebox.showwarning('提示', f'找不到备忘 {memo_id}')
            except ValueError:
                messagebox.showwarning('提示', '请输入有效的ID')

        ttk.Button(delete_frame, text='删除', command=delete_memo_action,
                   style='Danger.TButton').pack(side='left', padx=5)
        ttk.Button(delete_frame, text='关闭', command=view_window.destroy,
                   style='Primary.TButton').pack(side='left', padx=5)

    def view_processes(self):
        """查看进程"""
        from .process_viewer import ProcessViewer
        viewer = ProcessViewer(self.root, self.process_monitor)
        viewer.show()

    def minimize_to_tray(self):
        """最小化到托盘"""
        if self.tray_available:
            self.root.withdraw()

    def start_timer_updates(self):
        """启动定时更新线程"""
        def update_info():
            while self.is_running:
                try:
                    uptime_str = self.system_info.format_uptime()
                    try:
                        self.uptime_label.config(text=f"运行时间: {uptime_str}")
                    except:
                        pass

                    # 检查是否需要发送定时通知
                    if self.timer_enabled:
                        current_time = time.time()
                        if current_time - self.last_notification_time >= 1800:  # 30分钟
                            uptime_str = self.system_info.format_uptime()
                            if self.notifier.send_inspirational_notification(uptime_str):
                                self.last_notification_time = current_time
                                try:
                                    self.update_status("已发送半小时语录提醒")
                                except:
                                    pass
                except:
                    pass
                time.sleep(1)

        update_thread = threading.Thread(target=update_info, daemon=True)
        update_thread.start()

    def start_memo_checker(self):
        """启动备忘检查线程（只负责发现到期备忘并入队，弹窗统一在主线程处理）"""
        def check_memos():
            while self.is_running:
                try:
                    due_memos = self.memo_manager.get_due_memos()
                    for memo in due_memos:
                        self._alert_queue.put(memo)
                except:
                    pass
                time.sleep(10)

        check_thread = threading.Thread(target=check_memos, daemon=True)
        check_thread.start()

    def _poll_alert_queue(self):
        """主线程周期性检查提醒队列，发现待处理备忘则依次弹出"""
        if self.is_running:
            try:
                if not self._processing_alerts and not self._alert_queue.empty():
                    self._process_alert_queue()
            finally:
                self.root.after(1000, self._poll_alert_queue)

    def _process_alert_queue(self):
        """在主线程中依次弹出待处理的备忘提醒（避免跨线程操作 Tk 组件）"""
        if self._processing_alerts:
            return
        self._processing_alerts = True
        try:
            while not self._alert_queue.empty():
                memo = self._alert_queue.get_nowait()
                self.show_memo_alert(memo)
        finally:
            self._processing_alerts = False

    def update_status(self, message):
        """更新状态栏"""
        self.status_label.config(text=message)

    def on_closing(self):
        """窗口关闭事件"""
        if self.tray_available:
            self.minimize_to_tray()
        else:
            self.quit_program()

    def quit_program(self):
        """退出程序"""
        self.is_running = False
        # 停止进程监控，结算还在运行的会话（补扣闲置段并写盘）
        if hasattr(self, 'process_monitor'):
            try:
                self.process_monitor.stop_monitoring()
            except Exception:
                pass
        # 停止 Web 服务器
        if hasattr(self, 'web_server'):
            try:
                self.web_server.stop()
            except Exception:
                pass
        if self.tray_available and hasattr(self, 'tray_icon'):
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        self.root.quit()
        self.root.destroy()

    def run(self):
        """运行主循环"""
        self.root.mainloop()