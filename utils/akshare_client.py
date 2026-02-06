#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AkShare客户端封装
提供AkShare API的统一访问接口
"""

import time
import pandas as pd
from typing import Optional, List, Dict
from utils.logger import get_logger

logger = get_logger("AkShareClient")


class AkShareClient:
    """AkShare客户端"""

    def __init__(self):
        """初始化客户端"""
        self._akshare = None
        self._initialized = False

    def _init_akshare(self):
        """延迟导入AkShare"""
        if not self._initialized:
            try:
                import akshare as ak
                self._akshare = ak
                self._initialized = True
                logger.info("AkShare模块加载成功")
            except ImportError:
                logger.error("AkShare未安装，请执行: pip install akshare")
                raise

    @property
    def ak(self):
        """获取akshare模块"""
        if not self._initialized:
            self._init_akshare()
        return self._akshare

    def get_stock_list_em(self) -> pd.DataFrame:
        """
        获取东方财富A股列表

        Returns:
            DataFrame包含股票代码、名称等基本信息
        """
        try:
            logger.info("正在获取A股全市场列表...")
            df = self.ak.stock_zh_a_spot_em()

            # 清洗数据
            df = df[['代码', '名称', '最新价', '涨跌幅', '成交量', '成交额', '换手率', '市盈率-动态', '总市值']].copy()
            df.columns = ['code', 'name', 'price', 'change_pct', 'volume', 'amount', 'turnover', 'pe', 'market_cap']

            # 过滤无效数据
            df = df[df['price'] > 0].copy()
            df = df.dropna(subset=['code', 'name'])

            logger.info(f"成功获取A股列表: {len(df)}只股票")
            return df

        except Exception as e:
            logger.error(f"获取A股列表失败: {e}")
            return pd.DataFrame()

    def get_stock_individual_info_em(self, symbol: str) -> Dict:
        """
        获取个股信息

        Args:
            symbol: 股票代码 (如 'sh600000' 或 'sz000001')

        Returns:
            包含股票详细信息的字典
        """
        try:
            # 东方财富个股信息
            info = self.ak.stock_individual_info_em(symbol=symbol)
            return info.to_dict()

        except Exception as e:
            logger.warning(f"获取个股信息失败 {symbol}: {e}")
            return {}

    def get_stock_zh_a_hist(self, symbol: str, period: str = "daily", start_date: str = None, end_date: str = None,
                           adjust: str = "qfq") -> pd.DataFrame:
        """
        获取A股历史行情数据

        Args:
            symbol: 股票代码 (如 '600000' 或 '000001')
            period: 周期 ('daily', 'weekly', 'monthly')
            start_date: 开始日期 (格式 '20240101')
            end_date: 结束日期 (格式 '20241231')
            adjust: 复权类型 ('qfq'-前复权, 'hfq'-后复权, ''-不复权)

        Returns:
            K线数据DataFrame
        """
        try:
            df = self.ak.stock_zh_a_hist(
                symbol=symbol,
                period=period,
                start_date=start_date,
                end_date=end_date,
                adjust=adjust
            )

            if df is not None and len(df) > 0:
                # 标准化列名
                df = df[['日期', '开盘', '收盘', '最高', '最低', '成交量', '成交额']].copy()
                df.columns = ['date', 'open', 'close', 'high', 'low', 'volume', 'amount']
                df = df.sort_values('date').reset_index(drop=True)
                return df

        except Exception as e:
            logger.warning(f"获取历史数据失败 {symbol}: {e}")

        return pd.DataFrame()

    def get_stock_financial_analysis(self, symbol: str) -> Dict:
        """
        获取股票财务分析数据

        Args:
            symbol: 股票代码

        Returns:
            包含财务指标的字典
        """
        try:
            # 获取财务指标
            indicator = self.ak.stock_financial_analysis_indicator(symbol=symbol)

            if indicator is not None and len(indicator) > 0:
                # 取最新一期数据
                latest = indicator.iloc[0]
                return {
                    'roe': latest.get('净资产收益率', 0),
                    'revenue_growth': latest.get('营业总收入同比增长', 0),
                    'profit_growth': latest.get('净利润同比增长', 0),
                    'debt_ratio': latest.get('负债率', 0),
                }

        except Exception as e:
            logger.warning(f"获取财务数据失败 {symbol}: {e}")

        return {}

    def get_money_flow_hist(self, symbol: str, days: int = 5) -> pd.DataFrame:
        """
        获取资金流向历史数据

        Args:
            symbol: 股票代码
            days: 天数

        Returns:
            资金流向数据
        """
        try:
            df = self.ak.stock_individual_fund_flow_rank(
                symbol=symbol,
                indicator="今日"
            )

            if df is not None and len(df) > 0:
                return df

        except Exception as e:
            logger.warning(f"获取资金流向失败 {symbol}: {e}")

        return pd.DataFrame()

    def retry_request(self, func, max_retries: int = 3, delay: float = 1.0, *args, **kwargs):
        """
        带重试的请求

        Args:
            func: 要执行的函数
            max_retries: 最大重试次数
            delay: 重试延迟(秒)
            *args, **kwargs: 函数参数

        Returns:
            函数执行结果
        """
        last_error = None

        for attempt in range(max_retries):
            try:
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                last_error = e
                logger.warning(f"请求失败 (尝试 {attempt + 1}/{max_retries}): {e}")

                if attempt < max_retries - 1:
                    time.sleep(delay)

        logger.error(f"请求失败，已达最大重试次数: {last_error}")
        return None


# 全局单例
_akshare_client = None


def get_akshare_client() -> AkShareClient:
    """获取AkShare客户端单例"""
    global _akshare_client
    if _akshare_client is None:
        _akshare_client = AkShareClient()
    return _akshare_client
