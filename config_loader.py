#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置文件读取模块
从config.ini读取配置信息
"""

import configparser
import os
from pathlib import Path

# 配置文件路径
CONFIG_FILE = "config.ini"
DEFAULT_DB_FILE = "data/stock_data.db"

class Config:
    """配置类"""

    def __init__(self, config_file=None):
        """初始化配置"""
        self.config_file = config_file or CONFIG_FILE
        self.config = configparser.ConfigParser()
        self._load()

    def _load(self):
        """加载配置文件"""
        if not os.path.exists(self.config_file):
            raise FileNotFoundError(f"配置文件不存在: {self.config_file}\n请复制 config.ini.example 为 config.ini 并修改配置")

        self.config.read(self.config_file, encoding='utf-8')

    def get_redis_config(self):
        """获取Redis配置"""
        return {
            "host": self.config.get("Redis", "host", fallback="127.0.0.1"),
            "port": self.config.getint("Redis", "port", fallback=6379),
            "db": self.config.getint("Redis", "db", fallback=0),
        }

    def get_sendkey(self):
        """获取Server酱SendKey"""
        return self.config.get("Notification", "sendkey", fallback="")

    def get_db_file(self):
        """获取数据库文件路径"""
        return self.config.get("Database", "db_file", fallback=DEFAULT_DB_FILE)

    def get_holdings(self):
        """获取持仓配置"""
        holdings = {}
        if self.config.has_section("Holding"):
            for name, value in self.config.items("Holding"):
                parts = value.split("|")
                if len(parts) >= 3:
                    holdings[name] = {
                        "code": parts[0].strip(),
                        "cost": float(parts[1]),
                        "shares": int(parts[2]),
                    }
        return holdings

    def get_t_config(self):
        """获取做T配置"""
        t_config = {}
        if self.config.has_section("TTrading"):
            for name, value in self.config.items("TTrading"):
                parts = value.split("|")
                if len(parts) >= 6:
                    t_config[name] = {
                        "code": parts[0].strip(),
                        "t_shares": int(parts[1]),
                        "sell_range": (float(parts[2]), float(parts[3])),
                        "buy_back_range": (float(parts[4]), float(parts[5])),
                    }
        return t_config

    def get_candidates(self):
        """获取候选股票池"""
        candidates = {}
        if self.config.has_section("Candidates"):
            for name, value in self.config.items("Candidates"):
                parts = value.split("|")
                if len(parts) >= 2:
                    candidates[name] = {
                        "code": parts[0].strip(),
                        "sector": parts[1].strip(),
                    }
        return candidates

    def get_thresholds(self):
        """获取事件阈值"""
        return {
            "surge_up": self.config.getfloat("Thresholds", "surge_up", fallback=2.0),
            "surge_down": self.config.getfloat("Thresholds", "surge_down", fallback=-2.0),
            "volume_surge": self.config.getfloat("Thresholds", "volume_surge", fallback=3.0),
            "limit_up": self.config.getfloat("Thresholds", "limit_up", fallback=9.8),
            "limit_down": self.config.getfloat("Thresholds", "limit_down", fallback=-9.8),
        }

    def get_cooldowns(self):
        """获取事件冷却时间（秒）"""
        return {
            "涨停": self.config.getint("Cooldowns", "limit_up", fallback=1800),
            "跌停": self.config.getint("Cooldowns", "limit_down", fallback=1800),
            "猛涨": self.config.getint("Cooldowns", "surge_up", fallback=600),
            "猛跌": self.config.getint("Cooldowns", "surge_down", fallback=600),
            "放量突破": self.config.getint("Cooldowns", "volume_surge", fallback=600),
            "做T-卖出": self.config.getint("Cooldowns", "t_sell", fallback=300),
            "做T-买回": self.config.getint("Cooldowns", "t_buy", fallback=300),
            "大幅亏损": self.config.getint("Cooldowns", "big_loss", fallback=3600),
        }

    def get_price_change_threshold(self):
        """获取价格变化阈值（元）"""
        return self.config.getfloat("Thresholds", "price_change", fallback=0.5)

    def get_schedule(self):
        """获取报告时间配置"""
        return {
            "daily_report_time": self.config.get("Schedule", "daily_report_time", fallback="15:10"),
            "report_morning_start": self.config.get("Schedule", "report_morning_start", fallback="09:15"),
            "report_morning_end": self.config.get("Schedule", "report_morning_end", fallback="11:30"),
            "report_afternoon_start": self.config.get("Schedule", "report_afternoon_start", fallback="13:00"),
            "report_afternoon_end": self.config.get("Schedule", "report_afternoon_end", fallback="15:00"),
        }


# 全局配置实例
config = Config()


def get_config():
    """获取配置实例"""
    return config
