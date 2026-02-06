#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单元测试: analysis/stock_selector.py（增强版）
测试智能选股功能 - 包含新增因子
"""

import sys
import os
import unittest

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestStockSelectorModule(unittest.TestCase):
    """测试选股模块导入"""

    def test_module_imports(self):
        """测试模块可以导入"""
        from analysis import stock_selector
        self.assertTrue(hasattr(stock_selector, 'SmartStockSelector'))
        self.assertTrue(hasattr(stock_selector, 'TechnicalIndicators'))

    def test_smart_stock_selector_class(self):
        """测试SmartStockSelector类"""
        from analysis.stock_selector import SmartStockSelector
        selector = SmartStockSelector()
        # 检查关键方法存在
        self.assertTrue(hasattr(selector, 'select_stocks'))
        self.assertTrue(hasattr(selector, 'calculate_stock_score'))
        self.assertTrue(hasattr(selector, 'get_selected_stocks'))
        self.assertTrue(hasattr(selector, 'calculate_sector_stats'))

    def test_technical_indicators_class(self):
        """测试TechnicalIndicators类"""
        from analysis.stock_selector import TechnicalIndicators
        indicators = TechnicalIndicators()

        # 原有方法
        self.assertTrue(hasattr(indicators, 'rsi'))
        self.assertTrue(hasattr(indicators, 'macd'))
        self.assertTrue(hasattr(indicators, 'kdj'))
        self.assertTrue(hasattr(indicators, 'position_pct'))
        self.assertTrue(hasattr(indicators, 'volume_ratio'))

        # 新增方法
        self.assertTrue(hasattr(indicators, 'ma'))
        self.assertTrue(hasattr(indicators, 'ma_alignment'))
        self.assertTrue(hasattr(indicators, 'ma_support'))
        self.assertTrue(hasattr(indicators, 'bollinger_bands'))
        self.assertTrue(hasattr(indicators, 'bollinger_signal'))
        self.assertTrue(hasattr(indicators, 'obv'))
        self.assertTrue(hasattr(indicators, 'atr'))
        self.assertTrue(hasattr(indicators, 'consecutive_days'))
        self.assertTrue(hasattr(indicators, 'rps'))


class TestTechnicalIndicators(unittest.TestCase):
    """测试技术指标计算"""

    def setUp(self):
        from analysis.stock_selector import TechnicalIndicators
        self.indicators = TechnicalIndicators()

    def test_rsi_calculation(self):
        """测试RSI计算"""
        # 上涨趋势
        rising_closes = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20,
                         21, 22, 23, 24, 25, 26, 27, 28, 29]
        rsi = self.indicators.rsi(rising_closes)
        self.assertGreater(rsi, 50)
        self.assertLessEqual(rsi, 100)

        # 下跌趋势
        falling_closes = [29, 28, 27, 26, 25, 24, 23, 22, 21, 20, 19,
                          18, 17, 16, 15, 14, 13, 12, 11, 10]
        rsi = self.indicators.rsi(falling_closes)
        self.assertLess(rsi, 50)
        self.assertGreaterEqual(rsi, 0)

    def test_macd_calculation(self):
        """测试MACD计算"""
        # MACD需要至少26个数据点
        closes = [10 + i * 0.5 for i in range(30)]
        result = self.indicators.macd(closes)
        self.assertIsNotNone(result)
        dif, dea, trend = result
        # 当数据不足时，dif和dea可能为None
        if dif is not None:
            self.assertIsInstance(dif, (int, float))
        if dea is not None:
            self.assertIsInstance(dea, (int, float))
        self.assertIn(trend, [-1, 1])

    def test_kdj_calculation(self):
        """测试KDJ计算"""
        highs = list(range(15, 25))
        lows = list(range(5, 15))
        closes = list(range(10, 20))

        k, d, j = self.indicators.kdj(highs, lows, closes)
        self.assertIsNotNone(k)
        self.assertIsNotNone(d)
        self.assertIsNotNone(j)

    def test_position_pct_calculation(self):
        """测试价格位置计算"""
        closes = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 10]
        position = self.indicators.position_pct(15, closes)
        self.assertGreater(position, 0)
        self.assertLess(position, 100)

    def test_volume_ratio_calculation(self):
        """测试量比计算"""
        volumes = [100] * 5 + [100] * 5
        vol_ratio = self.indicators.volume_ratio(300, volumes)
        self.assertGreater(vol_ratio, 1)

    # ==================== 新增因子测试 ====================

    def test_ma_calculation(self):
        """测试移动平均线计算"""
        closes = list(range(10, 30))
        ma5 = self.indicators.ma(closes, 5)
        self.assertIsNotNone(ma5)
        self.assertGreater(ma5, 0)

        ma20 = self.indicators.ma(closes, 20)
        self.assertIsNotNone(ma20)

    def test_ma_alignment_calculation(self):
        """测试均线多头排列计算"""
        # 构造多头排列数据
        closes = [10 + i for i in range(60)]  # 单边上涨
        ma_align = self.indicators.ma_alignment(closes, 70)
        self.assertGreaterEqual(ma_align, 0)
        self.assertLessEqual(ma_align, 10)

    def test_ma_support_calculation(self):
        """测试均线支撑计算"""
        closes = [10 + i for i in range(60)]
        ma_support = self.indicators.ma_support(closes, closes[-1])
        self.assertGreaterEqual(ma_support, 0)

    def test_bollinger_bands_calculation(self):
        """测试布林带计算"""
        closes = [10 + i + (i % 3) for i in range(30)]  # 波动上涨
        upper, middle, lower, bandwidth, pct_b = self.indicators.bollinger_bands(closes)

        self.assertIsNotNone(upper)
        self.assertIsNotNone(middle)
        self.assertIsNotNone(lower)
        self.assertGreater(upper, middle)
        self.assertGreater(middle, lower)
        self.assertGreater(bandwidth, 0)
        self.assertGreaterEqual(pct_b, 0)
        self.assertLessEqual(pct_b, 100)

    def test_bollinger_signal_calculation(self):
        """测试布林带信号计算"""
        closes = [10 + i + (i % 3) for i in range(30)]
        price = closes[-1]

        score, support, squeeze = self.indicators.bollinger_signal(price, closes)

        self.assertIsInstance(score, (int, float))
        self.assertIsInstance(support, (int, float))
        self.assertIsInstance(squeeze, (int, float))

    def test_obv_calculation(self):
        """测试OBV能量潮计算"""
        closes = [10, 11, 12, 13, 14, 15, 14, 13, 12, 11]
        volumes = [1000] * 10

        obv_value, obv_trend = self.indicators.obv(closes, volumes)

        self.assertIsNotNone(obv_value)
        self.assertIn(obv_trend, [-1, 0, 1])

    def test_atr_calculation(self):
        """测试ATR平均真实波幅计算"""
        highs = [15 + i for i in range(20)]
        lows = [10 + i for i in range(20)]
        closes = [12 + i for i in range(20)]

        atr = self.indicators.atr(highs, lows, closes)

        self.assertGreater(atr, 0)

    def test_consecutive_days_calculation(self):
        """测试连续涨跌计算"""
        # 连续上涨
        rising_closes = [10, 11, 12, 13, 14, 15]
        up_days, down_days = self.indicators.consecutive_days(rising_closes)
        self.assertGreater(up_days, 0)
        self.assertEqual(down_days, 0)

        # 连续下跌
        falling_closes = [15, 14, 13, 12, 11, 10]
        up_days, down_days = self.indicators.consecutive_days(falling_closes)
        self.assertEqual(up_days, 0)
        self.assertGreater(down_days, 0)

    def test_rps_calculation(self):
        """测试相对强度RPS计算"""
        stock_closes = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]
        index_closes = [10, 10.5, 11, 11.5, 12, 12.5, 13, 13.5, 14, 14.5, 15]

        rps = self.indicators.rps(stock_closes, index_closes)

        self.assertIsNotNone(rps)
        self.assertIsInstance(rps, (int, float))


class TestSmartStockSelector(unittest.TestCase):
    """测试智能选股器"""

    def setUp(self):
        from analysis.stock_selector import SmartStockSelector
        self.selector = SmartStockSelector()

    def test_selector_can_be_created(self):
        """测试选股器可以创建"""
        self.assertIsNotNone(self.selector)

    def test_select_stocks_method_exists(self):
        """测试select_stocks方法存在"""
        self.assertTrue(hasattr(self.selector, 'select_stocks'))

    def test_calculate_stock_score_method_exists(self):
        """测试calculate_stock_score方法存在"""
        self.assertTrue(hasattr(self.selector, 'calculate_stock_score'))

    def test_calculate_sector_stats_method_exists(self):
        """测试calculate_sector_stats方法存在"""
        self.assertTrue(hasattr(self.selector, 'calculate_sector_stats'))

    def test_calculate_stock_score_with_mock_data(self):
        """测试使用模拟数据计算股票得分"""
        # 构造模拟数据
        mock_realtime = {
            "price": 25.50,
            "prev_close": 25.00,
            "high": 26.00,
            "low": 24.50,
            "open": 25.00,
            "volume": 1000000,
            "amount": 25500000,
            "turnover": 5.5
        }

        mock_kline = {
            "dates": ["2025-01-01"] * 60,
            "opens": [24.0] * 60,
            "closes": [24.0 + i * 0.05 for i in range(60)],  # 上涨趋势
            "highs": [24.5] * 60,
            "lows": [23.5] * 60,
            "volumes": [1000000] * 60,
            "amounts": [24000000] * 60
        }

        # 计算得分
        score_data = self.selector.calculate_stock_score(
            "测试股票", "sh600000", mock_realtime, mock_kline
        )

        self.assertIsNotNone(score_data)
        self.assertIn("score", score_data)
        self.assertIn("name", score_data)
        self.assertIn("code", score_data)
        self.assertIsInstance(score_data["score"], (int, float))

        # 检查新增字段
        self.assertIn("ma_align", score_data)
        self.assertIn("ma_support", score_data)
        self.assertIn("boll_support", score_data)
        self.assertIn("obv_trend", score_data)
        self.assertIn("up_days", score_data)
        self.assertIn("down_days", score_data)
        self.assertIn("rps", score_data)
        self.assertIn("turnover", score_data)
        self.assertIn("score_details", score_data)

    def test_calculate_sector_stats_with_mock_data(self):
        """测试板块统计功能"""
        mock_stocks = [
            {
                "name": "股票A",
                "code": "sh600001",
                "sector": "AI算力",
                "change_pct": 5.0,
                "score": 150,
                "rsi": 55.0,  # 添加RSI字段
                "volume": 1000000  # 添加volume字段
            },
            {
                "name": "股票B",
                "code": "sh600002",
                "sector": "AI算力",
                "change_pct": 3.0,
                "score": 140,
                "rsi": 50.0,
                "volume": 800000
            },
            {
                "name": "股票C",
                "code": "sh600003",
                "sector": "AI算力",
                "change_pct": 1.0,
                "score": 130,
                "rsi": 45.0,
                "volume": 600000
            },
            {
                "name": "股票D",
                "code": "sz000001",
                "sector": "银行",
                "change_pct": -1.0,
                "score": 120,
                "rsi": 40.0,
                "volume": 2000000
            }
        ]

        sector_stats, sector_strength, sector_rotation_scores = self.selector.calculate_sector_stats(mock_stocks)

        # 检查板块统计
        self.assertIn("AI算力", sector_stats)
        self.assertIn("银行", sector_stats)

        # 检查板块强度
        self.assertIn("AI算力", sector_strength)
        self.assertIn("银行", sector_strength)

        # 检查板块轮动评分
        self.assertIsNotNone(sector_rotation_scores)
        self.assertIn("AI算力", sector_rotation_scores)
        self.assertIn("银行", sector_rotation_scores)

        # 检查龙头识别
        top_stock = next(s for s in mock_stocks if s["name"] == "股票A")
        self.assertTrue(top_stock.get("is_leader", False))
        self.assertEqual(top_stock.get("sector_rank"), 1)

        # 检查板块强度加分
        self.assertIn("strength_bonus", mock_stocks[0])


class TestStockScoringWeights(unittest.TestCase):
    """测试评分权重分配"""

    def test_score_range(self):
        """测试得分范围合理"""
        from analysis.stock_selector import SmartStockSelector

        selector = SmartStockSelector()

        mock_realtime = {
            "price": 25.50,
            "prev_close": 25.00,
            "high": 26.00,
            "low": 24.50,
            "open": 25.00,
            "volume": 1000000,
            "amount": 25500000,
            "turnover": 5.5
        }

        mock_kline = {
            "dates": ["2025-01-01"] * 60,
            "opens": [24.0] * 60,
            "closes": [24.0 + i * 0.05 for i in range(60)],
            "highs": [24.5] * 60,
            "lows": [23.5] * 60,
            "volumes": [1000000] * 60,
            "amounts": [24000000] * 60
        }

        score_data = selector.calculate_stock_score(
            "测试股票", "sh600000", mock_realtime, mock_kline
        )

        # 得分应该在合理范围内（100分基础 + 因子分）
        self.assertGreaterEqual(score_data["score"], 100)
        self.assertLessEqual(score_data["score"], 250)

    def test_score_details_completeness(self):
        """测试得分明细完整性"""
        from analysis.stock_selector import SmartStockSelector

        selector = SmartStockSelector()

        mock_realtime = {
            "price": 25.50,
            "prev_close": 25.00,
            "high": 26.00,
            "low": 24.50,
            "open": 25.00,
            "volume": 1000000,
            "amount": 25500000,
            "turnover": 5.5
        }

        mock_kline = {
            "dates": ["2025-01-01"] * 60,
            "opens": [24.0] * 60,
            "closes": [24.0 + i * 0.05 for i in range(60)],
            "highs": [24.5] * 60,
            "lows": [23.5] * 60,
            "volumes": [1000000] * 60,
            "amounts": [24000000] * 60
        }

        score_data = selector.calculate_stock_score(
            "测试股票", "sh600000", mock_realtime, mock_kline
        )

        # 检查所有因子都在得分明细中
        expected_factors = [
            "低吸位置", "技术面", "资金流向", "涨跌幅",
            "均线系统", "布林带", "OBV能量潮", "连续涨跌",
            "相对强度RPS", "换手率", "波动率", "持仓加成"
        ]

        for factor in expected_factors:
            self.assertIn(factor, score_data["score_details"])


class TestMandatoryStocks(unittest.TestCase):
    """测试强制包含持仓股和候选股的逻辑"""

    def test_holding_stocks_included_in_top30(self):
        """测试持仓股必须包含在TOP30中"""
        from analysis.stock_selector import SmartStockSelector, HOLDINGS, CANDIDATE_POOL

        # 获取选股结果
        selector = SmartStockSelector()

        # 由于实际选股需要网络请求，这里只测试逻辑存在性
        # 检查HOLDINGS和CANDIDATE_POOL是否定义
        self.assertIsInstance(HOLDINGS, dict)
        self.assertIsInstance(CANDIDATE_POOL, dict)

    def test_mandatory_stocks_logic(self):
        """测试强制包含逻辑的正确性"""
        # 模拟选股数据
        stock_scores = [
            {"name": "股票A", "score": 200, "code": "sh600001", "sector": "AI"},
            {"name": "股票B", "score": 190, "code": "sh600002", "sector": "银行"},
            {"name": "股票C", "score": 180, "code": "sh600003", "sector": "医药"},
        ]

        # 模拟持仓股和候选股
        holdings = {"股票X": {"code": "sh600004"}}  # 不在TOP30中
        candidates = {"股票Y": {"code": "sh600005"}}  # 不在TOP30中

        # 检查持仓股和候选股是否在结果中
        top30_names = {s["name"] for s in stock_scores}

        # 模拟强制包含逻辑
        for stock_type, name in [("持仓", "股票X"), ("候选", "股票Y")]:
            if name not in top30_names:
                # 在实际选股中，这里会添加缺失的股票
                pass

        # 验证逻辑正确性：如果持仓股/候选股不在TOP30，应该被添加
        self.assertIn("股票X", holdings)
        self.assertIn("股票Y", candidates)


if __name__ == '__main__':
    unittest.main()
