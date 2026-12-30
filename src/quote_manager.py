#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
语录管理器模块 - 负责语录的持久化存储与随机选取
"""

import json
import os
import random
import threading
from typing import List, Optional

# 默认语录（首次运行时作为初始数据写入 quotes.json）
DEFAULT_QUOTES = [
    "每一次努力，都是幸运的伏笔。",
    "越努力，越幸运。",
    "今天的努力，是明天自由选择的底气。",
    "坚持，是通往梦想最近的路。",
    "不要等待机会，而要创造机会。",
    "自律的人，才能拥有真正的自由。",
    "你只管努力，剩下的交给时间。",
    "所有的惊艳，都来自长久的准备。",
    "熬过无人问津的日子，才有诗和远方。",
    "与其抱怨黑暗，不如提灯前行。",
    "行动，是治愈恐惧最好的良药。",
    "成功不是终点，失败也不是终结，唯有勇气长存。",
    "每天进步一点点，终会遇见更好的自己。",
    "生活从不会亏待每一个认真努力的人。",
    "心中有光，何惧路长。",
    "梦想不会发光，发光的是追梦的你。",
    "做自己的太阳，无需凭借谁的光。",
    "路虽远，行则将至；事虽难，做则必成。",
    "你的坚持，终将美好。",
    "每一次跌倒，都是为了下一次站得更稳。",
    "只要路是对的，就不怕远。",
    "别在该奋斗的年纪，选择了安逸。",
    "未来可期，人间值得。",
    "星光不问赶路人，时光不负有心人。",
    "半山腰总是拥挤的，你得去山顶看看。",
]


class QuoteManager:
    """语录管理器类"""

    def __init__(self, data_file: str = None):
        """
        初始化语录管理器

        Args:
            data_file: 数据文件路径（可选，默认为项目目录下的 quotes.json）
        """
        if data_file:
            self.data_file = os.path.abspath(data_file)
        else:
            # 使用绝对路径，确保开机自启动和手动运行使用同一文件
            self.data_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'quotes.json')
        self.quotes = []
        # 保护 quotes 的并发读写（可重入锁，允许方法间嵌套调用）
        self._lock = threading.RLock()
        self._load()

    def _load(self):
        """从文件加载语录数据，文件缺失或损坏时用默认语录初始化"""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if isinstance(data, list):
                    self.quotes = [str(q) for q in data if str(q).strip()]
            except (json.JSONDecodeError, ValueError):
                self.quotes = []

        if not self.quotes:
            # 首次运行 / 文件缺失 / 全部被删时，回退到默认语录
            self.quotes = list(DEFAULT_QUOTES)
            self._save()

    def _save(self) -> bool:
        """保存语录数据到文件"""
        with self._lock:
            try:
                with open(self.data_file, 'w', encoding='utf-8') as f:
                    json.dump(self.quotes, f, ensure_ascii=False, indent=2)
                return True
            except Exception as e:
                print(f"保存语录失败: {e}")
                return False

    def get_quotes(self) -> List[str]:
        """获取所有语录（返回副本，避免外部修改内部状态）"""
        with self._lock:
            return list(self.quotes)

    def add_quote(self, text: str) -> bool:
        """新增一条语录，成功返回 True；空内容或重复返回 False"""
        text = (text or '').strip()
        if not text:
            return False
        with self._lock:
            if text in self.quotes:
                return False
            self.quotes.append(text)
            return self._save()

    def remove_quote(self, index: int) -> bool:
        """按索引删除一条语录，成功返回 True"""
        with self._lock:
            if 0 <= index < len(self.quotes):
                self.quotes.pop(index)
                return self._save()
            return False

    def get_random_quote(self) -> Optional[str]:
        """随机获取一条语录；无可用语录时返回 None"""
        with self._lock:
            if not self.quotes:
                return None
            return random.choice(self.quotes)