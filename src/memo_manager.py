#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
备忘管理器模块 - 负责备忘的增删改查和持久化存储
"""

import json
import os
import time
import calendar
import threading
from datetime import datetime, timedelta
from typing import List, Dict, Optional

class MemoManager:
    """备忘管理器类"""

    def __init__(self, data_file: str = None):
        """
        初始化备忘管理器

        Args:
            data_file: 数据文件路径（可选，默认为项目目录下的 memos.json）
        """
        if data_file:
            self.data_file = os.path.abspath(data_file)
        else:
            # 使用绝对路径，确保开机自启动和手动运行使用同一文件
            self.data_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'memos.json')
        self.memos = []
        self.next_id = 1
        # 保护 memos / next_id 的并发读写（可重入锁，允许方法间嵌套调用）
        self._lock = threading.RLock()
        self.load_memos()

    def load_memos(self):
        """从文件加载备忘数据"""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    self.memos = json.load(f)
                # 计算下一个ID
                if self.memos:
                    self.next_id = max(memo['id'] for memo in self.memos) + 1
                else:
                    self.next_id = 1

                # 为没有status字段的备忘添加默认状态
                for memo in self.memos:
                    if 'status' not in memo:
                        if memo.get('enabled', True):
                            memo['status'] = '未解决'
                        else:
                            memo['status'] = '已解决'
                    # 旧数据补充 snooze_until 字段
                    if 'snooze_until' not in memo:
                        memo['snooze_until'] = None

                # 保存更新后的数据
                self.save_memos()

            except (json.JSONDecodeError, KeyError):
                # 文件损坏或格式错误，重新初始化
                self.memos = []
                self.next_id = 1
        else:
            self.memos = []
            self.next_id = 1

    def save_memos(self):
        """保存备忘数据到文件"""
        with self._lock:
            try:
                with open(self.data_file, 'w', encoding='utf-8') as f:
                    json.dump(self.memos, f, ensure_ascii=False, indent=2)
                return True
            except Exception as e:
                print(f"保存备忘数据失败: {e}")
                return False

    def create_memo(self, title: str, content: str, reminder_time: float,
                   status: str = "未解决", recurrence: Optional[str] = None) -> Dict:
        """
        创建新备忘

        Args:
            title: 备忘标题
            content: 备忘内容
            reminder_time: 提醒时间（时间戳）
            status: 备忘状态
            recurrence: 重复周期，None 为一次性，'daily'/'weekly'/'monthly'

        Returns:
            创建的备忘字典
        """
        with self._lock:
            # 归一化周期值：'none' / 空字符串视同一次性（None），避免被误判为周期备忘
            if recurrence in ('none', ''):
                recurrence = None

            memo = {
                'id': self.next_id,
                'title': title,
                'content': content,
                'reminder_time': reminder_time,
                'status': status,
                'enabled': True,
                'notified': False,
                'recurrence': recurrence,
                'create_time': time.time(),
                'update_time': time.time(),
                'postpone_time': reminder_time,  # 初始与提醒时间相同
                'snooze_until': None  # 本次临时推迟时间（仅周期备忘使用）
            }

            self.memos.append(memo)
            self.next_id += 1
            self.save_memos()
            return memo

    def update_memo(self, memo_id: int, **kwargs) -> bool:
        """
        更新备忘信息

        Args:
            memo_id: 备忘ID
            **kwargs: 要更新的字段

        Returns:
            是否更新成功
        """
        with self._lock:
            for memo in self.memos:
                if memo['id'] == memo_id:
                    for key, value in kwargs.items():
                        if key in memo:
                            memo[key] = value
                    memo['update_time'] = time.time()
                    self.save_memos()
                    return True
            return False

    def delete_memo(self, memo_id: int) -> bool:
        """
        删除备忘

        Args:
            memo_id: 备忘ID

        Returns:
            是否删除成功
        """
        with self._lock:
            for i, memo in enumerate(self.memos):
                if memo['id'] == memo_id:
                    del self.memos[i]
                    self.save_memos()
                    return True
            return False

    def get_memo(self, memo_id: int) -> Optional[Dict]:
        """
        获取指定ID的备忘

        Args:
            memo_id: 备忘ID

        Returns:
            备忘字典或None
        """
        with self._lock:
            for memo in self.memos:
                if memo['id'] == memo_id:
                    return memo
            return None

    def get_all_memos(self) -> List[Dict]:
        """获取所有备忘（返回副本，避免并发修改）"""
        with self._lock:
            return list(self.memos)

    def get_active_memos(self) -> List[Dict]:
        """获取所有启用的备忘（返回副本）"""
        with self._lock:
            return [memo for memo in self.memos if memo['enabled']]

    def get_due_memos(self) -> List[Dict]:
        """获取到期的备忘"""
        with self._lock:
            current_time = time.time()
            due = []
            for memo in self.memos:
                if not memo['enabled'] or memo['notified']:
                    continue
                snooze_until = memo.get('snooze_until')
                if snooze_until is not None:
                    # 存在临时推迟，等到 snooze_until 到期才提醒
                    if snooze_until <= current_time:
                        due.append(memo)
                elif memo['postpone_time'] <= current_time:
                    due.append(memo)
            return due

    def mark_as_notified(self, memo_id: int) -> bool:
        """标记备忘为已通知"""
        return self.update_memo(memo_id, notified=True)

    def postpone_memo(self, memo_id: int, minutes: int = 30) -> bool:
        """
        推迟备忘提醒

        周期备忘：只临时推迟本次（snooze_until），不改变周期基线（postpone_time）
        一次性备忘：直接推迟提醒时间（postpone_time）

        Args:
            memo_id: 备忘ID
            minutes: 推迟分钟数

        Returns:
            是否推迟成功
        """
        with self._lock:
            memo = self.get_memo(memo_id)
            if not memo:
                return False
            new_time = time.time() + minutes * 60
            if memo.get('recurrence'):
                # 周期备忘：临时推迟本次，postpone_time 保持下一期不变
                return self.update_memo(memo_id, snooze_until=new_time, notified=False)
            # 一次性备忘：直接推迟提醒时间
            return self.update_memo(memo_id, postpone_time=new_time, notified=False)

    def resolve_memo(self, memo_id: int) -> bool:
        """
        解决备忘（一次性备忘标记为已解决并禁用；
        周期性备忘则递推到下一周期）
        """
        with self._lock:
            memo = self.get_memo(memo_id)
            if not memo:
                return False
            if memo.get('recurrence'):
                return self.advance_recurrence(memo_id)
            return self.update_memo(memo_id, status="已解决", enabled=False)

    def advance_recurrence(self, memo_id: int) -> bool:
        """将周期性备忘递推到下一个提醒时间，重置通知状态"""
        with self._lock:
            memo = self.get_memo(memo_id)
            if not memo or not memo.get('recurrence'):
                return False

            current = datetime.fromtimestamp(memo['postpone_time'])
            recurrence = memo['recurrence']

            if recurrence == 'daily':
                next_time = current + timedelta(days=1)
            elif recurrence == 'weekly':
                next_time = current + timedelta(days=7)
            elif recurrence == 'monthly':
                month = current.month + 1
                year = current.year
                if month > 12:
                    month = 1
                    year += 1
                last_day = calendar.monthrange(year, month)[1]
                day = min(current.day, last_day)
                next_time = current.replace(year=year, month=month, day=day)
            elif recurrence == 'yearly':
                # 处理闰年 2 月 29 日：跨年后若目标日期不存在，则退到当月最后一天
                year = current.year + 1
                last_day = calendar.monthrange(year, current.month)[1]
                day = min(current.day, last_day)
                next_time = current.replace(year=year, day=day)
            else:
                return False

            new_ts = next_time.timestamp()
            return self.update_memo(memo_id,
                                    postpone_time=new_ts,
                                    reminder_time=new_ts,
                                    notified=False,
                                    snooze_until=None,
                                    status="未解决")

    def stop_recurrence(self, memo_id: int) -> bool:
        """停止周期性备忘（标记为已解决并禁用）"""
        return self.update_memo(memo_id, status="已解决", enabled=False, recurrence=None, snooze_until=None)

    @staticmethod
    def get_recurrence_label(recurrence: Optional[str]) -> str:
        """获取周期标签"""
        labels = {'daily': '每天', 'weekly': '每周', 'monthly': '每月', 'yearly': '每年'}
        return labels.get(recurrence, '')

    def reopen_memo(self, memo_id: int) -> bool:
        """
        重新打开备忘（标记为未解决并启用）

        Args:
            memo_id: 备忘ID

        Returns:
            是否重新打开成功
        """
        return self.update_memo(memo_id, status="未解决", enabled=True, notified=False)

    def format_reminder_time(self, memo: Dict) -> str:
        """格式化提醒时间（有临时推迟时优先显示推迟到的时间）"""
        reminder_time = memo.get('snooze_until') or memo.get('postpone_time', memo['reminder_time'])
        return datetime.fromtimestamp(reminder_time).strftime("%Y-%m-%d %H:%M:%S")

    def get_statistics(self) -> Dict:
        """获取备忘统计信息"""
        with self._lock:
            total = len(self.memos)
            current_time = time.time()

            active = 0
            due = 0
            resolved = 0
            for memo in self.memos:
                if memo.get('enabled', True):
                    active += 1
                    if not memo['notified']:
                        snooze_until = memo.get('snooze_until')
                        if snooze_until is not None:
                            if snooze_until <= current_time:
                                due += 1
                        elif memo['postpone_time'] <= current_time:
                            due += 1
                if memo.get('status') == '已解决':
                    resolved += 1
                elif 'status' not in memo and not memo.get('enabled', True):
                    # 没有status字段的未启用备忘视为已解决
                    resolved += 1

            return {
                'total': total,
                'active': active,
                'due': due,
                'resolved': resolved
            }