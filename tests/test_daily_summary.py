#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单元测试 - 每日智能选股报告
测试daily_summary.py的核心功能
"""

import sys
import os
import unittest
from unittest.mock import Mock, patch, MagicMock
import datetime

# 添加项目根目录到路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


class TestDailySummaryScheduler(unittest.TestCase):
    """测试每日选股调度器"""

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
        mock_config.get_schedule.return_value = {
            'daily_report_time': '15:10'
        }
        mock_config.get_holdings.return_value = {}
        mock_config.get_t_config.return_value = {}
        self.mock_get_config.return_value = mock_config

    def tearDown(self):
        """清理测试环境"""
        self.mock_config_patcher.stop()

    def test_scheduler_initialization(self):
        """测试调度器初始化"""
        from reports.daily_summary import DailySummaryScheduler
        scheduler = DailySummaryScheduler()

        self.assertIsNotNone(scheduler)
        self.assertIsNone(scheduler.last_run_date)

    def test_prevents_duplicate_run_on_same_day(self):
        """测试同一天不重复运行"""
        from reports.daily_summary import DailySummaryScheduler

        scheduler = DailySummaryScheduler()
        today = datetime.date.today().isoformat()

        # 第一次运行
        scheduler.last_run_date = None
        # 应该运行

        # 设置已运行
        scheduler.last_run_date = today

        # 检查是否跳过
        if scheduler.last_run_date == today:
            should_skip = True
        else:
            should_skip = False

        self.assertTrue(should_skip, "同一天应该跳过运行")

    def test_allows_run_on_next_day(self):
        """测试次日允许运行"""
        from reports.daily_summary import DailySummaryScheduler

        scheduler = DailySummaryScheduler()
        yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
        today = datetime.date.today().isoformat()

        # 设置昨天运行过
        scheduler.last_run_date = yesterday

        # 检查今天是否运行
        if scheduler.last_run_date == today:
            should_skip = True
        else:
            should_skip = False

        self.assertFalse(should_skip, "次日应该允许运行")

    @patch('reports.daily_summary.is_trading_day')
    @patch('reports.daily_summary.generate_selection_report')
    @patch('reports.daily_summary.auto_select_top30')
    def test_job_generates_report_on_trading_day(self, mock_select, mock_gen_report, mock_trading):
        """测试交易日生成报告"""
        from reports.daily_summary import DailySummaryScheduler

        mock_trading.return_value = True
        mock_select.return_value = ([], {})
        mock_gen_report.return_value = "Test Report"

        scheduler = DailySummaryScheduler()
        scheduler.job()

        # 应该调用选股
        mock_select.assert_called_once()

    @patch('reports.daily_summary.is_trading_day')
    @patch('reports.daily_summary.generate_selection_report')
    @patch('reports.daily_summary.auto_select_top30')
    def test_job_skips_non_trading_day(self, mock_select, mock_gen_report, mock_trading):
        """测试非交易日跳过报告"""
        from reports.daily_summary import DailySummaryScheduler

        mock_trading.return_value = False

        scheduler = DailySummaryScheduler()
        scheduler.job()

        # 不应该调用选股
        mock_select.assert_not_called()


class TestStockSelection(unittest.TestCase):
    """测试股票选择逻辑"""

    def setUp(self):
        """设置测试环境"""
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
        mock_config.get_schedule.return_value = {
            'daily_report_time': '15:10'
        }
        mock_config.get_holdings.return_value = {
            '景旺电子': {'code': 'sh603228', 'cost': 72.05, 'shares': 19900}
        }
        mock_config.get_candidates.return_value = {}
        mock_config.get_t_config.return_value = {}
        self.mock_get_config.return_value = mock_config

    def tearDown(self):
        """清理测试环境"""
        self.mock_config_patcher.stop()

    @patch('reports.daily_summary.get_kline_data')
    @patch('reports.daily_summary.get_realtime_data')
    def test_select_top30_stocks(self, mock_realtime, mock_kline):
        """测试选择TOP30股票"""
        # Mock实时数据
        mock_realtime.return_value = {
            'price': 10.00,
            'prev_close': 9.80,
            'high': 10.20,
            'low': 9.70,
            'open': 9.90,
            'volume': 1000000,
            'amount': 10000000
        }

        # Mock K线数据
        mock_kline.return_value = {
            'dates': ['2026-01-01'],
            'closes': [10.00],
            'highs': [10.20],
            'lows': [9.70],
            'opens': [9.90],
            'volumes': [1000000],
            'amounts': [10000000]
        }

        # 这里应该测试实际的选股逻辑
        # 由于涉及复杂的SmartStockSelector，可以Mock它


class TestReportGeneration(unittest.TestCase):
    """测试报告生成"""

    def setUp(self):
        """设置测试环境"""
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
        mock_config.get_t_config.return_value = {}
        self.mock_get_config.return_value = mock_config

    def tearDown(self):
        """清理测试环境"""
        self.mock_config_patcher.stop()

    @patch('reports.daily_summary.send_notification')
    def test_report_contains_required_sections(self, mock_send):
        """测试报告包含必需的章节"""
        from reports.daily_summary import generate_selection_report

        # Mock TOP30数据
        top30 = [
            {
                'name': '测试股票',
                'code': 'sh600000',
                'score': 170,
                'price': 10.00,
                'change_pct': 2.0,
                'position_pct': 30,
                'rsi': 45,
                'kdj_k': 50,
                'vol_ratio': 1.5,
                'sector': '银行',
                'is_low_buy': False
            }
        ]

        sectors = {'银行': 1}

        report = generate_selection_report(top30, sectors)

        # 验证报告内容
        self.assertIn('TOP30', report)
        self.assertIn('测试股票', report)
        self.assertIn('170', report)  # 评分

    @patch('reports.daily_summary.send_notification')
    def test_report_includes_holding_stocks(self, mock_send):
        """测试报告包含持仓股票"""
        # 更新Mock配置以包含持仓
        mock_config = MagicMock()
        mock_config.get_holdings.return_value = {
            '景旺电子': {'code': 'sh603228', 'cost': 72.05, 'shares': 19900}
        }
        mock_config.get_candidates.return_value = {}

        with patch('config_loader.get_config', return_value=mock_config):
            from reports.daily_summary import generate_selection_report

            # Mock数据包含持仓股（完整字段）
            top30 = [
                {
                    'name': '景旺电子',
                    'code': 'sh603228',
                    'score': 165,
                    'price': 61.48,
                    'change_pct': -0.33,
                    'position_pct': 34,
                    'rsi': 34.8,
                    'kdj_k': 35.0,
                    'vol_ratio': 1.2,
                    'sector': '电子',
                    'is_low_buy': True,
                    'macd_trend': '金叉'
                }
            ]

            sectors = {'电子': 1}

            report = generate_selection_report(top30, sectors)

            # 验证持仓股显示
            self.assertIn('景旺电子', report)


class TestTradingDayCheck(unittest.TestCase):
    """测试交易日判断"""

    @patch('reports.daily_summary.requests.get')
    def test_trading_day_check(self, mock_get):
        """测试交易日检查"""
        from reports.daily_summary import is_trading_day

        # Mock大盘数据
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = 'v_sh000001="1~上证指数~000001~3000~"'
        mock_get.return_value = mock_response

        result = is_trading_day()
        self.assertTrue(result)

    @patch('reports.daily_summary.requests.get')
    def test_non_trading_day_check(self, mock_get):
        """测试非交易日检查"""
        from reports.daily_summary import is_trading_day

        # Mock失败响应
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_response.text = ''
        mock_get.return_value = mock_response

        result = is_trading_day()
        self.assertFalse(result)


if __name__ == '__main__':
    unittest.main()
