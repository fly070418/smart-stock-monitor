#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单元测试: trading/t0_helper.py (V2增强版)
测试做T信号分析功能 - 10因子评分系统
"""

import sys
import os
import unittest
from unittest.mock import Mock, patch, MagicMock

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestTechnicalIndicators(unittest.TestCase):
    """测试技术指标计算"""

    def setUp(self):
        """测试前准备"""
        # 导入TechnicalIndicators类 (它是独立的类，不是嵌套的)
        from trading.t0_helper import TechnicalIndicators
        self.indicators = TechnicalIndicators()

    def test_rsi_calculation(self):
        """测试RSI计算"""
        # 上涨趋势 - RSI应该较高
        rising_closes = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24]
        rsi = self.indicators.rsi(rising_closes, period=14)
        self.assertGreater(rsi, 50)
        self.assertLessEqual(rsi, 100)

        # 下跌趋势 - RSI应该较低
        falling_closes = [24, 23, 22, 21, 20, 19, 18, 17, 16, 15, 14, 13, 12, 11, 10]
        rsi = self.indicators.rsi(falling_closes, period=14)
        self.assertLess(rsi, 50)
        self.assertGreaterEqual(rsi, 0)

        # 数据不足 - 应该返回中性值
        short_closes = [10, 11, 12]
        rsi = self.indicators.rsi(short_closes, period=14)
        self.assertEqual(rsi, 50)

    def test_macd_calculation(self):
        """测试MACD计算"""
        closes = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20,
                  21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35]

        dif, dea, trend = self.indicators.macd(closes)

        self.assertIsNotNone(dif)
        self.assertIsNotNone(dea)
        self.assertIn(trend, [-1, 1])

        # 上涨趋势应该有正的DIF
        self.assertGreater(dif, 0)

        # 数据不足
        short_closes = [10, 11, 12]
        dif, dea, trend = self.indicators.macd(short_closes)
        self.assertIsNone(dif)
        self.assertIsNone(dea)

    def test_kdj_calculation(self):
        """测试KDJ计算"""
        highs = [12, 13, 14, 15, 16, 17, 18, 19, 20, 15]
        lows = [8, 9, 10, 11, 12, 13, 14, 15, 16, 11]
        closes = [10, 11, 12, 13, 14, 15, 16, 17, 18, 13]

        k, d, j = self.indicators.kdj(highs, lows, closes, n=9)

        self.assertIsNotNone(k)
        self.assertIsNotNone(d)
        self.assertIsNotNone(j)

        # KDJ值应该在0-100范围内
        self.assertGreaterEqual(k, 0)
        self.assertLessEqual(k, 100)

        # 数据不足
        short_data = [1, 2, 3]
        k, d, j = self.indicators.kdj(short_data, short_data, short_data, n=9)
        self.assertIsNone(k)

    def test_vwap_calculation(self):
        """测试VWAP计算"""
        prices = [10, 11, 12, 13, 14]
        volumes = [100, 200, 150, 180, 120]

        vwap = self.indicators.vwap(prices, volumes)

        self.assertIsNotNone(vwap)
        # VWAP应该接近加权平均
        expected = sum(p * v for p, v in zip(prices, volumes)) / sum(volumes)
        self.assertAlmostEqual(vwap, expected, places=2)

    def test_vwap_empty_data(self):
        """测试VWAP空数据"""
        vwap = self.indicators.vwap([], [])
        self.assertIsNone(vwap)

    def test_position_pct_calculation(self):
        """测试日内位置计算"""
        # 高位
        position = self.indicators.position_pct(18, 20, 10)
        self.assertEqual(position, 80)

        # 低位
        position = self.indicators.position_pct(12, 20, 10)
        self.assertEqual(position, 20)

        # 中位
        position = self.indicators.position_pct(15, 20, 10)
        self.assertEqual(position, 50)

        # 高低价相等
        position = self.indicators.position_pct(15, 15, 15)
        self.assertEqual(position, 50)

    def test_volume_ratio_calculation(self):
        """测试量比计算"""
        current_volume = 1000
        # 最后20个数据的平均
        volumes = [200, 300, 250, 400, 350, 300, 280, 320, 310, 290,
                   330, 270, 340, 360, 350, 380, 320, 310, 330, 100]

        vol_ratio = self.indicators.volume_ratio(current_volume, volumes)

        self.assertIsNotNone(vol_ratio)
        # volume_ratio使用最后20个数据的平均
        expected_avg = sum(volumes[-20:]) / 20
        expected_ratio = current_volume / expected_avg
        self.assertAlmostEqual(vol_ratio, expected_ratio, places=2)

    def test_ma_calculation(self):
        """测试均线计算"""
        data = [10, 11, 12, 13, 14, 15]

        # [10, 11, 12, 13, 14, 15], last 5 = [11, 12, 13, 14, 15] = 65/5 = 13
        ma5 = self.indicators.ma(data, 5)
        self.assertEqual(ma5, 13)

        ma10 = self.indicators.ma(data, 10)
        self.assertIsNone(ma10)  # 数据不足

    def test_bollinger_bands_calculation(self):
        """测试布林带计算"""
        prices = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20,
                  21, 22, 23, 24, 25, 26, 27, 28, 29]

        upper, middle, lower = self.indicators.bollinger_bands(prices, period=20, multiplier=2)

        self.assertIsNotNone(upper)
        self.assertIsNotNone(middle)
        self.assertIsNotNone(lower)

        # 中轨应该等于MA
        expected_ma = sum(prices[-20:]) / 20
        self.assertAlmostEqual(middle, expected_ma, places=2)

        # 上轨 > 中轨 > 下轨
        self.assertGreater(upper, middle)
        self.assertGreater(middle, lower)

        # 数据不足
        short_prices = [1, 2, 3]
        upper, middle, lower = self.indicators.bollinger_bands(short_prices)
        self.assertIsNone(upper)

    # ==================== 新增因子测试 ====================

    def test_ema_calculation(self):
        """测试EMA计算"""
        prices = [10, 11, 12, 13, 14, 15]
        ema5 = self.indicators.ema(prices, 5)
        self.assertIsNotNone(ema5)
        self.assertGreater(ema5, 0)

    def test_bollinger_position_calculation(self):
        """测试布林带位置计算"""
        upper, middle, lower = 30, 20, 10
        # 价格在上轨
        bb_pos = self.indicators.bollinger_position(30, upper, middle, lower)
        self.assertEqual(bb_pos, 100)
        # 价格在下轨
        bb_pos = self.indicators.bollinger_position(10, upper, middle, lower)
        self.assertEqual(bb_pos, 0)
        # 价格在中轨
        bb_pos = self.indicators.bollinger_position(20, upper, middle, lower)
        self.assertEqual(bb_pos, 50)

    def test_atr_calculation(self):
        """测试ATR计算"""
        highs = [15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29]
        lows = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24]
        closes = [12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26]

        atr = self.indicators.atr(highs, lows, closes, period=14)
        self.assertGreater(atr, 0)

    def test_minute_momentum_calculation(self):
        """测试分钟动量计算"""
        # 连续上涨
        rising_closes = [10, 11, 12, 13, 14, 15]
        up, down = self.indicators.minute_momentum(rising_closes)
        self.assertGreater(up, 0)
        self.assertEqual(down, 0)

        # 连续下跌
        falling_closes = [15, 14, 13, 12, 11, 10]
        up, down = self.indicators.minute_momentum(falling_closes)
        self.assertEqual(up, 0)
        self.assertGreater(down, 0)

    def test_distance_to_limit_calculation(self):
        """测试距离涨跌停计算"""
        prev_close = 10.0
        # 价格上涨
        dist = self.indicators.distance_to_limit(10.5, prev_close)
        # 涨停价11.0，距离10% - (10.5-10)/10 = 0.5，剩余11-10.5=0.5=5%
        self.assertGreater(dist, 0)

    def test_market_regime_detection(self):
        """测试市场环境识别"""
        # 趋势市（单边上涨）
        trend_prices = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29]
        regime = self.indicators.market_regime(trend_prices)
        self.assertIn(regime, ["trend", "range", "neutral"])

        # 震荡市
        range_prices = [15, 16, 14, 17, 13, 18, 12, 19, 11, 20, 10, 20, 11, 19, 12, 18, 13, 17, 14, 16]
        regime = self.indicators.market_regime(range_prices)
        self.assertIn(regime, ["trend", "range", "neutral"])


class TestTSignalScoring(unittest.TestCase):
    """测试做T信号评分系统 V2 - 10因子"""

    def setUp(self):
        """测试前准备"""
        from trading.t0_helper import TSignalAnalyzer
        self.analyzer = TSignalAnalyzer()

    def test_score_components(self):
        """测试评分组件计算 - 10因子"""
        # 测试技术指标计算 - 包含新因子
        signal_data = {
            'position': 80,
            'rsi': 75,
            'vwap_diff': 2.0,
            'volume_ratio': 2.5,
            'macd_trend': 1,
            'ma_diff_pct': 1.5,
            'bb_position': 85,
            'j': 110,
            'up_minutes': 4,
            'down_minutes': 0,
            'state': '持仓'
        }

        score, reasons = self.analyzer.calculate_score(signal_data)
        self.assertGreater(score, 50)
        self.assertIsInstance(reasons, list)

    def test_score_ranges(self):
        """测试评分范围"""
        # 10因子: 日内位置、RSI、VWAP、量比、MACD、MA、布林带、KDJ、动量、时间
        # 总分: 50基础分 +/- 各项加分

        # 测试高位场景
        position_80 = self.analyzer.indicators.position_pct(19.6, 20, 10)
        self.assertAlmostEqual(position_80, 96, places=2)  # (19.6-10)/(20-10) = 96%

        # 测试低位场景
        position_20 = self.analyzer.indicators.position_pct(12, 20, 10)
        self.assertEqual(position_20, 20)

    def test_dynamic_weights(self):
        """测试动态权重"""
        weights_trend = self.analyzer.WEIGHTS['trend']
        weights_range = self.analyzer.WEIGHTS['range']
        weights_neutral = self.analyzer.WEIGHTS['neutral']

        # 趋势市MACD权重应该更高
        self.assertGreater(weights_trend['macd'], weights_range['macd'])

        # 震荡市布林带权重应该更高
        self.assertGreater(weights_range['boll'], weights_trend['boll'])

        # 震荡市KDJ权重应该更高
        self.assertGreater(weights_range['kdj'], weights_trend['kdj'])

    def test_new_factors_in_signal_data(self):
        """测试新因子在信号数据中的存在"""
        signal_data = {
            'position': 50,
            'rsi': 50,
            'vwap_diff': 0,
            'volume_ratio': 1,
            'macd_trend': 0,
            'ma_diff_pct': 0,
            'bb_position': 50,
            'j': 50,
            'up_minutes': 0,
            'down_minutes': 0,
            'state': '持仓'
        }

        score, reasons = self.analyzer.calculate_score(signal_data)
        # 中性场景得分应该接近50
        self.assertAlmostEqual(score, 50, delta=20)


class TestTSignalDailyLimit(unittest.TestCase):
    """测试每天状态管理"""

    def setUp(self):
        """测试前准备"""
        from trading.t0_helper import TSignalAnalyzer
        self.analyzer = TSignalAnalyzer()

    def test_daily_state_initialization(self):
        """测试每日状态初始化"""
        state = self.analyzer.get_state('测试股票')
        self.assertEqual(state['state'], '持仓')

    def test_set_state_after_sell(self):
        """测试卖出后状态变化"""
        self.analyzer.set_state('测试股票', '空仓', 15.0)
        state = self.analyzer.get_state('测试股票')
        self.assertEqual(state['state'], '空仓')
        self.assertEqual(state['price'], 15.0)
        self.assertIn('time', state)

    def test_set_state_after_buy(self):
        """测试买回后状态变化"""
        # 先卖出
        self.analyzer.set_state('测试股票', '空仓', 15.0)
        # 再买回
        self.analyzer.set_state('测试股票', '持仓', 14.0)
        state = self.analyzer.get_state('测试股票')
        self.assertEqual(state['state'], '持仓')
        self.assertEqual(state['price'], 14.0)


if __name__ == '__main__':
    unittest.main()
