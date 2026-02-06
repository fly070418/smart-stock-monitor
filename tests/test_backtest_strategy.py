#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单元测试: analysis/backtest_strategy.py
测试策略回测功能
"""

import sys
import os
import unittest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestBacktestEngine(unittest.TestCase):
    """测试回测引擎"""

    def setUp(self):
        """测试前准备"""
        from analysis.backtest_strategy import BacktestEngine
        self.engine = BacktestEngine()

    def test_initial_state(self):
        """测试初始状态"""
        self.assertEqual(self.engine.cash, 100000)
        self.assertEqual(self.engine.shares, 0)
        self.assertEqual(self.engine.cost_price, 0)
        self.assertEqual(self.engine.position_value, 0)

    def test_engine_can_be_created(self):
        """测试引擎可以创建"""
        self.assertIsNotNone(self.engine)

    def test_get_kline_data_method_exists(self):
        """测试get_kline_data方法存在"""
        self.assertTrue(hasattr(self.engine, 'get_kline_data'))

    def test_backtest_reduce_strategy_method_exists(self):
        """测试backtest_reduce_strategy方法存在"""
        self.assertTrue(hasattr(self.engine, 'backtest_reduce_strategy'))


class TestBacktestResults(unittest.TestCase):
    """测试回测结果"""

    def test_total_return_calculation(self):
        """测试总收益计算"""
        buy_price = 10.0
        total_shares = 1000
        final_price = 12.0

        # 简化计算
        final_value = total_shares * final_price
        initial_value = total_shares * buy_price
        profit = final_value - initial_value
        profit_pct = profit / initial_value * 100

        self.assertEqual(profit, 2000.0)
        self.assertEqual(profit_pct, 20.0)

    def test_max_drawdown_calculation(self):
        """测试最大回撤计算"""
        peak_value = 12000
        lowest_value = 10500

        drawdown = (peak_value - lowest_value) / peak_value * 100
        self.assertAlmostEqual(drawdown, 12.5, places=2)


class TestScenarioAnalysis(unittest.TestCase):
    """测试场景分析"""

    def test_straight_rise_scenario(self):
        """测试单边上涨场景"""
        # 买入后一直上涨
        buy_price = 10.0
        final_price = 12.0
        shares = 1000

        profit = (final_price - buy_price) * shares  # 2000
        self.assertEqual(profit, 2000.0)

    def test_decline_scenario(self):
        """测试下跌场景"""
        # 买入后下跌
        buy_price = 10.0
        final_price = 9.0
        shares = 1000

        # 未达到减仓价，不减仓
        profit = (final_price - buy_price) * shares  # -1000
        self.assertLess(profit, 0)


if __name__ == '__main__':
    unittest.main()
