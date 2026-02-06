#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
腾讯免费API市场数据获取器
使用腾讯免费API获取全市场股票数据
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
import time
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Optional
from utils.cache_manager import get_cache_manager
from utils.logger import get_logger

logger = get_logger("TencentMarketFetcher")


class TencentMarketFetcher:
    """腾讯API市场数据获取器"""

    def __init__(self, max_workers: int = 10):
        """
        初始化

        Args:
            max_workers: 最大线程数
        """
        self.cache = get_cache_manager()
        self.max_workers = max_workers
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        logger.info(f"TencentMarketFetcher初始化完成，线程数: {max_workers}")

    def get_stock_list_tencent(self) -> List[Dict]:
        """
        获取A股股票列表（腾讯API）

        Returns:
            股票列表 [{'code': 'sh600000', 'name': '浦发银行'}, ...]
        """
        try:
            logger.info("使用腾讯API获取股票列表...")

            # 腾讯API获取沪市列表
            sh_stocks = self._get_market_stocks('sh')
            logger.info(f"沪市股票: {len(sh_stocks)}只")

            # 腾讯API获取深市列表
            sz_stocks = self._get_market_stocks('sz')
            logger.info(f"深市股票: {len(sz_stocks)}只")

            all_stocks = sh_stocks + sz_stocks
            logger.info(f"总计获取: {len(all_stocks)}只股票")

            return all_stocks

        except Exception as e:
            logger.error(f"获取股票列表失败: {e}")
            return []

    def _get_market_stocks(self, market: str) -> List[Dict]:
        """
        获取指定市场的股票列表

        Args:
            market: 市场代码 ('sh' 或 'sz')

        Returns:
            股票列表
        """
        stocks = []

        try:
            # 使用腾讯API获取股票列表
            # 沪市: 600xxx, 601xxx, 603xxx, 688xxx(科创板)
            # 深市: 000xxx, 001xxx, 002xxx, 300xxx(创业板)

            if market == 'sh':
                # 沪市股票代码范围
                ranges = [
                    (600000, 600999),   # 沪市主板
                    (601000, 601999),   # 沪市主板
                    (603000, 603999),   # 沪市主板
                    (688000, 688999),   # 科创板
                ]
            else:  # sz
                # 深市股票代码范围
                ranges = [
                    (1, 999),           # 深市主板 000xxx
                    (1000, 1999),       # 深市主板 001xxx
                    (2000, 2999),       # 中小板 002xxx
                    (300000, 300999),   # 创业板
                ]

            # 批量查询
            batch_size = 100
            for start, end in ranges:
                for code in range(start, min(start + batch_size, end + 1)):
                    # 深市主板需要补零到6位
                    if market == 'sz' and code < 100000:
                        code_str = f"{market}{code:06d}"
                    else:
                        code_str = f"{market}{code}"
                    # 跳过一些无效代码
                    if self._is_valid_code(code_str):
                        name = self._get_stock_name(code_str)
                        if name:
                            stocks.append({
                                'code': code_str,
                                'name': name
                            })
                            if len(stocks) % 100 == 0:
                                logger.info(f"已获取 {len(stocks)} 只股票...")

        except Exception as e:
            logger.warning(f"获取{market}市场股票失败: {e}")

        return stocks

    def _is_valid_code(self, code: str) -> bool:
        """检查股票代码是否有效"""
        # 简单过滤：跳过一些明显无效的代码
        num = int(code[2:])
        return num > 0

    def _get_stock_name(self, code: str) -> Optional[str]:
        """
        获取股票名称

        Args:
            code: 股票代码

        Returns:
            股票名称，失败返回None
        """
        try:
            url = f"http://qt.gtimg.cn/q={code}"
            resp = self.session.get(url, timeout=3)
            if resp.status_code == 200 and resp.text:
                # 解析响应
                if '~' in resp.text and resp.text.count('~') > 1:
                    parts = resp.text.split('"')[1].split('~')
                    if len(parts) > 1:
                        name = parts[1]
                        # 过滤掉无效名称
                        if name and not name.startswith('N/A'):
                            return name
        except:
            pass
        return None

    def get_realtime_data_batch(self, stock_list: List[Dict]) -> List[Dict]:
        """
        批量获取实时行情

        Args:
            stock_list: 股票列表

        Returns:
            实时行情数据列表
        """
        all_data = []

        # 分批处理，每批100只
        batch_size = 100
        for i in range(0, len(stock_list), batch_size):
            batch = stock_list[i:i + batch_size]
            logger.info(f"获取第 {i // batch_size + 1} 批数据，股票数: {len(batch)}")

            # 构造查询字符串
            codes = ','.join([s['code'] for s in batch])
            url = f"http://qt.gtimg.cn/q={codes}"

            try:
                resp = self.session.get(url, timeout=10)
                if resp.status_code == 200 and resp.text:
                    # 解析响应
                    batch_data = self._parse_realtime_response(resp.text, batch)
                    all_data.extend(batch_data)
                    logger.info(f"成功获取 {len(batch_data)} 只股票数据")
            except Exception as e:
                logger.warning(f"获取批次数据失败: {e}")

            # 避免请求过快
            time.sleep(0.5)

        logger.info(f"批量获取完成，共 {len(all_data)} 只股票")
        return all_data

    def _parse_realtime_response(self, response_text: str, stock_list: List[Dict]) -> List[Dict]:
        """
        解析腾讯API响应

        Args:
            response_text: 响应文本
            stock_list: 股票列表

        Returns:
            解析后的数据列表
        """
        data_list = []

        try:
            # 腾讯API返回格式: v_sh600000="1~浦发银行~10.15~..."
            lines = response_text.strip().split('\\n')
            for line in lines:
                if '=' in line and '"' in line:
                    code = line.split('=')[0].replace('v_', '').replace('"', '')
                    content = line.split('=')[1].strip('"')

                    if '~' in content:
                        parts = content.split('~')
                        if len(parts) > 6:
                            try:
                                data = {
                                    'code': code,
                                    'name': parts[1],
                                    'price': float(parts[3]),
                                    'prev_close': float(parts[4]),
                                    'open': float(parts[5]) if parts[5] else 0,
                                    'high': float(parts[33]) if len(parts) > 33 and parts[33] else 0,
                                    'low': float(parts[34]) if len(parts) > 34 and parts[34] else 0,
                                    'volume': float(parts[6]) if parts[6] else 0,
                                    'amount': float(parts[37]) if len(parts) > 37 and parts[37] else 0,
                                }
                                data['change_pct'] = (data['price'] - data['prev_close']) / data['prev_close'] * 100 if data['prev_close'] > 0 else 0
                                data_list.append(data)
                            except (ValueError, IndexError) as e:
                                logger.debug(f"解析 {code} 失败: {e}")
                                continue

        except Exception as e:
            logger.error(f"解析响应失败: {e}")

        return data_list

    def fetch_kline_data(self, code: str, days: int = 60) -> Optional[Dict]:
        """
        获取K线数据

        Args:
            code: 股票代码
            days: 天数

        Returns:
            K线数据
        """
        try:
            # 先从缓存获取
            cached = self.cache.get(f"kline:tencent:{code}")
            if cached:
                return cached

            # 使用腾讯API获取K线
            # 腾讯API K线数据格式
            url = f"http://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
            params = {
                'param': f"{code},day,,,{days},qfq",
                'max_more': '1'
            }

            resp = self.session.get(url, params=params, timeout=10)
            if resp.status_code == 200:
                import json
                result = resp.json()
                if 'data' in result and code in result['data']:
                    kline_data = result['data'][code].get('qfqday', [])
                    if kline_data:
                        # 解析K线数据
                        closes = [float(k[2]) for k in kline_data]
                        highs = [float(k[3]) for k in kline_data]
                        lows = [float(k[4]) for k in kline_data]
                        volumes = [float(k[5]) for k in kline_data]
                        amounts = [float(k[6]) if len(k) > 6 else 0 for k in kline_data]

                        data = {
                            'closes': closes[-days:],
                            'highs': highs[-days:],
                            'lows': lows[-days:],
                            'volumes': volumes[-days:],
                            'amounts': amounts[-days:],
                        }

                        # 保存到缓存
                        self.cache.set(f"kline:tencent:{code}", data, ttl=3600)
                        return data

        except Exception as e:
            logger.debug(f"获取K线数据失败 {code}: {e}")

        return None


def fetch_market_data_tencent(max_workers: int = 10) -> List[Dict]:
    """
    快捷函数：使用腾讯API获取市场数据

    Args:
        max_workers: 最大线程数

    Returns:
        市场数据列表
    """
    fetcher = TencentMarketFetcher(max_workers=max_workers)

    # 获取股票列表
    stock_list = fetcher.get_stock_list_tencent()

    if not stock_list:
        logger.error("股票列表为空")
        return []

    # 获取实时行情
    realtime_data = fetcher.get_realtime_data_batch(stock_list)

    logger.info(f"市场数据获取完成，共 {len(realtime_data)} 只股票")
    return realtime_data


if __name__ == "__main__":
    # 测试
    logger.info("测试腾讯API数据获取...")

    fetcher = TencentMarketFetcher()

    # 测试获取股票列表
    stocks = fetcher.get_stock_list_tencent()
    print(f"获取到 {len(stocks)} 只股票")

    # 测试获取实时数据
    if stocks:
        test_stocks = stocks[:10]
        realtime = fetcher.get_realtime_data_batch(test_stocks)
        print(f"\\n实时数据示例:")
        for data in realtime[:5]:
            print(f"{data['name']} ({data['code']}): {data['price']:.2f}元 {data['change_pct']:+.2f}%")
