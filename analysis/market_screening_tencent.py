#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
市场筛选器 - 腾讯API版本
使用腾讯免费API从数据库股票池中筛选TOP100优质股
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import requests
import sqlite3
from typing import List, Dict, Optional
from datetime import datetime
from analysis.stock_selector import SmartStockSelector, TechnicalIndicators
from core.stock_data_fetcher import get_kline_data
from utils.cache_manager import get_cache_manager
from utils.logger import get_logger

logger = get_logger("TencentMarketScreening")


class TencentMarketScreening:
    """市场筛选器 - 腾讯API版本"""

    def __init__(self):
        """初始化筛选器"""
        self.selector = SmartStockSelector()
        self.indicators = TechnicalIndicators()
        self.cache = get_cache_manager()
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })

        # 获取上证指数数据（用于RPS计算）
        self.index_closes = self._fetch_index_data_tencent()

        logger.info("TencentMarketScreening初始化完成")

    def _fetch_index_data_tencent(self) -> List[float]:
        """获取上证指数K线数据（使用腾讯API）"""
        try:
            # 使用腾讯API获取上证指数
            kline = get_kline_data('sh000001', days=60)
            if kline and 'closes' in kline:
                return kline['closes']
        except Exception as e:
            logger.warning(f"获取指数数据失败: {e}")
        return []

    def get_realtime_data_tencent(self, code: str) -> Optional[Dict]:
        """
        使用腾讯API获取实时行情

        Args:
            code: 股票代码

        Returns:
            实时行情数据
        """
        try:
            # 先从缓存获取
            cached = self.cache.get(f"tencent:realtime:{code}")
            if cached:
                return cached

            # 使用腾讯API
            url = f"http://qt.gtimg.cn/q={code}"
            resp = self.session.get(url, timeout=5)

            if resp.status_code == 200 and '~' in resp.text:
                parts = resp.text.split('"')[1].split('~')
                if len(parts) > 6:
                    data = {
                        'code': code,
                        'name': parts[1],
                        'price': float(parts[3]),
                        'prev_close': float(parts[4]),
                        'high': float(parts[33]) if len(parts) > 33 and parts[33] else 0,
                        'low': float(parts[34]) if len(parts) > 34 and parts[34] else 0,
                        'open': float(parts[5]) if parts[5] else 0,
                        'volume': float(parts[6]) if parts[6] else 0,
                        'amount': 0,  # 腾讯API不直接提供
                    }
                    data['change_pct'] = (data['price'] - data['prev_close']) / data['prev_close'] * 100 if data['prev_close'] > 0 else 0

                    # 保存到缓存（30秒）
                    self.cache.set(f"tencent:realtime:{code}", data, ttl=30)

                    return data
        except Exception as e:
            logger.debug(f"获取{code}实时数据失败: {e}")

        return None

    def fetch_all_stocks_data(self, stock_list: List[Dict]) -> List[Dict]:
        """
        批量获取所有股票的实时数据

        Args:
            stock_list: 股票列表

        Returns:
            股票数据列表
        """
        logger.info(f"开始获取 {len(stock_list)} 只股票的实时数据...")

        all_data = []
        for stock in stock_list:
            code = stock['code']
            data = self.get_realtime_data_tencent(code)
            if data:
                all_data.append(data)

        logger.info(f"成功获取 {len(all_data)}/{len(stock_list)} 只股票数据")
        return all_data

    def calculate_comprehensive_score(self, stock_data: Dict) -> Optional[Dict]:
        """
        计算综合得分（复用SmartStockSelector的200分评分系统）

        Args:
            stock_data: 股票数据

        Returns:
            评分结果
        """
        try:
            # 获取K线数据
            kline = get_kline_data(stock_data['code'], days=60)
            if not kline:
                return None

            # 补充amounts字段
            if 'amounts' not in kline:
                kline['amounts'] = [v * kline['closes'][i] if i < len(kline['closes']) else v
                                     for i, v in enumerate(kline['volumes'])]

            # 使用SmartStockSelector计算得分
            result = self.selector.calculate_stock_score(
                stock_data['name'],
                stock_data['code'],
                stock_data,
                kline
            )

            return result

        except Exception as e:
            logger.warning(f"计算 {stock_data.get('name', stock_data['code'])} 评分失败: {e}")
            return None

    def screen_market(self, top_n: int = 100, exclude_boards: List[str] = None) -> List[Dict]:
        """
        从数据库筛选TOP N股票

        Args:
            top_n: TOP数量
            exclude_boards: 要排除的板块列表，如 ['300', '688'] 表示排除创业板和科创板

        Returns:
            TOP N股票列表
        """
        if exclude_boards is None:
            exclude_boards = []

        # 记录排除的板块
        board_names = {
            '300': '创业板',
            '688': '科创板',
            '8': '北交所',
            '43': '北交所'
        }
        excluded_names = [board_names.get(b, b) for b in exclude_boards]
        if excluded_names:
            logger.info(f"排除板块: {', '.join(excluded_names)}")

        logger.info(f"开始筛选市场TOP {top_n}股票...")

        # 1. 从数据库获取股票列表
        logger.info("步骤1: 从数据库获取股票列表...")
        conn = sqlite3.connect('data/stock_data.db')
        cursor = conn.execute('SELECT code, name, sector FROM stock_list')
        all_stocks = [{'code': row[0], 'name': row[1], 'sector': row[2]} for row in cursor.fetchall()]
        conn.close()

        if not all_stocks:
            logger.error("数据库中没有股票数据")
            return []

        # 2. 根据板块过滤
        if exclude_boards:
            original_count = len(all_stocks)
            stock_list = []
            for stock in all_stocks:
                code = stock['code']
                # 检查是否在排除列表中
                should_exclude = False
                for excluded in exclude_boards:
                    if excluded in code:
                        should_exclude = True
                        break

                if not should_exclude:
                    stock_list.append(stock)

            excluded_count = original_count - len(stock_list)
            logger.info(f"已排除 {excluded_count} 只{', '.join(excluded_names)}股票")
        else:
            stock_list = all_stocks

        logger.info(f"筛选池中共有 {len(stock_list)} 只股票")

        # 2. 批量获取实时数据
        logger.info("步骤2: 批量获取实时数据...")
        realtime_data_list = self.fetch_all_stocks_data(stock_list)

        if not realtime_data_list:
            logger.error("未能获取任何实时数据")
            return []

        # 3. 计算综合得分
        logger.info("步骤3: 计算综合得分...")
        scored_stocks = []

        for stock_data in realtime_data_list:
            result = self.calculate_comprehensive_score(stock_data)
            if result:
                scored_stocks.append(result)

        # 4. 排序筛选TOP N
        logger.info("步骤4: 排序筛选...")
        scored_stocks.sort(key=lambda x: x['score'], reverse=True)
        top_stocks = scored_stocks[:top_n]

        # 5. 保存结果
        logger.info("步骤5: 保存结果...")
        result = {
            'screening_time': datetime.now().isoformat(),
            'data_source': 'Tencent Free API',
            'total_stocks': len(stock_list),
            'analyzed_stocks': len(scored_stocks),
            'top_n': top_n,
            'stocks': top_stocks,
        }

        self.cache.save_screening_result(result, ttl=86400)
        self.cache.save_top_stocks(top_n, top_stocks, ttl=86400)

        logger.info(f"筛选完成！TOP {top_n} 股票:")
        for i, stock in enumerate(top_stocks[:10], 1):
            logger.info(f"  {i}. {stock['name']} - 总分: {stock['score']}")

        # 6. 发送微信通知（完整报告）
        self._send_screening_notification(result, top_n)

        return top_stocks

    def _send_screening_notification(self, result: Dict, top_n: int):
        """发送筛选报告通知"""
        try:
            from utils.notification import send_notification

            top_stocks = result['stocks']
            low_buy_stocks = [s for s in top_stocks if s.get('is_low_buy', False)]

            # 构建完整报告内容
            content = f'''筛选完成时间: {result['screening_time'][:19]}
数据源: {result['data_source']}
分析数量: {result['analyzed_stocks']}/{result['total_stocks']}只

【TOP 20 优质股】
'''

            # TOP 20
            for i, stock in enumerate(top_stocks[:20], 1):
                low_buy_tag = ' [低吸]' if stock.get('is_low_buy') else ''
                content += f"{i}. {stock['name']}({stock['code']}) {stock['score']}分{low_buy_tag}\n"
                content += f"   {stock['price']:.2f}元({stock['change_pct']:+.2f}%) 位置:{stock['position_pct']:.0f}% RSI:{stock['rsi']:.1f}\n"

            content += f"\n【低吸机会汇总: {len(low_buy_stocks)}只】\n"

            # 低吸机会（显示前30只）
            for stock in low_buy_stocks[:30]:
                content += f"- {stock['name']}({stock['code']}) {stock['score']}分 位置:{stock['position_pct']:.0f}% RSI:{stock['rsi']:.1f}\n"

            # 统计信息
            high_score = sum(1 for s in top_stocks if s['score'] >= 170)
            mid_score = sum(1 for s in top_stocks if 160 <= s['score'] < 170)
            low_score = sum(1 for s in top_stocks if s['score'] < 160)

            content += f"\n【统计信息】\n"
            content += f"高分股(≥170): {high_score}只\n"
            content += f"中分股(160-169): {mid_score}只\n"
            content += f"低分股(<160): {low_score}只\n"
            content += f"低吸机会: {len(low_buy_stocks)}只\n"

            # 检查长度，Server酱免费版限制20480字符
            if len(content) > 19000:
                content = content[:19000] + "\n...(内容已截断，完整报告请查看文件)"

            # 发送通知
            title = f"【A股TOP{top_n}筛选报告】"
            send_notification(title, content)
            logger.info("微信通知已发送")

        except Exception as e:
            logger.error(f"发送通知失败: {e}")


def screen_top_stocks_tencent(top_n: int = 100, exclude_boards: List[str] = None) -> List[Dict]:
    """
    快捷函数：使用腾讯API筛选TOP股票

    Args:
        top_n: TOP数量
        exclude_boards: 要排除的板块列表，默认排除创业板 ['300']

    Returns:
        TOP股票列表
    """
    if exclude_boards is None:
        # 默认排除创业板
        exclude_boards = ['300']

    screener = TencentMarketScreening()
    return screener.screen_market(top_n, exclude_boards)


if __name__ == "__main__":
    # 测试筛选
    import time
    import sys

    start_time = time.time()

    # 默认排除创业板，可以通过命令行参数控制
    exclude_boards = ['300']  # 排除创业板

    if '--include-chinext' in sys.argv:
        exclude_boards = []  # 不排除任何板块

    if '--exclude-kcb' in sys.argv:
        exclude_boards.append('688')  # 同时排除科创板

    top_stocks = screen_top_stocks_tencent(top_n=100, exclude_boards=exclude_boards)

    elapsed = time.time() - start_time
    print(f"\n筛选完成！耗时: {elapsed:.1f}秒")
    print(f"TOP 10:")
    for i, stock in enumerate(top_stocks[:10], 1):
        print(f"  {i}. {stock['name']} ({stock['code']}) - {stock['score']}分")
