#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
市场筛选器 - 四维度综合评分系统
从全市场筛选TOP100优质股
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from core.market_data_fetcher import MarketDataFetcher
from analysis.fundamental_fetcher import FundamentalFetcher
from analysis.stock_selector import SmartStockSelector, TechnicalIndicators
from utils.cache_manager import get_cache_manager
from utils.logger import get_logger
from config_loader import get_config

logger = get_logger("MarketScreening")


class MarketScreening:
    """市场筛选器 - 四维度评分系统"""

    def __init__(self):
        """初始化筛选器"""
        self.market_fetcher = MarketDataFetcher(max_workers=10)
        self.fundamental_fetcher = FundamentalFetcher(max_workers=10)
        self.indicators = TechnicalIndicators()
        self.cache = get_cache_manager()

        # 获取大盘指数数据（用于RPS计算）
        self.index_closes = self._fetch_index_data()

        logger.info("MarketScreening初始化完成")

    def _fetch_index_data(self) -> List[float]:
        """获取上证指数K线数据"""
        try:
            import akshare as ak
            df = ak.stock_zh_index_daily(symbol="sh000001")
            if df is not None and len(df) > 60:
                return df['close'].tolist()[-60:]
        except Exception as e:
            logger.warning(f"获取指数数据失败: {e}")
        return []

    def calculate_history_score(self, stock_data: Dict) -> float:
        """
        计算历史表现得分 (0-40分)

        因子：
        - 60日涨幅排名 (0-15分)
        - 跑赢大盘次数 (0-15分)
        - 20日动量 (0-10分)

        Args:
            stock_data: 股票数据

        Returns:
            得分
        """
        score = 0.0
        kline = stock_data.get('kline', {})
        closes = kline.get('closes', [])

        if len(closes) < 20:
            return score

        # 1. 60日涨幅 (0-15分)
        if len(closes) >= 60:
            return_60 = (closes[-1] - closes[-60]) / closes[-60] * 100
            if return_60 >= 20:
                score += 15
            elif return_60 >= 10:
                score += 12
            elif return_60 >= 5:
                score += 9
            elif return_60 >= 0:
                score += 6
            elif return_60 >= -5:
                score += 3

        # 2. 跑赢大盘次数 (0-15分)
        if self.index_closes and len(closes) >= len(self.index_closes):
            beat_count = 0
            min_len = min(len(closes), len(self.index_closes))

            for i in range(1, min_len):
                stock_change = (closes[i] - closes[i-1]) / closes[i-1] * 100
                index_change = (self.index_closes[i] - self.index_closes[i-1]) / self.index_closes[i-1] * 100
                if stock_change > index_change:
                    beat_count += 1

            beat_ratio = beat_count / min_len
            score += beat_ratio * 15

        # 3. 20日动量 (0-10分)
        if len(closes) >= 20:
            momentum = (closes[-1] - closes[-20]) / closes[-20] * 100
            if momentum >= 10:
                score += 10
            elif momentum >= 5:
                score += 8
            elif momentum >= 0:
                score += 5
            elif momentum >= -5:
                score += 2

        return round(score, 2)

    def calculate_money_score(self, stock_data: Dict) -> float:
        """
        计算资金流入活跃度得分 (0-50分)

        因子：
        - 量比 (0-15分)
        - 换手率 (0-15分)
        - 资金流向 (0-10分)
        - OBV趋势 (0-10分)

        Args:
            stock_data: 股票数据

        Returns:
            得分
        """
        score = 0.0
        kline = stock_data.get('kline', {})
        closes = kline.get('closes', [])
        volumes = kline.get('volumes', [])
        amounts = kline.get('amounts', [])

        if len(volumes) < 5:
            return score

        # 1. 量比 (0-15分)
        current_volume = stock_data.get('volume', 0)
        vol_ratio = self.indicators.volume_ratio(current_volume, volumes)

        if vol_ratio >= 2.5:
            score += 15
        elif vol_ratio >= 2.0:
            score += 13
        elif vol_ratio >= 1.5:
            score += 10
        elif vol_ratio >= 1.2:
            score += 7
        elif vol_ratio >= 1.0:
            score += 5

        # 2. 换手率 (0-15分)
        turnover = stock_data.get('turnover', 0)
        if 3 <= turnover <= 8:
            score += 15
        elif 1 <= turnover < 3:
            score += 10
        elif 8 < turnover <= 12:
            score += 8
        elif turnover > 12:
            score += 5  # 过热

        # 3. 资金流向 (0-10分)
        if amounts:
            money_ratio = self.indicators.money_flow_ratio(stock_data.get('amount', 0), amounts)
            if money_ratio >= 2.0:
                score += 10
            elif money_ratio >= 1.5:
                score += 8
            elif money_ratio >= 1.2:
                score += 5
            elif money_ratio >= 1.0:
                score += 3

        # 4. OBV趋势 (0-10分)
        if closes and volumes:
            obv_value, obv_trend = self.indicators.obv(closes, volumes)
            if obv_trend > 0:
                score += 10
            elif obv_trend == 0:
                score += 5

        return round(score, 2)

    def calculate_technical_score(self, stock_data: Dict) -> float:
        """
        计算技术面健康度得分 (0-80分)
        复用SmartStockSelector的12因子评分

        Args:
            stock_data: 股票数据

        Returns:
            得分
        """
        try:
            # 构造实时数据格式
            realtime_data = {
                'price': stock_data.get('price', 0),
                'prev_close': stock_data.get('prev_close', 0),
                'high': stock_data.get('high', 0),
                'low': stock_data.get('low', 0),
                'open': stock_data.get('open', 0),
                'volume': stock_data.get('volume', 0),
                'amount': stock_data.get('amount', 0),
                'turnover': stock_data.get('turnover', 0),
            }

            # 构造K线数据格式
            kline_data = stock_data.get('kline', {})

            # 使用SmartStockSelector计算得分
            selector = SmartStockSelector()
            result = selector.calculate_stock_score(
                stock_data['name'],
                stock_data['code'],
                realtime_data,
                kline_data
            )

            if result:
                # 提取技术面得分（排除持仓加成）
                base_score = result['score'] - result.get('score_details', {}).get('持仓加成', 0)
                # 归一化到80分制 (原为200分制)
                normalized_score = (base_score / 200) * 80
                return round(normalized_score, 2)

        except Exception as e:
            logger.warning(f"计算技术面得分失败: {e}")

        return 0.0

    def calculate_comprehensive_score(self, stock_data: Dict, fundamental: Optional[Dict] = None) -> Dict:
        """
        计算综合得分 (250分制)

        - 基础分: 100分
        - 历史表现: 40分 (16%)
        - 技术面: 80分 (32%)
        - 资金面: 50分 (20%)
        - 基本面: 80分 (32%)

        Args:
            stock_data: 股票数据
            fundamental: 基本面数据

        Returns:
            评分结果
        """
        # 基础分
        total_score = 100.0
        score_details = {}

        # 1. 历史表现 (0-40分)
        history_score = self.calculate_history_score(stock_data)
        total_score += history_score
        score_details['历史表现'] = history_score

        # 2. 技术面 (0-80分)
        technical_score = self.calculate_technical_score(stock_data)
        total_score += technical_score
        score_details['技术面'] = technical_score

        # 3. 资金面 (0-50分)
        money_score = self.calculate_money_score(stock_data)
        total_score += money_score
        score_details['资金面'] = money_score

        # 4. 基本面 (0-80分)
        fundamental_score = 0.0
        if fundamental:
            fundamental_score = self.fundamental_fetcher.calculate_fundamental_score(fundamental)
        total_score += fundamental_score
        score_details['基本面'] = fundamental_score

        return {
            'code': stock_data['code'],
            'name': stock_data['name'],
            'total_score': round(total_score, 2),
            'price': stock_data.get('price', 0),
            'change_pct': stock_data.get('change_pct', 0),
            'score_details': score_details,
            'stock_data': stock_data,
            'fundamental': fundamental or {},
        }

    def screen_market(self, top_n: int = 100) -> List[Dict]:
        """
        筛选全市场TOP N股票

        Args:
            top_n: TOP数量

        Returns:
            TOP N股票列表
        """
        logger.info(f"开始筛选全市场TOP {top_n}股票...")

        # 1. 获取市场数据
        logger.info("步骤1: 获取市场数据...")
        stock_list = self.market_fetcher.fetch_market_data()

        if not stock_list:
            logger.error("市场数据为空，筛选失败")
            return []

        logger.info(f"成功获取 {len(stock_list)} 只股票数据")

        # 2. 获取基本面数据
        logger.info("步骤2: 获取基本面数据...")
        fundamental_map = self.fundamental_fetcher.batch_fetch_fundamentals(stock_list)

        # 3. 计算综合得分
        logger.info("步骤3: 计算综合得分...")
        scored_stocks = []

        for stock_data in stock_list:
            code = stock_data['code']
            fundamental = fundamental_map.get(code)

            try:
                result = self.calculate_comprehensive_score(stock_data, fundamental)
                scored_stocks.append(result)
            except Exception as e:
                logger.warning(f"计算得分失败 {stock_data['name']}: {e}")

        # 4. 排序筛选TOP N
        logger.info("步骤4: 排序筛选...")
        scored_stocks.sort(key=lambda x: x['total_score'], reverse=True)
        top_stocks = scored_stocks[:top_n]

        # 5. 保存结果
        logger.info("步骤5: 保存结果...")
        result = {
            'screening_time': datetime.now().isoformat(),
            'total_stocks': len(stock_list),
            'top_n': top_n,
            'stocks': top_stocks,
        }

        self.cache.save_screening_result(result, ttl=86400)
        self.cache.save_top_stocks(top_n, top_stocks, ttl=86400)

        logger.info(f"筛选完成！TOP {top_n} 股票:")
        for i, stock in enumerate(top_stocks[:10], 1):
            logger.info(f"  {i}. {stock['name']} - 总分: {stock['total_score']} - "
                       f"历史: {stock['score_details']['历史表现']} - "
                       f"技术: {stock['score_details']['技术面']} - "
                       f"资金: {stock['score_details']['资金面']} - "
                       f"基本: {stock['score_details']['基本面']}")

        return top_stocks


def screen_top_stocks(top_n: int = 100) -> List[Dict]:
    """
    快捷函数：筛选TOP股票

    Args:
        top_n: TOP数量

    Returns:
        TOP股票列表
    """
    screener = MarketScreening()
    return screener.screen_market(top_n)


if __name__ == "__main__":
    # 测试筛选
    import time
    start_time = time.time()

    top_stocks = screen_top_stocks(top_n=100)

    elapsed = time.time() - start_time
    print(f"\n筛选完成！耗时: {elapsed/60:.1f}分钟")
    print(f"TOP 10:")
    for i, stock in enumerate(top_stocks[:10], 1):
        print(f"  {i}. {stock['name']} ({stock['code']}) - {stock['total_score']}分")
