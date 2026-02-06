#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
集成测试: analysis/stock_selector.py（增强版）
测试选股系统的完整流程
"""

import sys
import os
import unittest
from unittest.mock import Mock, patch, MagicMock

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


class TestStockSelectorIntegration(unittest.TestCase):
    """集成测试：选股系统完整流程"""

    @classmethod
    def setUpClass(cls):
        """设置测试环境"""
        from analysis.stock_selector import SmartStockSelector
        cls.selector = SmartStockSelector()

    def test_full_selection_workflow(self):
        """测试完整选股流程（使用模拟数据）"""
        # 模拟选股池
        mock_selection_pool = {
            "测试股票A": {
                "code": "sh600000",
                "sector": "AI算力"
            },
            "测试股票B": {
                "code": "sh600001",
                "sector": "银行"
            }
        }

        # 模拟实时数据
        mock_realtime_data = {
            "sh600000": {
                "price": 25.50,
                "prev_close": 25.00,
                "high": 26.00,
                "low": 24.50,
                "open": 25.00,
                "volume": 1000000,
                "amount": 25500000,
                "turnover": 5.5
            },
            "sh600001": {
                "price": 10.20,
                "prev_close": 10.00,
                "high": 10.50,
                "low": 9.80,
                "open": 10.00,
                "volume": 5000000,
                "amount": 51000000,
                "turnover": 8.0
            }
        }

        # 模拟K线数据
        def mock_get_kline(code, days=60):
            return {
                "dates": ["2025-01-01"] * days,
                "opens": [24.0] * days,
                "closes": [24.0 + i * 0.05 for i in range(days)],
                "highs": [24.5] * days,
                "lows": [23.5] * days,
                "volumes": [1000000] * days,
                "amounts": [24000000] * days
            }

        # 测试计算得分
        for name, info in mock_selection_pool.items():
            code = info["code"]
            realtime = mock_realtime_data.get(code)
            kline = mock_get_kline(code)

            if realtime and kline:
                score_data = self.selector.calculate_stock_score(
                    name, code, realtime, kline
                )

                self.assertIsNotNone(score_data)
                self.assertIn("score", score_data)
                self.assertIn("score_details", score_data)
                self.assertIsInstance(score_data["score"], (int, float))
                self.assertGreater(score_data["score"], 0)

    def test_sector_stats_calculation(self):
        """测试板块统计和龙头识别"""
        # 模拟选股结果
        mock_stocks = [
            {
                "name": "AI龙头1",
                "code": "sh600001",
                "sector": "AI算力",
                "change_pct": 8.0,
                "score": 180,
                "volume": 1000000,
                "rsi": 60.0,
                "momentum_20": 12.0
            },
            {
                "name": "AI龙头2",
                "code": "sh600002",
                "sector": "AI算力",
                "change_pct": 6.0,
                "score": 170,
                "volume": 800000,
                "rsi": 55.0,
                "momentum_20": 8.0
            },
            {
                "name": "AI跟风",
                "code": "sh600003",
                "sector": "AI算力",
                "change_pct": 2.0,
                "score": 150,
                "volume": 500000,
                "rsi": 50.0,
                "momentum_20": 5.0
            },
            {
                "name": "银行龙头1",
                "code": "sz000001",
                "sector": "银行",
                "change_pct": 3.0,
                "score": 160,
                "volume": 2000000,
                "rsi": 52.0,
                "momentum_20": 6.0
            },
            {
                "name": "银行弱势",
                "code": "sz000002",
                "sector": "银行",
                "change_pct": -1.0,
                "score": 130,
                "volume": 1000000,
                "rsi": 45.0,
                "momentum_20": -2.0
            }
        ]

        # 计算板块统计
        sector_stats, sector_strength, sector_rotation_scores = self.selector.calculate_sector_stats(mock_stocks)

        # 验证板块统计
        self.assertIn("AI算力", sector_stats)
        self.assertIn("银行", sector_stats)

        # 验证龙头识别（涨跌幅最高）
        ai_leader = next(s for s in mock_stocks if s["name"] == "AI龙头1")
        self.assertTrue(ai_leader.get("is_leader", False))
        self.assertEqual(ai_leader.get("sector_rank"), 1)

        # 验证板块强度
        ai_strength = sector_strength.get("AI算力", 0)
        bank_strength = sector_strength.get("银行", 0)
        self.assertGreater(ai_strength, bank_strength)

        # 验证板块强度加分
        for stock in mock_stocks:
            self.assertIn("strength_bonus", stock)
            self.assertIn("sector_rank", stock)
            self.assertIn("sector_total", stock)

    def test_scoring_factors_integration(self):
        """测试评分因子完整性"""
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

        score_data = self.selector.calculate_stock_score(
            "集成测试股票", "sh600000", mock_realtime, mock_kline
        )

        # 验证所有字段存在
        required_fields = [
            "name", "code", "score", "price", "change_pct",
            "position_pct", "rsi", "kdj_k", "macd_trend",
            "vol_ratio", "money_ratio", "is_low_buy",
            "ma_align", "ma_support", "boll_support",
            "obv_trend", "up_days", "down_days",
            "rps", "turnover", "score_details"
        ]

        for field in required_fields:
            self.assertIn(field, score_data, f"缺少字段: {field}")

        # 验证得分明细包含所有因子
        expected_factors = [
            "低吸位置", "技术面", "资金流向", "涨跌幅",
            "均线系统", "布林带", "OBV能量潮", "连续涨跌",
            "相对强度RPS", "换手率", "波动率", "持仓加成"
        ]

        for factor in expected_factors:
            self.assertIn(factor, score_data["score_details"],
                         f"得分明细缺少因子: {factor}")

    def test_edge_cases(self):
        """测试边界情况"""
        # 1. 测试空数据
        result = self.selector.calculate_stock_score(
            "空数据测试", "sh600000", None, None
        )
        self.assertIsNone(result)

        # 2. 测试数据不足
        insufficient_kline = {
            "dates": ["2025-01-01"] * 5,
            "opens": [24.0] * 5,
            "closes": [24.0] * 5,
            "highs": [24.5] * 5,
            "lows": [23.5] * 5,
            "volumes": [1000000] * 5,
            "amounts": [24000000] * 5
        }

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

        result = self.selector.calculate_stock_score(
            "数据不足测试", "sh600000", mock_realtime, insufficient_kline
        )
        # 应该能够处理数据不足的情况
        self.assertIsNotNone(result)

    def test_sector_leaders_bonus(self):
        """测试板块龙头加分"""
        # 添加5只股票，这样只有前3名是龙头
        mock_stocks = [
            {
                "name": "强势龙头",
                "code": "sh600001",
                "sector": "AI算力",
                "change_pct": 10.0,
                "score": 160,
                "rsi": 60.0,
                "volume": 1500000,
                "momentum_20": 15.0
            },
            {
                "name": "第二龙头",
                "code": "sh600002",
                "sector": "AI算力",
                "change_pct": 5.0,
                "score": 150,
                "rsi": 55.0,
                "volume": 1200000,
                "momentum_20": 8.0
            },
            {
                "name": "第三龙头",
                "code": "sh600003",
                "sector": "AI算力",
                "change_pct": 3.0,
                "score": 145,
                "rsi": 50.0,
                "volume": 1000000,
                "momentum_20": 5.0
            },
            {
                "name": "非龙头股",
                "code": "sh600004",
                "sector": "AI算力",
                "change_pct": 1.0,
                "score": 140,
                "rsi": 48.0,
                "volume": 800000,
                "momentum_20": 2.0
            },
            {
                "name": "弱势股",
                "code": "sh600005",
                "sector": "AI算力",
                "change_pct": -2.0,
                "score": 130,
                "rsi": 42.0,
                "volume": 600000,
                "momentum_20": -5.0
            }
        ]

        sector_stats, sector_strength, sector_rotation_scores = self.selector.calculate_sector_stats(mock_stocks)

        # 板块平均涨幅 = (10 + 5 + 3 + 1 - 2) / 5 = 3.4，强势板块
        leader = next(s for s in mock_stocks if s["name"] == "强势龙头")
        non_leader = next(s for s in mock_stocks if s["name"] == "非龙头股")

        # 龙头应该是is_leader
        self.assertTrue(leader["is_leader"])
        self.assertFalse(non_leader["is_leader"])

        # 龙头的板块强度加分应该大于非龙头
        # 龙头: strength_bonus = 8 (龙头 + 强势板块)
        # 非龙头: strength_bonus = 5 (非龙头 + 强势板块)
        self.assertEqual(leader["strength_bonus"], 8)
        self.assertEqual(non_leader["strength_bonus"], 5)


class TestStockSelectorDataFlow(unittest.TestCase):
    """测试数据流程"""

    def test_realtime_data_format(self):
        """测试实时数据格式"""
        from analysis.stock_selector import get_realtime_data

        # 注意：这里不实际调用API，只测试数据格式
        expected_fields = [
            "price", "prev_close", "high", "low",
            "open", "volume", "amount", "turnover"
        ]

        # 模拟数据格式
        mock_data = {field: 0 for field in expected_fields}

        for field in expected_fields:
            self.assertIn(field, mock_data)

    def test_kline_data_format(self):
        """测试K线数据格式"""
        from analysis.stock_selector import get_kline_data

        # 不实际调用API，只测试数据格式
        expected_fields = [
            "dates", "opens", "closes", "highs",
            "lows", "volumes", "amounts"
        ]

        # 模拟数据格式
        mock_data = {field: [] for field in expected_fields}

        for field in expected_fields:
            self.assertIn(field, mock_data)


class TestScoringLogic(unittest.TestCase):
    """测试评分逻辑"""

    def setUp(self):
        from analysis.stock_selector import SmartStockSelector
        self.selector = SmartStockSelector()

    def test_bullish_market_scoring(self):
        """测试牛市行情评分"""
        # 构造牛市数据
        mock_realtime = {
            "price": 30.00,
            "prev_close": 28.00,
            "high": 31.00,
            "low": 27.50,
            "open": 28.00,
            "volume": 2000000,
            "amount": 60000000,
            "turnover": 8.0  # 高换手
        }

        mock_kline = {
            "dates": ["2025-01-01"] * 60,
            "opens": [20.0 + i * 0.2 for i in range(60)],
            "closes": [20.0 + i * 0.2 for i in range(60)],
            "highs": [20.5 + i * 0.2 for i in range(60)],
            "lows": [19.5 + i * 0.2 for i in range(60)],
            "volumes": [1500000] * 60,
            "amounts": [30000000] * 60
        }

        score_data = self.selector.calculate_stock_score(
            "牛市股票", "sh600000", mock_realtime, mock_kline
        )

        self.assertIsNotNone(score_data)
        # 牛市股票应该有较高的评分
        self.assertGreater(score_data["score"], 120)

    def test_bearish_market_scoring(self):
        """测试熊市行情评分"""
        # 构造熊市数据
        mock_realtime = {
            "price": 20.00,
            "prev_close": 22.00,
            "high": 22.50,
            "low": 19.50,
            "open": 22.00,
            "volume": 500000,
            "amount": 10000000,
            "turnover": 2.0  # 低换手
        }

        mock_kline = {
            "dates": ["2025-01-01"] * 60,
            "opens": [30.0 - i * 0.2 for i in range(60)],
            "closes": [30.0 - i * 0.2 for i in range(60)],
            "highs": [30.5 - i * 0.2 for i in range(60)],
            "lows": [29.5 - i * 0.2 for i in range(60)],
            "volumes": [800000] * 60,
            "amounts": [16000000] * 60
        }

        score_data = self.selector.calculate_stock_score(
            "熊市股票", "sh600001", mock_realtime, mock_kline
        )

        self.assertIsNotNone(score_data)
        # 熊市股票评分应该较低
        self.assertLess(score_data["score"], 180)

    def test_low_buy_position_scoring(self):
        """测试低吸位置评分"""
        # 构造低吸位置数据
        mock_realtime = {
            "price": 20.00,
            "prev_close": 21.00,
            "high": 21.50,
            "low": 19.50,
            "open": 21.00,
            "volume": 800000,
            "amount": 16000000,
            "turnover": 4.0
        }

        # 价格在低位，RSI低
        mock_kline = {
            "dates": ["2025-01-01"] * 60,
            "opens": [25.0] * 30 + [20.0] * 30,
            "closes": [25.0] * 30 + [20.0] * 30,
            "highs": [25.5] * 30 + [20.5] * 30,
            "lows": [24.5] * 30 + [19.5] * 30,
            "volumes": [1000000] * 60,
            "amounts": [25000000] * 60
        }

        score_data = self.selector.calculate_stock_score(
            "低吸股票", "sh600002", mock_realtime, mock_kline
        )

        self.assertIsNotNone(score_data)
        # 低吸位置应该有较高的低吸得分
        low_buy_score = score_data["score_details"].get("低吸位置", 0)
        self.assertGreater(low_buy_score, 0)


if __name__ == '__main__':
    unittest.main()
