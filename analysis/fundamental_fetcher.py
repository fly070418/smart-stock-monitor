#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
基本面数据获取器
获取PE、ROE、营收增长等基本面指标
"""

import time
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Optional
from utils.akshare_client import get_akshare_client
from utils.cache_manager import get_cache_manager
from utils.logger import get_logger

logger = get_logger("FundamentalFetcher")


class FundamentalFetcher:
    """基本面数据获取器"""

    def __init__(self, max_workers: int = 10):
        """
        初始化

        Args:
            max_workers: 最大线程数
        """
        self.akshare = get_akshare_client()
        self.cache = get_cache_manager()
        self.max_workers = max_workers
        logger.info(f"FundamentalFetcher初始化完成，线程数: {max_workers}")

    def fetch_stock_fundamental(self, code: str, name: str) -> Optional[Dict]:
        """
        获取单个股票的基本面数据

        Args:
            code: 股票代码
            name: 股票名称

        Returns:
            基本面数据
        """
        try:
            # 先从缓存获取
            cache_key = f"fundamental:{code}"
            cached = self.cache.get(cache_key)
            if cached:
                return cached

            # 获取财务分析数据
            financial_data = self.akshare.get_stock_financial_analysis(symbol=code)

            if not financial_data:
                # 返回默认值
                return {
                    'code': code,
                    'name': name,
                    'pe': 0,
                    'roe': 0,
                    'revenue_growth': 0,
                    'profit_growth': 0,
                    'debt_ratio': 0,
                    'market_cap': 0,
                }

            fundamental = {
                'code': code,
                'name': name,
                'pe': financial_data.get('pe', 0),
                'roe': financial_data.get('roe', 0),
                'revenue_growth': financial_data.get('revenue_growth', 0),
                'profit_growth': financial_data.get('profit_growth', 0),
                'debt_ratio': financial_data.get('debt_ratio', 0),
                'market_cap': financial_data.get('market_cap', 0),
            }

            # 保存到缓存 (24小时)
            self.cache.set(cache_key, fundamental, ttl=86400)

            return fundamental

        except Exception as e:
            logger.warning(f"获取基本面数据失败 {name}({code}): {e}")
            return None

    def batch_fetch_fundamentals(self, stock_list: List[Dict], batch_size: int = 500) -> Dict[str, Dict]:
        """
        批量获取基本面数据

        Args:
            stock_list: 股票列表
            batch_size: 每批数量

        Returns:
            基本面数据字典 {code: data}
        """
        fundamental_map = {}
        total = len(stock_list)

        # 分批处理
        for i in range(0, total, batch_size):
            batch = stock_list[i:i + batch_size]
            batch_num = i // batch_size + 1
            total_batches = (total + batch_size - 1) // batch_size

            logger.info(f"处理基本面数据第 {batch_num}/{total_batches} 批，股票数: {len(batch)}")

            # 多线程获取
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                futures = {
                    executor.submit(
                        self.fetch_stock_fundamental,
                        stock['code'],
                        stock['name']
                    ): stock for stock in batch
                }

                for future in as_completed(futures):
                    stock = futures[future]
                    try:
                        data = future.result(timeout=15)
                        if data and data['code']:
                            fundamental_map[data['code']] = data
                    except Exception as e:
                        logger.warning(f"获取基本面数据失败 {stock['name']}: {e}")

            # 每批之间休息1秒
            if i + batch_size < total:
                time.sleep(1)

        logger.info(f"基本面数据获取完成，成功获取 {len(fundamental_map)}/{total} 只股票")
        return fundamental_map

    def calculate_fundamental_score(self, fundamental: Dict) -> float:
        """
        计算基本面得分 (0-80分)

        评分标准：
        - PE (0-20分): 0-20为优，20-40为良，其他为差
        - ROE (0-25分): >=15%为优，10-15%为良，<10%为差
        - 营收增长 (0-20分): >=20%为优，10-20%为良，<10%为差
        - 市值 (0-15分): >=100亿为优，50-100亿为良，<50亿为差

        Args:
            fundamental: 基本面数据

        Returns:
            得分
        """
        score = 0.0

        # PE评分 (0-20分)
        pe = fundamental.get('pe', 0)
        if 0 < pe <= 20:
            score += 20
        elif 20 < pe <= 40:
            score += 15
        elif 40 < pe <= 60:
            score += 10
        elif pe > 60:
            score += 5
        # PE为负或0不给分

        # ROE评分 (0-25分)
        roe = fundamental.get('roe', 0)
        if roe >= 15:
            score += 25
        elif roe >= 10:
            score += 18
        elif roe >= 5:
            score += 10
        elif roe > 0:
            score += 5

        # 营收增长评分 (0-20分)
        revenue_growth = fundamental.get('revenue_growth', 0)
        if revenue_growth >= 20:
            score += 20
        elif revenue_growth >= 10:
            score += 15
        elif revenue_growth >= 5:
            score += 10
        elif revenue_growth >= 0:
            score += 5

        # 市值评分 (0-15分)
        market_cap = fundamental.get('market_cap', 0)
        if market_cap >= 100:
            score += 15
        elif market_cap >= 50:
            score += 12
        elif market_cap >= 20:
            score += 8
        elif market_cap > 0:
            score += 5

        return round(score, 2)


def fetch_fundamentals_for_stocks(stock_list: List[Dict]) -> Dict[str, Dict]:
    """
    快捷函数：为股票列表获取基本面数据

    Args:
        stock_list: 股票列表

    Returns:
        基本面数据字典
    """
    fetcher = FundamentalFetcher()
    return fetcher.batch_fetch_fundamentals(stock_list)
