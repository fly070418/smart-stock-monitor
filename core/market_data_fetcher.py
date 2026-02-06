#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
市场数据批量获取器
使用多线程并发获取全市场股票数据
"""

import time
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Optional, Tuple
from utils.akshare_client import get_akshare_client
from utils.cache_manager import get_cache_manager
from utils.logger import get_logger

logger = get_logger("MarketDataFetcher")


class MarketDataFetcher:
    """市场数据批量获取器"""

    def __init__(self, max_workers: int = 10):
        """
        初始化

        Args:
            max_workers: 最大线程数
        """
        self.akshare = get_akshare_client()
        self.cache = get_cache_manager()
        self.max_workers = max_workers
        logger.info(f"MarketDataFetcher初始化完成，线程数: {max_workers}")

    def get_all_stocks(self) -> pd.DataFrame:
        """
        获取全市场股票列表

        Returns:
            股票列表DataFrame
        """
        try:
            # 先从缓存获取
            cached = self.cache.get_stock_list()
            if cached:
                logger.info(f"从缓存获取股票列表: {len(cached)}只")
                return pd.DataFrame(cached)

            # 从AkShare获取
            df = self.akshare.get_stock_list_em()

            if len(df) > 0:
                # 保存到缓存
                self.cache.save_stock_list(df.to_dict('records'), ttl=86400)
                return df

        except Exception as e:
            logger.error(f"获取股票列表失败: {e}")

        return pd.DataFrame()

    def fetch_stock_data(self, stock_info: Dict) -> Optional[Dict]:
        """
        获取单个股票的详细数据

        Args:
            stock_info: 股票基本信息 {'code': '600000', 'name': '浦发银行'}

        Returns:
            股票详细数据
        """
        code = stock_info['code']
        name = stock_info['name']

        try:
            # 先从缓存获取
            cached = self.cache.get_stock_data(code)
            if cached:
                return cached

            # 获取历史数据
            hist_df = self.akshare.get_stock_zh_a_hist(
                symbol=code,
                period="daily",
                adjust="qfq"
            )

            if hist_df is None or len(hist_df) < 20:
                logger.warning(f"股票 {name}({code}) 历史数据不足")
                return None

            # 提取K线数据
            closes = hist_df['close'].tolist()
            highs = hist_df['high'].tolist()
            lows = hist_df['low'].tolist()
            volumes = hist_df['volume'].tolist()
            amounts = hist_df['amount'].tolist()

            # 最新数据
            latest = hist_df.iloc[-1]
            prev = hist_df.iloc[-2] if len(hist_df) > 1 else latest

            stock_data = {
                'code': code,
                'name': name,
                'price': float(latest['close']),
                'prev_close': float(prev['close']),
                'open': float(latest['open']),
                'high': float(latest['high']),
                'low': float(latest['low']),
                'volume': float(latest['volume']),
                'amount': float(latest['amount']),
                'change_pct': round((latest['close'] - prev['close']) / prev['close'] * 100, 2),
                'kline': {
                    'closes': closes[-60:],  # 保留60天
                    'highs': highs[-60:],
                    'lows': lows[-60:],
                    'volumes': volumes[-60:],
                    'amounts': amounts[-60:],
                }
            }

            # 保存到缓存
            self.cache.save_stock_data(code, stock_data, ttl=3600)

            return stock_data

        except Exception as e:
            logger.warning(f"获取股票数据失败 {name}({code}): {e}")
            return None

    def batch_fetch_stocks(self, stock_list: List[Dict], batch_size: int = 500) -> List[Dict]:
        """
        批量获取股票数据

        Args:
            stock_list: 股票列表
            batch_size: 每批数量

        Returns:
            股票数据列表
        """
        all_data = []
        total = len(stock_list)

        # 分批处理
        for i in range(0, total, batch_size):
            batch = stock_list[i:i + batch_size]
            batch_num = i // batch_size + 1
            total_batches = (total + batch_size - 1) // batch_size

            logger.info(f"处理第 {batch_num}/{total_batches} 批，股票数: {len(batch)}")

            # 多线程获取
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                futures = {executor.submit(self.fetch_stock_data, stock): stock for stock in batch}

                for future in as_completed(futures):
                    stock = futures[future]
                    try:
                        data = future.result(timeout=10)
                        if data:
                            all_data.append(data)
                    except Exception as e:
                        logger.warning(f"获取股票数据失败 {stock['name']}: {e}")

            # 每批之间休息1秒
            if i + batch_size < total:
                time.sleep(1)

        logger.info(f"批量获取完成，成功获取 {len(all_data)}/{total} 只股票")
        return all_data

    def fetch_market_data(self, limit: Optional[int] = None) -> List[Dict]:
        """
        获取市场数据

        Args:
            limit: 限制数量，None表示全部

        Returns:
            市场数据列表
        """
        logger.info("开始获取市场数据...")

        # 获取股票列表
        stock_df = self.get_all_stocks()

        if stock_df.empty:
            logger.error("股票列表为空")
            return []

        # 转换为字典列表
        stock_list = stock_df.to_dict('records')

        # 限制数量
        if limit and limit < len(stock_list):
            stock_list = stock_list[:limit]
            logger.info(f"限制获取数量: {limit}")

        # 批量获取数据
        start_time = time.time()
        all_data = self.batch_fetch_stocks(stock_list)
        elapsed = time.time() - start_time

        logger.info(f"市场数据获取完成，耗时: {elapsed:.1f}秒，股票数: {len(all_data)}")

        return all_data


def fetch_market_snapshot(limit: Optional[int] = None) -> List[Dict]:
    """
    快捷函数：获取市场快照

    Args:
        limit: 限制数量

    Returns:
        市场数据列表
    """
    fetcher = MarketDataFetcher()
    return fetcher.fetch_market_data(limit=limit)
