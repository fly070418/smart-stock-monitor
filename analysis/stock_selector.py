#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能选股模块（增强版）
每天选出30只最具潜力的股票
选股条件：低吸位置、多因子评分、板块龙头、资金流入等

增强因子：
- 均线系统（多头排列、均线支撑）
- 布林带（下轨支撑、收口突破）
- OBV能量潮
- ATR波动率
- 连续涨跌统计
- 换手率分析
- 相对强度RPS
- 板块龙头识别
- 板块强度联动
"""

import sys
import os
# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
import time
import datetime
import json
import sqlite3
import numpy as np
from redis import Redis
from config_loader import get_config
from pathlib import Path
from collections import defaultdict

# ==================== 配置 ====================

config = get_config()

# Redis配置
redis_config = config.get_redis_config()
REDIS_HOST = redis_config["host"]
REDIS_PORT = redis_config["port"]
REDIS_DB = redis_config["db"]

# 数据库文件
DB_FILE = config.get_db_file()

# 从配置读取持仓股票
HOLDINGS = config.get_holdings()

# 从配置读取候选股票池（人工添加的股票）
CANDIDATE_POOL = config.get_candidates()

# 目标选股数量
TARGET_STOCKS_COUNT = 30


# ==================== 数据库操作 ====================

def get_recommended_stocks_from_db():
    """从数据库获取推荐股票池（前一日筛选的优质股票）"""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.row_factory = sqlite3.Row
            # 从推荐股票表中获取
            cursor = conn.execute("""
                SELECT code, name, sector
                FROM recommended_stocks
                WHERE date = (SELECT MAX(date) FROM recommended_stocks)
                ORDER BY score DESC
            """)
            return {row["name"]: {"code": row["code"], "sector": row["sector"]} for row in cursor.fetchall()}
    except:
        return {}

def get_all_stocks_from_db():
    """从数据库获取所有股票列表"""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            cursor = conn.execute("SELECT code, name, sector FROM stock_list ORDER BY name")
            return {row[1]: {"code": row[0], "sector": row[2]} for row in cursor.fetchall()}
    except:
        return {}


# ==================== 数据获取 ====================

def get_realtime_data(code):
    """获取实时行情"""
    try:
        url = f"https://qt.gtimg.cn/q={code}"
        resp = requests.get(url, timeout=3)
        resp.encoding = "gbk"
        if "~" in resp.text:
            parts = resp.text.split('"')[1].split('~')
            return {
                "price": float(parts[3]),
                "prev_close": float(parts[4]),
                "high": float(parts[41]),
                "low": float(parts[42]),
                "open": float(parts[5]),
                "volume": float(parts[6]),
                "amount": float(parts[37]) if len(parts) > 37 else 0,
                "turnover": float(parts[38]) if len(parts) > 38 and parts[38] else 0,  # 换手率
            }
    except:
        pass
    return None


def get_kline_data(code, days=60):
    """获取K线数据"""
    try:
        url = "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get"
        params = {"param": f"{code},day,,,{days},qfq", "type": "rtjson"}
        resp = requests.get(url, params=params, timeout=10)
        if resp.status_code == 200:
            result = resp.json()
            if "data" in result and code in result["data"]:
                klines = result["data"][code]["qfqday"]
                return {
                    "dates": [str(k[0]) for k in klines],
                    "opens": [float(k[1]) for k in klines],
                    "closes": [float(k[2]) for k in klines],
                    "highs": [float(k[3]) for k in klines],
                    "lows": [float(k[4]) for k in klines],
                    "volumes": [float(k[5]) for k in klines],
                    "amounts": [float(k[8]) if len(k) > 8 else 0 for k in klines],
                }
    except:
        pass
    return None


def get_index_data(index_code="sh000001", days=60):
    """获取大盘指数数据"""
    try:
        url = "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get"
        params = {"param": f"{index_code},day,,,{days},qfq", "type": "rtjson"}
        resp = requests.get(url, params=params, timeout=10)
        if resp.status_code == 200:
            result = resp.json()
            if "data" in result and index_code in result["data"]:
                klines = result["data"][index_code]["qfqday"]
                return [float(k[2]) for k in klines]  # 收盘价
    except:
        pass
    return None


# ==================== 技术指标 ====================

class TechnicalIndicators:
    """技术指标计算器"""

    @staticmethod
    def rsi(closes, period=14):
        if len(closes) < period + 1:
            return 50
        gains = []
        losses = []
        for i in range(1, len(closes)):
            change = closes[i] - closes[i-1]
            gains.append(max(change, 0))
            losses.append(max(-change, 0))
        avg_gain = np.mean(gains[-period:])
        avg_loss = np.mean(losses[-period:])
        if avg_loss == 0:
            return 100
        rs = avg_gain / avg_loss
        return round(100 - (100 / (1 + rs)), 1)

    @staticmethod
    def macd(closes):
        if len(closes) < 26:
            return None, None, 0
        ema12 = np.mean(closes[-12:])
        ema26 = np.mean(closes[-26:])
        dif = ema12 - ema26
        dea = dif * 0.8
        trend = 1 if dif > 0 else -1
        return round(dif, 4), round(dea, 4), trend

    @staticmethod
    def kdj(highs, lows, closes, n=9):
        if len(closes) < n:
            return 50, 50, 50
        recent_high = max(highs[-n:])
        recent_low = min(lows[-n:])
        if recent_high == recent_low:
            return 50, 50, 50
        rsv = (closes[-1] - recent_low) / (recent_high - recent_low) * 100
        k = (2/3) * 50 + (1/3) * rsv
        d = (2/3) * 50 + (1/3) * k
        j = 3 * k - 2 * d
        return round(k, 1), round(d, 1), round(j, 1)

    @staticmethod
    def position_pct(price, closes):
        """价格位置百分比"""
        if len(closes) < 60:
            period = len(closes)
        else:
            period = 60
        if period == 0:
            return 50
        high_period = max(closes[-period:])
        low_period = min(closes[-period:])
        if high_period == low_period:
            return 50
        return round((price - low_period) / (high_period - low_period) * 100, 0)

    @staticmethod
    def volume_ratio(current_volume, volumes):
        """量比"""
        if len(volumes) < 5:
            return 1
        avg_volume = np.mean(volumes[-5:])
        return round(current_volume / avg_volume, 2) if avg_volume > 0 else 1

    @staticmethod
    def money_flow_ratio(current_amount, amounts):
        """资金流入比例"""
        if len(amounts) < 5:
            return 1
        avg_amount = np.mean(amounts[-5:])
        return round(current_amount / avg_amount, 2) if avg_amount > 0 else 1

    @staticmethod
    def is_low_buy_position(position_pct, rsi, kdj_k):
        """判断是否为低吸位置"""
        # 低吸条件：位置较低 + RSI超卖或偏低 + KDJ低位
        score = 0
        if position_pct <= 20:
            score += 3
        elif position_pct <= 40:
            score += 2
        elif position_pct >= 80:
            score -= 2

        if rsi <= 30:
            score += 3
        elif rsi <= 40:
            score += 2
        elif rsi >= 70:
            score -= 2

        if kdj_k <= 20:
            score += 2
        elif kdj_k <= 40:
            score += 1
        elif kdj_k >= 80:
            score -= 2

        return score >= 4  # 综合得分>=4视为低吸位置

    # ==================== 新增技术指标 ====================

    @staticmethod
    def ma(closes, period):
        """移动平均线"""
        if len(closes) < period:
            return None
        return round(sum(closes[-period:]) / period, 2)

    @staticmethod
    def ma_alignment(closes, price):
        """
        均线多头排列检测
        返回排列强度分数 (0-10)
        """
        if len(closes) < 60:
            return 0

        ma5 = TechnicalIndicators.ma(closes, 5)
        ma10 = TechnicalIndicators.ma(closes, 10)
        ma20 = TechnicalIndicators.ma(closes, 20)
        ma60 = TechnicalIndicators.ma(closes, 60)

        if not all([ma5, ma10, ma20, ma60]):
            return 0

        # 多头排列：价格 > MA5 > MA10 > MA20 > MA60
        score = 0
        if price > ma5:
            score += 2
        if ma5 > ma10:
            score += 2
        if ma10 > ma20:
            score += 2
        if ma20 > ma60:
            score += 2
        # 各均线向上
        if len(closes) >= 5:
            ma5_prev = TechnicalIndicators.ma(closes[:-1], 5)
            if ma5_prev and ma5 > ma5_prev:
                score += 2

        return score

    @staticmethod
    def ma_support(closes, price):
        """
        均线支撑检测
        检查价格是否在重要均线附近获得支撑
        """
        if len(closes) < 20:
            return 0

        ma20 = TechnicalIndicators.ma(closes, 20)
        ma60 = TechnicalIndicators.ma(closes, 60)

        score = 0
        # 价格在MA20附近(±2%)
        if ma20:
            diff_pct = abs(price - ma20) / ma20 * 100
            if diff_pct <= 2:
                score += 5
            elif diff_pct <= 3:
                score += 3

        # 价格在MA60附近(±3%)
        if ma60:
            diff_pct = abs(price - ma60) / ma60 * 100
            if diff_pct <= 3:
                score += 5
            elif diff_pct <= 5:
                score += 3

        return score

    @staticmethod
    def bollinger_bands(closes, period=20, std_dev=2):
        """
        布林带
        返回：(上轨, 中轨, 下轨, 带宽, %B)
        """
        if len(closes) < period:
            return None, None, None, 0, 50

        middle = sum(closes[-period:]) / period
        std = np.std(closes[-period:])
        upper = middle + std_dev * std
        lower = middle - std_dev * std

        # 带宽 = (上轨 - 下轨) / 中轨
        bandwidth = (upper - lower) / middle * 100 if middle > 0 else 0

        # %B = (价格 - 下轨) / (上轨 - 下轨) * 100
        if upper != lower:
            pct_b = (closes[-1] - lower) / (upper - lower) * 100
        else:
            pct_b = 50

        return round(upper, 2), round(middle, 2), round(lower, 2), round(bandwidth, 2), round(pct_b, 1)

    @staticmethod
    def bollinger_signal(price, closes):
        """布林带信号分析"""
        upper, middle, lower, bandwidth, pct_b = TechnicalIndicators.bollinger_bands(closes)

        if not upper:
            return 0, 0, 0

        score = 0
        support_score = 0
        squeeze_score = 0

        # 下轨支撑（超卖反弹机会）
        if price <= lower * 1.02:  # 接近下轨
            support_score = 10
        elif price <= lower * 1.05:
            support_score = 7
        elif price <= lower * 1.08:
            support_score = 5

        # %B指标
        if pct_b <= 20:  # 接近下轨
            score += 8
        elif pct_b >= 80:  # 接近上轨
            score -= 5
        elif 40 <= pct_b <= 60:  # 中性区域
            score += 3

        # 布林带收口（波动率收缩，可能突破）
        if bandwidth <= 5:  # 收口
            squeeze_score = 8
        elif bandwidth <= 10:
            squeeze_score = 5

        return score + support_score, support_score, squeeze_score

    @staticmethod
    def obv(closes, volumes):
        """
        OBV能量潮
        返回：OBV值, OBV趋势(1上升/-1下降/0横盘)
        """
        if len(closes) < 2 or len(volumes) < 2:
            return 0, 0

        obv_values = [volumes[0]]
        for i in range(1, len(closes)):
            if closes[i] > closes[i-1]:
                obv_values.append(obv_values[-1] + volumes[i])
            elif closes[i] < closes[i-1]:
                obv_values.append(obv_values[-1] - volumes[i])
            else:
                obv_values.append(obv_values[-1])

        # 判断趋势
        if len(obv_values) < 10:
            return obv_values[-1], 0

        recent_obv = obv_values[-10:]
        slope = (recent_obv[-1] - recent_obv[0]) / 10
        if slope > 0:
            trend = 1
        elif slope < 0:
            trend = -1
        else:
            trend = 0

        return obv_values[-1], trend

    @staticmethod
    def atr(highs, lows, closes, period=14):
        """平均真实波幅"""
        if len(closes) < period + 1:
            return 0

        tr_list = []
        for i in range(1, len(closes)):
            high_low = highs[i] - lows[i]
            high_close = abs(highs[i] - closes[i-1])
            low_close = abs(lows[i] - closes[i-1])
            tr = max(high_low, high_close, low_close)
            tr_list.append(tr)

        if len(tr_list) < period:
            return 0

        return round(np.mean(tr_list[-period:]), 2)

    @staticmethod
    def consecutive_days(closes, limit=10):
        """
        连续涨跌统计
        返回：(连涨天数, 连跌天数)
        """
        if len(closes) < 2:
            return 0, 0

        up_days = 0
        down_days = 0

        # 从最近一天往前统计
        for i in range(len(closes)-1, 0, -1):
            if closes[i] > closes[i-1]:
                up_days += 1
                if up_days >= limit:
                    break
            elif closes[i] < closes[i-1]:
                down_days += 1
                if down_days >= limit:
                    break
            else:
                break

        return up_days, down_days

    @staticmethod
    def rps(stock_closes, index_closes):
        """
        相对强度指标 (Relative Price Strength)
        RPS = (股票涨幅 - 指数涨幅) / abs(指数涨幅) * 100
        """
        if len(stock_closes) < 20 or len(index_closes) < 20:
            return 50

        stock_return = (stock_closes[-1] - stock_closes[0]) / stock_closes[0] * 100
        index_return = (index_closes[-1] - index_closes[0]) / index_closes[0] * 100

        if index_return == 0:
            return 50

        rps = (stock_return - index_return) / abs(index_return) * 100
        return round(rps, 1)


# ==================== 智能选股 ====================

class SmartStockSelector:
    """智能选股器（增强版）"""

    def __init__(self):
        self.redis = Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=False)
        self.indicators = TechnicalIndicators()
        # 获取大盘数据用于计算RPS
        self.index_closes = get_index_data("sh000001", 60)

    def calculate_stock_score(self, name, code, realtime_data, kline_data):
        """计算股票综合得分（增强版 - 200分制）"""
        if not realtime_data or not kline_data:
            return None

        closes = kline_data["closes"]
        highs = kline_data["highs"]
        lows = kline_data["lows"]
        volumes = kline_data["volumes"]
        amounts = kline_data["amounts"]

        price = realtime_data["price"]
        change_pct = (price - realtime_data["prev_close"]) / realtime_data["prev_close"] * 100
        turnover = realtime_data.get("turnover", 0)

        # 计算原有技术指标
        rsi = self.indicators.rsi(closes)
        macd_dif, macd_dea, macd_trend = self.indicators.macd(closes)
        kdj_k, kdj_d, kdj_j = self.indicators.kdj(highs, lows, closes)
        position_pct = self.indicators.position_pct(price, closes)
        vol_ratio = self.indicators.volume_ratio(realtime_data["volume"], volumes)
        money_ratio = self.indicators.money_flow_ratio(realtime_data.get("amount", 0), amounts)

        # ========== 新增技术指标 ==========
        ma_align_score = self.indicators.ma_alignment(closes, price)
        ma_support_score = self.indicators.ma_support(closes, price)
        bollinger_score, boll_support, boll_squeeze = self.indicators.bollinger_signal(price, closes)
        obv_value, obv_trend = self.indicators.obv(closes, volumes)
        atr = self.indicators.atr(highs, lows, closes)
        up_days, down_days = self.indicators.consecutive_days(closes)
        rps = self.indicators.rps(closes, self.index_closes) if self.index_closes else 50

        # 基础分100分
        total_score = 100
        score_details = {}

        # ========== 原有因子（优化权重） ==========

        # 1. 低吸位置得分 (0-25分)
        low_buy_score = 0
        if position_pct <= 20:
            low_buy_score += 12
        elif position_pct <= 40:
            low_buy_score += 8
        elif position_pct >= 80:
            low_buy_score -= 12

        if rsi <= 30:
            low_buy_score += 8
        elif rsi <= 45:
            low_buy_score += 4
        elif rsi >= 70:
            low_buy_score -= 8

        if kdj_k <= 20:
            low_buy_score += 5
        elif kdj_k >= 80:
            low_buy_score -= 5

        total_score += low_buy_score
        score_details["低吸位置"] = low_buy_score

        # 2. 技术面得分 (0-18分)
        tech_score = 0
        if macd_trend > 0 or (macd_dif and macd_dif > -0.1):
            tech_score += 7
        if kdj_k > kdj_d:
            tech_score += 6
        if rsi < 70:
            tech_score += 5

        total_score += tech_score
        score_details["技术面"] = tech_score

        # 3. 资金流向得分 (0-12分)
        money_score = 0
        if money_ratio >= 2:
            money_score += 8
        elif money_ratio >= 1.5:
            money_score += 5
        elif money_ratio >= 1.2:
            money_score += 3

        if vol_ratio >= 1.5:
            money_score += 4
        elif vol_ratio >= 1.2:
            money_score += 2

        total_score += money_score
        score_details["资金流向"] = money_score

        # 4. 涨跌幅得分 (0-12分)
        change_score = 0
        if -2 <= change_pct <= 3:
            change_score += 12
        elif -5 <= change_pct < -2:
            change_score += 8
        elif 3 < change_pct <= 5:
            change_score += 6
        elif change_pct > 8:
            change_score -= 8
        elif change_pct < -7:
            change_score -= 12

        total_score += change_score
        score_details["涨跌幅"] = change_score

        # ========== 新增因子 ==========

        # 5. 均线系统 (0-15分)
        ma_score = ma_align_score + ma_support_score
        total_score += ma_score
        score_details["均线系统"] = ma_score

        # 6. 布林带分析 (0-12分)
        boll_score = bollinger_score
        total_score += boll_score
        score_details["布林带"] = boll_score

        # 7. OBV能量潮 (0-8分)
        obv_score = 0
        if obv_trend > 0:  # OBV上升
            obv_score += 8
        elif obv_trend == 0:
            obv_score += 4
        # 如果价格上涨但OBV下降（背离），扣分
        if change_pct > 0 and obv_trend < 0:
            obv_score -= 6

        total_score += obv_score
        score_details["OBV能量潮"] = obv_score

        # 8. 连续涨跌 (0-7分)
        consecutive_score = 0
        if 2 <= up_days <= 4:  # 连涨2-4天，趋势良好
            consecutive_score += 7
        elif up_days == 1:
            consecutive_score += 4
        elif up_days >= 7:  # 连涨太多，注意回调
            consecutive_score -= 7
        elif 2 <= down_days <= 3:  # 小幅回调，可能是机会
            consecutive_score += 4
        elif down_days >= 5:  # 连续下跌，弱势
            consecutive_score -= 5

        total_score += consecutive_score
        score_details["连续涨跌"] = consecutive_score

        # 9. 相对强度RPS (0-10分)
        rps_score = 0
        if rps > 30:  # 显著强于大盘
            rps_score += 10
        elif rps > 10:
            rps_score += 7
        elif rps > 0:
            rps_score += 5
        elif rps < -20:  # 显弱于大盘
            rps_score -= 6

        total_score += rps_score
        score_details["相对强度RPS"] = rps_score

        # 10. 换手率分析 (0-8分)
        turnover_score = 0
        if 3 <= turnover <= 8:  # 适度活跃
            turnover_score += 8
        elif 1 <= turnover < 3:
            turnover_score += 5
        elif turnover > 15:  # 过热，风险大
            turnover_score -= 4

        total_score += turnover_score
        score_details["换手率"] = turnover_score

        # 11. 波动率/振幅得分 (0-8分)
        volatility = (realtime_data["high"] - realtime_data["low"]) / realtime_data["open"] * 100 if realtime_data["open"] > 0 else 0
        volatility_score = 0
        if 2 <= volatility <= 5:
            volatility_score += 8
        elif 5 < volatility <= 8:
            volatility_score += 4
        elif volatility < 1:
            volatility_score -= 3

        total_score += volatility_score
        score_details["波动率"] = volatility_score

        # 12. 持仓加分 (0-10分)
        holding_bonus = 10 if name in HOLDINGS else 0
        total_score += holding_bonus
        score_details["持仓加成"] = holding_bonus

        return {
            "name": name,
            "code": code,
            "score": round(total_score),
            "price": price,
            "change_pct": round(change_pct, 2),
            "position_pct": position_pct,
            "rsi": rsi,
            "kdj_k": kdj_k,
            "macd_trend": macd_trend,
            "vol_ratio": vol_ratio,
            "money_ratio": money_ratio,
            "is_low_buy": self.indicators.is_low_buy_position(position_pct, rsi, kdj_k),
            "ma_align": ma_align_score,
            "ma_support": ma_support_score,
            "boll_support": boll_support,
            "obv_trend": obv_trend,
            "up_days": up_days,
            "down_days": down_days,
            "rps": rps,
            "turnover": turnover,
            "score_details": score_details,
        }

    def calculate_sector_stats(self, stocks_data):
        """
        计算板块统计数据
        用于识别龙头和相对强度
        """
        sector_stats = defaultdict(lambda: {"stocks": [], "avg_change": [], "avg_volume": [], "avg_rsi": [], "momentum_20": []})

        for stock in stocks_data:
            sector = stock.get("sector", "其他")
            sector_stats[sector]["stocks"].append(stock)
            sector_stats[sector]["avg_change"].append(stock["change_pct"])
            sector_stats[sector]["avg_rsi"].append(stock["rsi"])
            # 计算20日动量（从K线数据中获取）
            if hasattr(self, 'stock_momentum_20'):
                sector_stats[sector]["momentum_20"].append(self.stock_momentum_20.get(stock["name"], 0))
            if "volume" in stock:
                sector_stats[sector]["avg_volume"].append(stock.get("volume", 0))

        # 计算板块内的排名和强度
        sector_strength = {}
        sector_rotation_scores = {}  # 板块轮动得分

        for sector, data in sector_stats.items():
            # 按涨跌幅排序
            sorted_stocks = sorted(data["stocks"], key=lambda x: x["change_pct"], reverse=True)
            for rank, stock in enumerate(sorted_stocks, 1):
                stock["sector_rank"] = rank
                stock["sector_total"] = len(sorted_stocks)
                # 龙头加分（前3名）
                if rank <= 3:
                    stock["is_leader"] = True
                else:
                    stock["is_leader"] = False

            # 计算板块强度
            avg_change = np.mean(data["avg_change"]) if data["avg_change"] else 0
            avg_rsi = np.mean(data["avg_rsi"]) if data["avg_rsi"] else 50
            avg_momentum = np.mean(data["momentum_20"]) if data["momentum_20"] else 0

            # 计算上涨股票占比（趋势强度）
            up_count = sum(1 for s in data["stocks"] if s["change_pct"] > 0)
            strength_pct = (up_count / len(data["stocks"]) * 100) if data["stocks"] else 50

            sector_strength[sector] = avg_change

            # ========== 板块轮动评分（15分制） ==========
            rotation_score = 0

            # 1. 板块动量得分（0-5分）：基于20日涨幅
            if avg_momentum >= 10:
                momentum_score = 5
            elif avg_momentum >= 5:
                momentum_score = 4
            elif avg_momentum >= 2:
                momentum_score = 3
            elif avg_momentum >= 0:
                momentum_score = 2
            elif avg_momentum >= -5:
                momentum_score = 1
            else:
                momentum_score = 0

            # 2. 板块RSI得分（0-5分）：基于板块整体RSI
            if 30 <= avg_rsi <= 50:  # 超卖但未过度
                rsi_score = 5
            elif 50 <= avg_rsi <= 65:  # 健康上涨
                rsi_score = 4
            elif avg_rsi < 30:  # 极度超卖
                rsi_score = 3
            elif 65 < avg_rsi <= 75:  # 偏强
                rsi_score = 2
            else:  # 超买区域
                rsi_score = 1

            # 3. 板块趋势强度（0-5分）：基于上涨股票占比
            if strength_pct >= 80:
                trend_score = 5
            elif strength_pct >= 60:
                trend_score = 4
            elif strength_pct >= 40:
                trend_score = 3
            elif strength_pct >= 20:
                trend_score = 2
            else:
                trend_score = 1

            rotation_score = momentum_score + rsi_score + trend_score

            # 保存板块轮动详情
            sector_rotation_scores[sector] = {
                "rotation_score": rotation_score,
                "momentum_score": momentum_score,
                "rsi_score": rsi_score,
                "trend_score": trend_score,
                "avg_change": avg_change,
                "avg_rsi": avg_rsi,
                "avg_momentum": avg_momentum,
                "strength_pct": strength_pct,
                "total_count": len(data["stocks"]),
                "up_count": up_count
            }

        # 为每只股票添加板块强度加分和轮动得分
        for stock in stocks_data:
            sector = stock.get("sector", "其他")
            sector_avg_change = sector_strength.get(sector, 0)
            stock["sector_strength"] = sector_avg_change

            # 获取板块轮动得分
            rotation_data = sector_rotation_scores.get(sector, {})
            stock["sector_rotation_score"] = rotation_data.get("rotation_score", 0)
            stock["sector_momentum_score"] = rotation_data.get("momentum_score", 0)
            stock["sector_rsi_score"] = rotation_data.get("rsi_score", 0)
            stock["sector_trend_score"] = rotation_data.get("trend_score", 0)

            # 板块强度联动加分（原有逻辑）
            strength_bonus = 0
            if sector_avg_change > 2:  # 强势板块
                if stock["is_leader"]:
                    strength_bonus = 8  # 龙头加分更多
                else:
                    strength_bonus = 5
            elif sector_avg_change > 0:
                if stock["is_leader"]:
                    strength_bonus = 5
                else:
                    strength_bonus = 3
            elif sector_avg_change < -2:  # 弱势板块
                strength_bonus = -3

            stock["strength_bonus"] = strength_bonus

        return sector_stats, sector_strength, sector_rotation_scores

    def select_stocks(self):
        """选出TOP30股票"""
        print("=" * 60)
        print(" 智能选股中... ".center(50))
        print("=" * 60)

        # 构建选股池：持仓股 + 候选股票池（人工添加）
        selection_pool = {}

        # 添加持仓股
        for name, info in HOLDINGS.items():
            selection_pool[name] = {
                "code": info["code"],
                "sector": info.get("sector", "持仓")
            }

        # 添加候选股票池（人工添加的）
        for name, info in CANDIDATE_POOL.items():
            if name not in selection_pool:
                selection_pool[name] = {
                    "code": info["code"],
                    "sector": info.get("sector", "候选")
                }

        print(f"持仓股: {len(HOLDINGS)}只")
        print(f"候选股票池: {len(CANDIDATE_POOL)}只")
        print(f"选股池: {len(selection_pool)}只")

        stock_scores = []

        # 用于存储20日动量数据
        self.stock_momentum_20 = {}

        # 分析选股池中的股票
        for name, info in selection_pool.items():
            code = info["code"]
            sector = info.get("sector", "其他")

            print(f"分析 {name}...", end="\r")

            # 获取实时数据
            realtime = get_realtime_data(code)
            if not realtime:
                continue

            # 获取K线数据
            kline = get_kline_data(code)
            if not kline:
                continue

            # 计算20日动量
            closes = kline["closes"]
            if len(closes) >= 20:
                momentum_20 = (closes[-1] - closes[-20]) / closes[-20] * 100
                self.stock_momentum_20[name] = momentum_20
            else:
                self.stock_momentum_20[name] = 0

            # 计算得分
            score_data = self.calculate_stock_score(name, code, realtime, kline)
            if score_data:
                score_data["sector"] = sector
                stock_scores.append(score_data)

            time.sleep(0.1)  # 避免请求过快

        # 如果选出的股票不足30只，从推荐股票池中补充
        if len(stock_scores) < TARGET_STOCKS_COUNT:
            print(f"\n选股池不足{TARGET_STOCKS_COUNT}只，从推荐股票池补充...")
            recommended_stocks = get_recommended_stocks_from_db()
            print(f"数据库推荐股票: {len(recommended_stocks)}只")

            selected_names = set(s["name"] for s in stock_scores)

            # 分析推荐股票池中的股票
            if len(recommended_stocks) > 0:
                print("正在分析推荐股票池...")
                for name, info in recommended_stocks.items():
                    if name in selected_names:
                        continue

                    code = info["code"]
                    sector = info.get("sector", "推荐")

                    print(f"分析 {name} ({sector})...", end="\r")

                    realtime = get_realtime_data(code)
                    if not realtime:
                        continue

                    kline = get_kline_data(code)
                    if not kline:
                        continue

                    # 计算20日动量
                    closes = kline["closes"]
                    if len(closes) >= 20:
                        momentum_20 = (closes[-1] - closes[-20]) / closes[-20] * 100
                        self.stock_momentum_20[name] = momentum_20
                    else:
                        self.stock_momentum_20[name] = 0

                    score_data = self.calculate_stock_score(name, code, realtime, kline)
                    if score_data:
                        score_data["sector"] = sector
                        stock_scores.append(score_data)

                    time.sleep(0.1)

                print(f"\n推荐股票池分析完成，共{len(stock_scores)}只股票")

            # 如果仍然不足，从全库股票中补充
            if len(stock_scores) < TARGET_STOCKS_COUNT:
                print(f"仍不足{TARGET_STOCKS_COUNT}只，从全库股票中智能选股...")
                all_stocks = get_all_stocks_from_db()
                print(f"全库股票: {len(all_stocks)}只，开始分析...")

                # 分析全库所有股票，智能排序
                for name, info in all_stocks.items():
                    if name in selected_names:
                        continue

                    code = info["code"]
                    sector = info.get("sector", "板块")

                    print(f"分析 {name} ({sector})...", end="\r")

                    realtime = get_realtime_data(code)
                    if not realtime:
                        continue

                    kline = get_kline_data(code)
                    if not kline:
                        continue

                    # 计算20日动量
                    closes = kline["closes"]
                    if len(closes) >= 20:
                        momentum_20 = (closes[-1] - closes[-20]) / closes[-20] * 100
                        self.stock_momentum_20[name] = momentum_20
                    else:
                        self.stock_momentum_20[name] = 0

                    score_data = self.calculate_stock_score(name, code, realtime, kline)
                    if score_data:
                        score_data["sector"] = sector
                        stock_scores.append(score_data)

                print(f"\n分析完成，共{len(stock_scores)}只股票，开始智能排序...")

        # 计算板块统计（识别龙头、板块强度、板块轮动）
        sector_stats, sector_strength, sector_rotation_scores = self.calculate_sector_stats(stock_scores)

        # 添加板块龙头、强度和轮动得分
        for stock in stock_scores:
            # 板块龙头加分
            leader_bonus = 8 if stock.get("is_leader", False) else 0

            # 板块强度联动加分
            strength_bonus = stock.get("strength_bonus", 0)

            # ========== 板块轮动得分（15分） ==========
            rotation_bonus = stock.get("sector_rotation_score", 0)

            # 更新得分
            total_bonus = leader_bonus + strength_bonus + rotation_bonus
            stock["score"] += total_bonus
            stock["score_details"]["板块龙头"] = leader_bonus
            stock["score_details"]["板块强度"] = strength_bonus
            stock["score_details"]["板块轮动"] = rotation_bonus

        # 按得分排序
        stock_scores.sort(key=lambda x: x["score"], reverse=True)

        # 取前30只
        top30 = stock_scores[:TARGET_STOCKS_COUNT]

        # ========== 确保必选股票在TOP30中 ==========
        required_stocks = []

        # 添加持仓股
        for name in HOLDINGS.keys():
            required_stocks.append(("持仓", name))

        # 添加候选股
        for name in CANDIDATE_POOL.keys():
            if name not in [s[1] for s in required_stocks]:
                required_stocks.append(("候选", name))

        # 检查必选股票是否都在TOP30中
        if required_stocks:
            top30_names = {s["name"] for s in top30}
            all_analyzed = {s["name"]: s for s in stock_scores}

            for stock_type, name in required_stocks:
                if name not in top30_names:
                    # 检查该股票是否在分析列表中
                    if name in all_analyzed:
                        required_stock = all_analyzed[name]
                        # 替换TOP30中分数最低的非必选股
                        non_required_stocks = [
                            s for s in top30
                            if s["name"] not in HOLDINGS and s["name"] not in CANDIDATE_POOL
                        ]
                        if non_required_stocks:
                            lowest_stock = min(non_required_stocks, key=lambda x: x["score"])
                            if required_stock["score"] > lowest_stock["score"]:
                                # 替换
                                top30[top30.index(lowest_stock)] = required_stock
                                print(f"[{stock_type}股] {name} 已加入TOP30（替换 {lowest_stock['name']}）")
                            else:
                                # 直接添加，可能超过30只
                                top30.append(required_stock)
                                print(f"[{stock_type}股] {name} 已加入TOP30（追加）")
                        else:
                            # 所有股票都是必选股，直接追加
                            top30.append(required_stock)
                            print(f"[{stock_type}股] {name} 已加入TOP30（追加）")
                        top30_names.add(name)
                    else:
                        print(f"[{stock_type}股] {name} 未在分析列表中，可能被过滤或无数据")

            # 按分数重新排序
            top30.sort(key=lambda x: x["score"], reverse=True)

        # 按板块分组
        sectors = {}
        for stock in top30:
            sector = stock.get("sector", "其他")
            if sector not in sectors:
                sectors[sector] = []
            sectors[sector].append(stock)

        print(f"\n选股完成! 共选出 {len(top30)} 只股票\n")

        # 保存板块轮动数据供报告使用
        self.sector_rotation_scores = sector_rotation_scores

        # 显示来源统计
        holding_count = sum(1 for s in top30 if s["name"] in HOLDINGS)
        candidate_count = sum(1 for s in top30 if s["name"] in CANDIDATE_POOL)
        recommended_count = len(top30) - holding_count - candidate_count
        print(f"来源: 持仓{holding_count}只 | 候选{candidate_count}只 | 推荐{recommended_count}只\n")

        # 保存到Redis
        self.save_to_redis(top30)

        return top30, sectors

    def save_to_redis(self, stocks):
        """保存选股结果到Redis"""
        try:
            stock_list = []
            for s in stocks:
                stock_list.append({
                    "name": s["name"],
                    "code": s["code"],
                    "sector": s["sector"],
                    "score": s["score"],
                    "price": s["price"],
                    "change_pct": s["change_pct"],
                })

            data_json = json.dumps(stock_list, ensure_ascii=False)
            # 保存24小时
            self.redis.setex("stock:selected:30", 86400, data_json)
            print(f"[Redis] 已保存{len(stock_list)}只股票到选股列表")
        except Exception as e:
            print(f"[Redis] 保存失败: {e}")

    def get_selected_stocks(self):
        """从Redis获取已选股票"""
        try:
            data = self.redis.get("stock:selected:30")
            if data:
                return json.loads(data)
        except:
            pass
        return None


# ==================== 主程序 ====================

if __name__ == "__main__":
    selector = SmartStockSelector()
    top30, sectors = selector.select_stocks()

    print("\n" + "=" * 60)
    print(" TOP30 股票名单（增强版 - 200分制） ".center(50))
    print("=" * 60)

    rank = 1
    for stock in top30:
        low_buy_tag = " [低吸]" if stock["is_low_buy"] else ""
        holding_tag = " [持仓]" if stock["name"] in HOLDINGS else ""
        leader_tag = " [龙头]" if stock.get("is_leader") else ""

        # 显示关键指标
        ma_tag = ""
        if stock["ma_align"] >= 8:
            ma_tag = " [多头]"

        obv_tag = ""
        if stock["obv_trend"] > 0:
            obv_tag = " [OBV↑]"

        rps_tag = ""
        if stock["rps"] > 20:
            rps_tag = f" [RPS:{stock['rps']:.0f}]"

        print(f"{rank:2d}. {stock['name']:8s} {stock.get('sector', '其他'):6s} "
              f"评分:{stock['score']:3d} 价格:{stock['price']:7.2f} "
              f"涨跌:{stock['change_pct']:+6.2f}% "
              f"位置:{stock['position_pct']:3.0f}% "
              f"RSI:{stock['rsi']:5.1f}"
              f"{low_buy_tag}{holding_tag}{leader_tag}{ma_tag}{obv_tag}{rps_tag}")
        rank += 1

    print("\n" + "=" * 60)
    print(" 按板块分布 ".center(50))
    print("=" * 60)

    for sector, stocks in sectors.items():
        print(f"\n【{sector}】{len(stocks)}只:")
        for s in stocks:
            leader_mark = " ★" if s.get("is_leader") else ""
            print(f"  - {s['name']} 评分:{s['score']}{leader_mark}")

    # ========== 板块轮动报告 ==========
    print("\n" + "=" * 60)
    print(" 板块轮动分析 ".center(50))
    print("=" * 60)

    # 按轮动得分排序
    sorted_rotation = sorted(
        selector.sector_rotation_scores.items(),
        key=lambda x: x[1]["rotation_score"],
        reverse=True
    )

    print("\n【强势板块】（增持建议）")
    print("-" * 60)
    strong_sectors = [s for s in sorted_rotation if s[1]["rotation_score"] >= 10]
    for sector, data in strong_sectors[:5]:
        print(f"\n{sector} (总评分:{data['rotation_score']}/15)")
        print(f"  动量:{data['momentum_score']}/5 | RSI:{data['rsi_score']}/5 | 趋势:{data['trend_score']}/5")
        print(f"  今日涨跌:{data['avg_change']:+.2f}% | 20日动量:{data['avg_momentum']:+.2f}%")
        print(f"  板块RSI:{data['avg_rsi']:.1f} | 上涨占比:{data['strength_pct']:.0f}% ({data['up_count']}/{data['total_count']})")

    if not strong_sectors:
        print("  暂无特别强势板块")

    print("\n【弱势板块】（减持建议）")
    print("-" * 60)
    weak_sectors = [s for s in sorted_rotation if s[1]["rotation_score"] <= 7]
    for sector, data in weak_sectors[:3]:
        print(f"\n{sector} (总评分:{data['rotation_score']}/15)")
        print(f"  动量:{data['momentum_score']}/5 | RSI:{data['rsi_score']}/5 | 趋势:{data['trend_score']}/5")
        print(f"  今日涨跌:{data['avg_change']:+.2f}% | 20日动量:{data['avg_momentum']:+.2f}%")
        print(f"  板块RSI:{data['avg_rsi']:.1f} | 上涨占比:{data['strength_pct']:.0f}% ({data['up_count']}/{data['total_count']})")

    if not weak_sectors:
        print("  暂无特别弱势板块")

    # 板块轮动策略建议
    print("\n【轮动策略建议】")
    print("-" * 60)
    if strong_sectors:
        top_sector = strong_sectors[0]
        print(f"重点关注：{top_sector[0]}")
        print(f"  - 得分最高（{top_sector[1]['rotation_score']}/15）")
        print(f"  - 20日动量{top_sector[1]['avg_momentum']:+.2f}%")
        print(f"  - 上涨占比{top_sector[1]['strength_pct']:.0f}%")

    if weak_sectors:
        weak_sector = weak_sectors[-1]
        print(f"\n注意规避：{weak_sector[0]}")
        print(f"  - 得分最低（{weak_sector[1]['rotation_score']}/15）")
        print(f"  - 20日动量{weak_sector[1]['avg_momentum']:+.2f}%")
        print(f"  - 上涨占比仅{weak_sector[1]['strength_pct']:.0f}%")

    print("\n" + "=" * 60)
    print(" 得分明细（TOP 5） ".center(50))
    print("=" * 60)

    for i, stock in enumerate(top30[:5], 1):
        print(f"\n{i}. {stock['name']} - 总分: {stock['score']}")
        for factor, score in stock["score_details"].items():
            if score > 0:
                print(f"   + {factor}: {score}")
            elif score < 0:
                print(f"   - {factor}: {score}")

    print("\n" + "=" * 60)
    print(" 因子说明 ".center(50))
    print("=" * 60)
    print("""
【原有因子】
- 低吸位置(25): 价格位置、RSI、KDJ综合判断
- 技术面(18): MACD、KDJ金叉、超买超卖
- 资金流向(12): 量比、资金流入比例
- 涨跌幅(12): 温和涨跌优先
- 波动率(8): 适度振幅最佳
- 持仓加成(10): 持仓股加分

【新增因子】
- 均线系统(15): 多头排列、均线支撑
- 布林带(12): 下轨支撑、收口突破
- OBV能量潮(8): 资金趋势确认
- 连续涨跌(7): 连涨2-4天最佳
- 相对强度RPS(10): 强于大盘表现
- 换手率(8): 适度活跃(3-8%)
- 板块龙头(8): 板块内排名前3
- 板块强度(8): 强势板块联动
- 板块轮动(15): 板块动量、RSI、趋势强度

总分: 100(基础) + 190(因子) = 290分(实际最高约215分)
    """)
    print("=" * 60)
