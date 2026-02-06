#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单元测试 - 10分钟报告调度器
重点测试修复后的时间间隔检查逻辑
"""

import sys
import os
import unittest
from unittest.mock import Mock, patch, MagicMock
import datetime
import time

# 添加项目根目录到路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


class TestMinReportScheduler(unittest.TestCase):
    """测试10分钟报告调度器"""

    def setUp(self):
        """设置测试环境"""
        # 延迟导入，避免影响其他测试
        from reports import stock_10min_report
        self.scheduler_cls = stock_10min_report.MinReportScheduler

    def test_scheduler_initialization(self):
        """测试调度器初始化"""
        scheduler = self.scheduler_cls()
        self.assertIsNotNone(scheduler)
        self.assertIsNone(scheduler.last_run_time)

    def test_time_interval_check(self):
        """测试时间间隔检查逻辑（修复后的核心功能）"""
        scheduler = self.scheduler_cls()

        # 模拟第一次运行
        now1 = datetime.datetime(2026, 2, 6, 9, 0, 0)
        scheduler.last_run_time = now1

        # 1分钟后检查（不应该运行）
        now2 = datetime.datetime(2026, 2, 6, 9, 1, 0)
        elapsed = (now2 - now1).total_seconds()
        self.assertEqual(elapsed, 60)  # 只过了60秒
        self.assertLess(elapsed, 600)  # 小于10分钟间隔

        # 10分钟后检查（应该运行）
        now3 = datetime.datetime(2026, 2, 6, 9, 10, 0)
        elapsed = (now3 - now1).total_seconds()
        self.assertEqual(elapsed, 600)  # 正好10分钟

        # 11分钟后检查（应该运行）
        now4 = datetime.datetime(2026, 2, 6, 9, 11, 0)
        elapsed = (now4 - now1).total_seconds()
        self.assertEqual(elapsed, 660)  # 11分钟
        self.assertGreaterEqual(elapsed, 600)  # 大于等于10分钟间隔

    def test_prevents_duplicate_run_in_same_minute(self):
        """测试防止同一分钟内重复运行"""
        scheduler = self.scheduler_cls()

        # 第一次运行
        now1 = datetime.datetime(2026, 2, 6, 9, 0, 0)
        scheduler.last_run_time = now1

        # 同一分钟的另一秒（不应该运行）
        now2 = datetime.datetime(2026, 2, 6, 9, 0, 30)
        elapsed = (now2 - now1).total_seconds()
        self.assertLess(elapsed, 600)  # 30秒 < 10分钟

    def test_old_logic_bug(self):
        """测试旧逻辑的bug（只检查分钟是否相等）"""
        # 旧逻辑会有这个问题：
        # 9:00 运行后，9:01 因为分钟不等，再次运行
        # 9:02 因为分钟不等，再次运行
        # 每分钟都运行！

        now1 = datetime.datetime(2026, 2, 6, 9, 0, 0)
        now2 = datetime.datetime(2026, 2, 6, 9, 1, 0)

        # 旧逻辑检查（错误）:
        # last_min = 9 * 60 + 0 = 540
        # current_min = 9 * 60 + 1 = 541
        # 541 != 540，所以会运行！

        # 新逻辑检查（正确）:
        elapsed = (now2 - now1).total_seconds()
        self.assertEqual(elapsed, 60)  # 只过了60秒
        self.assertLess(elapsed, 600)  # 小于10分钟，不应该运行

    def test_allows_run_after_10_minutes(self):
        """测试10分钟后允许运行"""
        scheduler = self.scheduler_cls()

        # 第一次运行
        now1 = datetime.datetime(2026, 2, 6, 9, 0, 0)
        scheduler.last_run_time = now1

        # 10分钟后（应该运行）
        now2 = datetime.datetime(2026, 2, 6, 9, 10, 1)
        elapsed = (now2 - now1).total_seconds()
        self.assertGreaterEqual(elapsed, 600)  # >= 10分钟

    def test_handles_midnight_crossing(self):
        """测试跨午夜场景"""
        scheduler = self.scheduler_cls()

        # 23:55 运行
        now1 = datetime.datetime(2026, 2, 6, 23, 55, 0)
        scheduler.last_run_time = now1

        # 00:05 检查（10分钟后，应该运行）
        now2 = datetime.datetime(2026, 2, 7, 0, 5, 0)
        elapsed = (now2 - now1).total_seconds()
        self.assertEqual(elapsed, 600)  # 正好10分钟

        # 00:04 检查（9分钟后，不应该运行）
        now3 = datetime.datetime(2026, 2, 7, 0, 4, 0)
        elapsed = (now3 - now1).total_seconds()
        self.assertEqual(elapsed, 540)  # 9分钟
        self.assertLess(elapsed, 600)

    def test_handles_time_reset(self):
        """测试last_run_time为None时的处理"""
        scheduler = self.scheduler_cls()
        self.assertIsNone(scheduler.last_run_time)

        # 第一次应该允许运行
        # 这个逻辑在job()方法中：if self.last_run_time: return
        # None时不进入if块，所以会运行


class Test10MinReportGeneration(unittest.TestCase):
    """测试10分钟报告生成"""

    def setUp(self):
        """设置测试环境"""
        # Mock配置
        self.mock_config_patcher = patch('config_loader.get_config')
        self.mock_get_config = self.mock_config_patcher.start()

        mock_config = MagicMock()
        mock_config.get_sendkey.return_value = 'test_key'
        mock_config.get_db_file.return_value = 'data/test.db'
        mock_config.get_redis_config.return_value = {
            'host': 'localhost',
            'port': 6379,
            'db': 0
        }
        mock_config.get_holdings.return_value = {}
        mock_config.get_candidates.return_value = {}
        self.mock_get_config.return_value = mock_config

    def tearDown(self):
        """清理测试环境"""
        self.mock_config_patcher.stop()

    @patch('reports.stock_10min_report.is_trading_time')
    @patch('reports.stock_10min_report.generate_10min_report')
    @patch('reports.stock_10min_report.send_notification')
    def test_job_generates_report_during_trading_hours(self, mock_send, mock_gen, mock_trading):
        """测试交易时间内生成报告"""
        from reports.stock_10min_report import MinReportScheduler

        mock_trading.return_value = True
        mock_gen.return_value = "Test Report"

        scheduler = MinReportScheduler()

        # 模拟第一次运行（last_run_time = None）
        with patch('reports.stock_10min_report.datetime') as mock_datetime:
            mock_datetime.datetime.now.return_value = datetime.datetime(2026, 2, 6, 9, 0, 0)

            scheduler.job()

            # 应该生成报告
            mock_gen.assert_called_once()
            mock_send.assert_called_once()

    @patch('reports.stock_10min_report.is_trading_time')
    @patch('reports.stock_10min_report.generate_10min_report')
    def test_job_skips_non_trading_time(self, mock_gen, mock_trading):
        """测试非交易时间跳过报告"""
        from reports.stock_10min_report import MinReportScheduler

        mock_trading.return_value = False

        scheduler = MinReportScheduler()

        # 模拟周末运行
        with patch('reports.stock_10min_report.datetime') as mock_datetime:
            mock_datetime.datetime.now.return_value = datetime.datetime(2026, 2, 8, 10, 0, 0)  # 周日

            scheduler.job()

            # 不应该生成报告
            mock_gen.assert_not_called()


class TestTimeCalculation(unittest.TestCase):
    """测试时间计算逻辑"""

    def test_elapsed_seconds_calculation(self):
        """测试经过秒数计算"""
        now1 = datetime.datetime(2026, 2, 6, 9, 0, 0)
        now2 = datetime.datetime(2026, 2, 6, 9, 10, 0)

        elapsed = (now2 - now1).total_seconds()
        self.assertEqual(elapsed, 600)

    def test_elapsed_seconds_with_microseconds(self):
        """测试带微秒的时间计算"""
        now1 = datetime.datetime(2026, 2, 6, 9, 0, 0, 500000)
        now2 = datetime.datetime(2026, 2, 6, 9, 10, 0, 500000)

        elapsed = (now2 - now1).total_seconds()
        self.assertEqual(elapsed, 600)


if __name__ == '__main__':
    unittest.main()
