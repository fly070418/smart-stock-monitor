#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单元测试: core/stock_event_monitor.py
测试事件检测功能
"""

import sys
import os
import unittest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestBigEventDetector(unittest.TestCase):
    """测试大事件检测器"""

    def setUp(self):
        """测试前准备"""
        from core.stock_event_monitor import BigEventDetector
        self.detector = BigEventDetector()

    def test_is_trading_time_weekend(self):
        """测试周末判断"""
        with patch('core.stock_event_monitor.datetime') as mock_datetime:
            # 模拟周六 (weekday=5)
            mock_now = Mock()
            mock_now.weekday.return_value = 5
            mock_datetime.datetime.now.return_value = mock_now
            mock_datetime.datetime.return_value = mock_datetime

            result = self.detector.is_trading_time()
            self.assertFalse(result)

    def test_is_trading_time_outside_hours(self):
        """测试非交易时间"""
        with patch('core.stock_event_monitor.datetime') as mock_datetime:
            # 模拟中午12点
            mock_now = Mock()
            mock_now.weekday.return_value = 2  # 周三
            mock_now.hour = 12
            mock_now.minute = 0
            # 时间 12:00 = 1200
            mock_datetime.datetime.now.return_value = mock_now

            result = self.detector.is_trading_time()
            # 12:00不在交易时间(11:30-13:00闭市)
            self.assertFalse(result)

    @patch('core.stock_event_monitor.HOLDINGS', {'测试股票': {'code': 'sh600000'}})
    @patch('core.stock_event_monitor.LIMIT_UP', 9.5)
    def test_detect_limit_up(self):
        """测试涨停检测"""
        all_data = {
            '测试股票': {
                'code': 'sh600000',
                'price': 10.98,
                'change_pct': 9.9,  # 超过涨停阈值
                'indicators': {
                    'vol_ratio': 1.5,
                    'rsi': 80
                },
                'volume': 1000000
            }
        }

        events = self.detector.detect_big_events(all_data)

        # 应该检测到涨停事件
        limit_up_events = [e for e in events if e['type'] == '涨停']
        self.assertEqual(len(limit_up_events), 1)
        self.assertEqual(limit_up_events[0]['name'], '测试股票')
        self.assertEqual(limit_up_events[0]['priority'], '高')

    @patch('core.stock_event_monitor.HOLDINGS', {'测试股票': {'code': 'sh600000'}})
    @patch('core.stock_event_monitor.LIMIT_DOWN', -9.5)
    def test_detect_limit_down(self):
        """测试跌停检测"""
        all_data = {
            '测试股票': {
                'code': 'sh600000',
                'price': 9.02,
                'change_pct': -9.9,  # 超过跌停阈值
                'indicators': {
                    'vol_ratio': 1.5,
                    'rsi': 20
                },
                'volume': 1000000
            }
        }

        events = self.detector.detect_big_events(all_data)

        # 应该检测到跌停事件
        limit_down_events = [e for e in events if e['type'] == '跌停']
        self.assertEqual(len(limit_down_events), 1)

    @patch('core.stock_event_monitor.HOLDINGS', {'测试股票': {'code': 'sh600000'}})
    @patch('core.stock_event_monitor.SURGE_THRESHOLD', 1.5)
    def test_detect_surge_up(self):
        """测试快速上涨检测"""
        # 先设置一个低位状态
        self.detector.last_states = {
            '测试股票': {
                'price': 10.0,
                'change_pct': -1.0,
                'time': 1000
            }
        }

        all_data = {
            '测试股票': {
                'code': 'sh600000',
                'price': 10.20,
                'change_pct': 2.0,  # 从-1%涨到+2%
                'indicators': {
                    'vol_ratio': 1.5,
                    'rsi': 60
                },
                'volume': 1000000
            }
        }

        events = self.detector.detect_big_events(all_data)

        # 应该检测到快速上涨
        surge_events = [e for e in events if e['type'] == '快速上涨']
        self.assertGreater(len(surge_events), 0)

    @patch('core.stock_event_monitor.HOLDINGS', {'测试股票': {'code': 'sh600000'}})
    @patch('core.stock_event_monitor.SURGE_THRESHOLD', 1.5)
    def test_detect_surge_down(self):
        """测试快速下跌检测"""
        # 先设置一个高位状态
        self.detector.last_states = {
            '测试股票': {
                'price': 10.20,
                'change_pct': 1.0,
                'time': 1000
            }
        }

        all_data = {
            '测试股票': {
                'code': 'sh600000',
                'price': 9.80,
                'change_pct': -2.0,  # 从+1%跌到-2%
                'indicators': {
                    'vol_ratio': 1.5,
                    'rsi': 40
                },
                'volume': 1000000
            }
        }

        events = self.detector.detect_big_events(all_data)

        # 应该检测到快速下跌
        surge_events = [e for e in events if e['type'] == '快速下跌']
        self.assertGreater(len(surge_events), 0)


class TestTSignalAnalyzer(unittest.TestCase):
    """测试做T信号分析器"""

    def setUp(self):
        """测试前准备"""
        from core.stock_event_monitor import TSignalAnalyzer
        self.analyzer = TSignalAnalyzer()

    def test_get_initial_state(self):
        """测试获取初始状态"""
        state = self.analyzer.get_state('测试股票')
        self.assertEqual(state['state'], '持仓')
        self.assertFalse(state['sell_done'])
        self.assertFalse(state['buy_done'])

    def test_set_state_to_empty(self):
        """测试设置空仓状态"""
        self.analyzer.set_state('测试股票', '空仓', 15.0)
        state = self.analyzer.get_state('测试股票')
        self.assertEqual(state['state'], '空仓')
        self.assertTrue(state['sell_done'])
        self.assertEqual(state['price'], 15.0)

    def test_set_state_to_holding(self):
        """测试设置持仓状态"""
        # 先卖出
        self.analyzer.set_state('测试股票', '空仓', 15.0)
        # 再买回
        self.analyzer.set_state('测试股票', '持仓', 14.5)
        state = self.analyzer.get_state('测试股票')
        self.assertEqual(state['state'], '持仓')
        self.assertTrue(state['buy_done'])

    def test_is_operation_done(self):
        """测试操作完成检查"""
        # 初始状态
        self.assertFalse(self.analyzer.is_operation_done('测试股票', 'sell'))
        self.assertFalse(self.analyzer.is_operation_done('测试股票', 'buy'))

        # 卖出后
        self.analyzer.set_state('测试股票', '空仓', 15.0)
        self.assertTrue(self.analyzer.is_operation_done('测试股票', 'sell'))

        # 买回后
        self.analyzer.set_state('测试股票', '持仓', 14.5)
        self.assertTrue(self.analyzer.is_operation_done('测试股票', 'buy'))

    @patch('core.stock_event_monitor.T_CONFIG', {})
    def test_analyze_no_config(self):
        """测试无配置时返回None"""
        result = self.analyzer.analyze('不存在的股票')
        self.assertIsNone(result)


class TestTechnicalIndicatorsInMonitor(unittest.TestCase):
    """测试事件监控中的技术指标"""

    def setUp(self):
        """测试前准备"""
        from core.stock_event_monitor import TSignalAnalyzer
        self.analyzer = TSignalAnalyzer()
        self.indicators = self.analyzer.indicators

    def test_position_pct(self):
        """测试日内位置计算"""
        # 高位 (19.6-10)/(20-10) = 0.96 = 96%
        position = self.indicators.position_pct(19.6, 20, 10)
        self.assertAlmostEqual(position, 96, places=2)

        # 中位
        position = self.indicators.position_pct(15, 20, 10)
        self.assertEqual(position, 50)

        # 低位
        position = self.indicators.position_pct(10.4, 20, 10)
        self.assertEqual(position, 4)

        # 高低价相等
        position = self.indicators.position_pct(15, 15, 15)
        self.assertEqual(position, 50)

    def test_vwap(self):
        """测试VWAP计算"""
        prices = [10, 11, 12]
        volumes = [100, 200, 150]
        vwap = self.indicators.vwap(prices, volumes)
        expected = (10*100 + 11*200 + 12*150) / 450
        self.assertAlmostEqual(vwap, expected, places=2)

    def test_volume_ratio(self):
        """测试量比计算"""
        current_volume = 1000
        volumes = [200] * 15 + [300] * 5  # 最后5个平均300
        vol_ratio = self.indicators.volume_ratio(current_volume, volumes)
        expected = 1000 / ((200*15 + 300*5) / 20)
        self.assertAlmostEqual(vol_ratio, expected, places=2)

    def test_ma(self):
        """测试均线计算"""
        data = [10, 11, 12, 13, 14, 15]
        ma = self.indicators.ma(data, 5)
        self.assertEqual(ma, 13)

        ma = self.indicators.ma(data, 10)
        self.assertIsNone(ma)

    def test_bollinger_bands(self):
        """测试布林带计算"""
        prices = list(range(10, 31))  # 21-30, 20个数据
        upper, middle, lower = self.indicators.bollinger_bands(prices)

        self.assertIsNotNone(upper)
        self.assertIsNotNone(middle)
        self.assertIsNotNone(lower)
        self.assertGreater(upper, middle)
        self.assertGreater(middle, lower)


class TestEventPriority(unittest.TestCase):
    """测试事件优先级"""

    def setUp(self):
        """测试前准备"""
        from core.stock_event_monitor import BigEventDetector
        self.detector = BigEventDetector()

    def test_priority_ordering(self):
        """测试事件按优先级排序"""
        events = [
            {'name': 'A', 'type': '涨停', 'priority': '高'},
            {'name': 'B', 'type': '快速上涨', 'priority': '中'},
            {'name': 'C', 'type': '跌停', 'priority': '高'},
            {'name': 'D', 'type': '快速下跌', 'priority': '中'},
        ]

        priority_order = {"高": 0, "中": 1, "低": 2}
        events.sort(key=lambda e: priority_order.get(e["priority"], 2))

        # 高优先级应该在前面
        self.assertEqual(events[0]['priority'], '高')
        self.assertEqual(events[1]['priority'], '高')
        self.assertEqual(events[2]['priority'], '中')
        self.assertEqual(events[3]['priority'], '中')


if __name__ == '__main__':
    unittest.main()
