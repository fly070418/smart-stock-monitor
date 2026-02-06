#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日志工具模块
提供统一的日志记录功能
"""

import logging
import os
from datetime import datetime
from typing import Optional


class StockLogger:
    """股票系统日志器"""

    def __init__(self, name: str, log_dir: str = "logs", level: int = logging.INFO):
        """
        初始化日志器

        Args:
            name: 日志器名称
            log_dir: 日志目录
            level: 日志级别
        """
        self.name = name
        self.log_dir = log_dir

        # 确保日志目录存在
        os.makedirs(log_dir, exist_ok=True)

        # 创建日志器
        self.logger = logging.getLogger(name)
        self.logger.setLevel(level)

        # 避免重复添加处理器
        if not self.logger.handlers:
            # 控制台处理器
            console_handler = logging.StreamHandler()
            console_handler.setLevel(level)
            console_formatter = logging.Formatter(
                '[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            console_handler.setFormatter(console_formatter)
            self.logger.addHandler(console_handler)

            # 文件处理器
            today = datetime.now().strftime('%Y%m%d')
            log_file = os.path.join(log_dir, f"{name}_{today}.log")
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(level)
            file_formatter = logging.Formatter(
                '[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            file_handler.setFormatter(file_formatter)
            self.logger.addHandler(file_handler)

    def info(self, msg: str):
        """记录信息日志"""
        self.logger.info(msg)

    def warning(self, msg: str):
        """记录警告日志"""
        self.logger.warning(msg)

    def error(self, msg: str):
        """记录错误日志"""
        self.logger.error(msg)

    def debug(self, msg: str):
        """记录调试日志"""
        self.logger.debug(msg)

    def critical(self, msg: str):
        """记录严重错误日志"""
        self.logger.critical(msg)

    def exception(self, msg: str):
        """记录异常日志"""
        self.logger.exception(msg)


def get_logger(name: str, log_dir: str = "logs", level: int = logging.INFO) -> StockLogger:
    """
    获取日志器实例

    Args:
        name: 日志器名称
        log_dir: 日志目录
        level: 日志级别

    Returns:
        StockLogger实例
    """
    return StockLogger(name, log_dir, level)
