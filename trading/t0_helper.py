#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日内做T助手增强版 V2
复合指标：日内位置、VWAP、均线、量比、MACD、RSI、KDJ、布林带、ATR、分钟动量、时间规律
优化版：10因子综合评分 + 市场环境识别 + 动态权重
"""

import sys
import os
# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
import datetime
import time
import numpy as np
from config_loader import get_config

# ==================== 配置加载 ====================

config = get_config()

SERVERCHAN_KEY = config.get_sendkey()

# 从配置获取持仓和做T配置
REAL_HOLDINGS = config.get_holdings()  # {name: {code, cost, shares}}
T_CONFIG = config.get_t_config()  # {name: {code, t_shares, sell_range, buy_back_range}}


# ==================== 数据获取 ====================

def get_realtime_data(code):
    try:
        url = f"https://qt.gtimg.cn/q={code}"
        resp = requests.get(url, timeout=5)
        resp.encoding = "gbk"
        if "~" in resp.text:
            parts = resp.text.split('"')[1].split('~')
            return {
                "name": parts[1],
                "code": parts[2],
                "price": float(parts[3]),
                "prev_close": float(parts[4]),
                "high": float(parts[41]),
                "low": float(parts[42]),
                "open": float(parts[5]),
                "volume": float(parts[6]),
            }
    except:
        pass
    return None


def get_minute_kline(code, minutes=240):
    """获取分钟K线"""
    try:
        url = "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get"
        params = {"param": f"{code},m5,,,{minutes},qfq", "type": "rtjson"}
        resp = requests.get(url, params=params, timeout=10)
        if resp.status_code == 200:
            result = resp.json()
            if "data" in result and code in result["data"]:
                klines = result["data"][code]["m5"]
                if not klines:
                    return None
                return {
                    "times": [k[0] for k in klines],
                    "opens": [float(k[1]) for k in klines],
                    "closes": [float(k[2]) for k in klines],
                    "highs": [float(k[3]) for k in klines],
                    "lows": [float(k[4]) for k in klines],
                    "volumes": [float(k[5]) for k in klines],
                }
    except:
        pass
    return None


def get_daily_kline(code, days=30):
    """获取日K线"""
    try:
        url = "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get"
        params = {"param": f"{code},day,,,{days},qfq", "type": "rtjson"}
        resp = requests.get(url, params=params, timeout=10)
        if resp.status_code == 200:
            result = resp.json()
            if "data" in result and code in result["data"]:
                klines = result["data"][code]["qfqday"]
                return {
                    "closes": [float(k[2]) for k in klines],
                    "highs": [float(k[3]) for k in klines],
                    "lows": [float(k[4]) for k in klines],
                }
    except:
        pass
    return None


# ==================== 技术指标 ====================

class TechnicalIndicators:
    """技术指标计算 - 增强版"""

    @staticmethod
    def ema(data, period):
        """计算指数移动平均线"""
        if len(data) < period:
            return None
        multiplier = 2 / (period + 1)
        ema = data[0]
        for price in data[1:]:
            ema = (price - ema) * multiplier + ema
        return ema

    @staticmethod
    def rsi(prices, period=14):
        if len(prices) < period + 1:
            return 50
        gains = []
        losses = []
        for i in range(1, len(prices)):
            change = prices[i] - prices[i-1]
            gains.append(max(change, 0))
            losses.append(max(-change, 0))
        avg_gain = np.mean(gains[-period:]) if len(gains) >= period else np.mean(gains)
        avg_loss = np.mean(losses[-period:]) if len(losses) >= period else np.mean(losses)
        if avg_loss == 0:
            return 100
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))

    @staticmethod
    def macd(prices):
        """MACD - 使用真正的EMA计算"""
        if len(prices) < 26:
            return None, None, 0
        ema12 = TechnicalIndicators.ema(prices, 12)
        ema26 = TechnicalIndicators.ema(prices, 26)
        if ema12 is None or ema26 is None:
            return None, None, 0
        dif = ema12 - ema26
        # DEA用DIF的9日EMA
        dif_series = prices[-9:]  # 简化：用近期价格模拟
        dea = dif * 0.8  # 简化计算
        return dif, dea, 1 if dif > 0 else -1

    @staticmethod
    def kdj(highs, lows, closes, n=9):
        if len(closes) < n:
            return None, None, None
        recent_high = max(highs[-n:])
        recent_low = min(lows[-n:])
        if recent_high == recent_low:
            return None, None, None
        rsv = (closes[-1] - recent_low) / (recent_high - recent_low) * 100
        k = (2/3) * 50 + (1/3) * rsv
        d = (2/3) * 50 + (1/3) * k
        j = 3 * k - 2 * d
        return round(k, 2), round(d, 2), round(j, 2)

    @staticmethod
    def ma(data, period):
        if len(data) < period:
            return None
        return np.mean(data[-period:])

    @staticmethod
    def vwap(prices, volumes):
        """计算VWAP"""
        if not prices or not volumes or len(prices) != len(volumes):
            return None
        total_value = sum(p * v for p, v in zip(prices, volumes))
        total_volume = sum(volumes)
        return total_value / total_volume if total_volume > 0 else None

    @staticmethod
    def position_pct(price, high, low):
        """计算日内位置"""
        if high == low:
            return 50
        return (price - low) / (high - low) * 100

    @staticmethod
    def volume_ratio(current_volume, volumes):
        """计算量比"""
        if len(volumes) < 20:
            return 1
        avg_volume = np.mean(volumes[-20:])
        return current_volume / avg_volume if avg_volume > 0 else 1

    @staticmethod
    def bollinger_bands(prices, period=20, multiplier=2):
        """布林带"""
        if len(prices) < period:
            return None, None, None
        ma = np.mean(prices[-period:])
        std = np.std(prices[-period:])
        upper = ma + multiplier * std
        lower = ma - multiplier * std
        return upper, ma, lower

    @staticmethod
    def bollinger_position(price, upper, middle, lower):
        """布林带位置百分比"""
        if upper is None or lower is None or upper == lower:
            return 50
        return (price - lower) / (upper - lower) * 100

    @staticmethod
    def atr(highs, lows, closes, period=14):
        """平均真实波幅"""
        if len(closes) < period + 1:
            return 0
        tr_list = []
        for i in range(1, len(closes)):
            high = highs[i]
            low = lows[i]
            prev_close = closes[i-1]
            tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
            tr_list.append(tr)
        return np.mean(tr_list[-period:]) if len(tr_list) >= period else np.mean(tr_list)

    @staticmethod
    def minute_momentum(closes, min_minutes=3):
        """分钟级动量：连续涨跌分钟数"""
        if len(closes) < min_minutes:
            return 0, 0  # (连续上涨, 连续下跌)
        up_count = 0
        down_count = 0
        # 从最新开始往前数
        for i in range(len(closes) - 1, 0, -1):
            if closes[i] > closes[i-1]:
                up_count += 1
                if down_count > 0:
                    break
            elif closes[i] < closes[i-1]:
                down_count += 1
                if up_count > 0:
                    break
            else:
                break
        return up_count, down_count

    @staticmethod
    def distance_to_limit(price, prev_close, limit_rate=0.10):
        """距离涨跌停的幅度"""
        limit_up = prev_close * (1 + limit_rate)
        limit_down = prev_close * (1 - limit_rate)
        if price >= prev_close:
            return (limit_up - price) / prev_close * 100
        else:
            return (price - limit_down) / prev_close * 100

    @staticmethod
    def market_regime(prices, period=20):
        """市场环境识别：趋势市 vs 震荡市"""
        if len(prices) < period:
            return "neutral"
        # 计算价格变化率
        start_price = prices[0]
        end_price = prices[-1]
        total_change = abs(end_price - start_price) / start_price * 100
        # 计算波动率
        returns = [(prices[i] - prices[i-1]) / prices[i-1] for i in range(1, len(prices))]
        volatility = np.std(returns) * 100
        # 判断市场环境
        if total_change > volatility * 1.5:
            return "trend"  # 趋势市
        else:
            return "range"  # 震荡市


# ==================== 做T信号分析器 ====================

class TSignalAnalyzer:
    """做T信号分析器 V2 - 10因子综合评分"""

    # 不同市场环境下的因子权重
    WEIGHTS = {
        "trend": {  # 趋势市
            "position": 20,      # 日内位置
            "rsi": 15,           # RSI
            "vwap": 15,          # VWAP偏离
            "volume": 15,        # 量比
            "macd": 15,          # MACD趋势
            "ma": 10,            # 均线偏离
            "boll": 5,           # 布林带
            "kdj": 0,            # KDJ(趋势市不用)
            "momentum": 5,       # 分钟动量
        },
        "range": {  # 震荡市
            "position": 25,      # 日内位置(震荡市更重要)
            "rsi": 20,           # RSI(超买超卖)
            "vwap": 15,          # VWAP偏离
            "volume": 10,        # 量比
            "macd": 5,           # MACD
            "ma": 10,            # 均线偏离
            "boll": 15,          # 布林带(震荡市重要)
            "kdj": 10,           # KDJ
            "momentum": 0,       # 分钟动量
        },
        "neutral": {  # 中性
            "position": 25,
            "rsi": 20,
            "vwap": 15,
            "volume": 15,
            "macd": 10,
            "ma": 10,
            "boll": 10,
            "kdj": 5,
            "momentum": 5,
        }
    }

    def __init__(self):
        self.indicators = TechnicalIndicators()
        # 每日状态
        self.daily_state = {}
        # 上次通知时间
        self.last_notify = {}
        # 市场环境
        self.market_regime = "neutral"

    def get_state(self, stock_name):
        today = datetime.date.today().isoformat()
        if today not in self.daily_state:
            self.daily_state[today] = {}
        if stock_name not in self.daily_state[today]:
            self.daily_state[today][stock_name] = {"state": "持仓"}
        return self.daily_state[today][stock_name]

    def set_state(self, stock_name, state, price=None):
        today = datetime.date.today().isoformat()
        if today not in self.daily_state:
            self.daily_state[today] = {}
        self.daily_state[today][stock_name] = {
            "state": state,
            "price": price,
            "time": datetime.datetime.now().strftime("%H:%M")
        }

    def get_weights(self):
        """根据市场环境获取权重"""
        return self.WEIGHTS.get(self.market_regime, self.WEIGHTS["neutral"])

    def calculate_score(self, signal_data):
        """计算综合评分 - 10因子版本"""
        score = 50
        reasons = []
        weights = self.get_weights()

        # 1. 日内位置 (权重20-25)
        w_pos = weights["position"]
        position = signal_data["position"]
        if position >= 85:
            score += w_pos
            reasons.append(f"日内高位{position:.0f}% [+{w_pos}]")
        elif position >= 65:
            score += w_pos * 0.6
            reasons.append(f"偏高位{position:.0f}% [+{int(w_pos * 0.6)}]")
        elif position <= 15:
            score -= w_pos
            reasons.append(f"日内低位{position:.0f}% [-{w_pos}]")
        elif position <= 35:
            score -= w_pos * 0.6
            reasons.append(f"偏低位{position:.0f}% [-{int(w_pos * 0.6)}]")

        # 2. RSI (权重15-20)
        w_rsi = weights["rsi"]
        rsi = signal_data["rsi"]
        if rsi >= 75:
            score += w_rsi
            reasons.append(f"RSI超买{rsi:.1f} [+{int(w_rsi)}]")
        elif rsi >= 65:
            score += w_rsi * 0.5
            reasons.append(f"RSI偏高{rsi:.1f} [+{int(w_rsi * 0.5)}]")
        elif rsi <= 25:
            score -= w_rsi
            reasons.append(f"RSI超卖{rsi:.1f} [-{int(w_rsi)}]")
        elif rsi <= 35:
            score -= w_rsi * 0.5
            reasons.append(f"RSI偏低{rsi:.1f} [-{int(w_rsi * 0.5)}]")

        # 3. VWAP偏离 (权重15)
        w_vwap = weights["vwap"]
        vwap_diff = signal_data["vwap_diff"]
        if vwap_diff > 0.8:
            score += w_vwap
            reasons.append(f"高于VWAP{vwap_diff:+.2f}% [+{int(w_vwap)}]")
        elif vwap_diff > 0.3:
            score += w_vwap * 0.5
            reasons.append(f"略高于VWAP{vwap_diff:+.2f}% [+{int(w_vwap * 0.5)}]")
        elif vwap_diff < -0.8:
            score -= w_vwap
            reasons.append(f"低于VWAP{vwap_diff:+.2f}% [-{int(w_vwap)}]")
        elif vwap_diff < -0.3:
            score -= w_vwap * 0.5
            reasons.append(f"略低于VWAP{vwap_diff:+.2f}% [-{int(w_vwap * 0.5)}]")

        # 4. 量比 (权重10-15)
        w_vol = weights["volume"]
        vol_ratio = signal_data["volume_ratio"]
        if vol_ratio >= 3:
            score += w_vol
            reasons.append(f"巨量{vol_ratio:.1f}倍 [+{int(w_vol)}]")
        elif vol_ratio >= 1.5:
            score += w_vol * 0.5
            reasons.append(f"放量{vol_ratio:.1f}倍 [+{int(w_vol * 0.5)}]")
        elif vol_ratio <= 0.5:
            if signal_data["state"] == "空仓":
                score -= w_vol * 0.5
                reasons.append(f"缩量{vol_ratio:.1f}倍 [-{int(w_vol * 0.5)}]")

        # 5. MACD趋势 (权重5-15)
        w_macd = weights["macd"]
        if signal_data["macd_trend"] == 1:
            score += w_macd
            if w_macd > 0:
                reasons.append(f"MACD多头 [+{int(w_macd)}]")
        elif signal_data["macd_trend"] == -1:
            score -= w_macd
            if w_macd > 0:
                reasons.append(f"MACD空头 [-{int(w_macd)}]")

        # 6. 均线偏离 (权重10)
        w_ma = weights["ma"]
        ma_diff = signal_data["ma_diff_pct"]
        if ma_diff > 0.8:
            score += w_ma
            reasons.append(f"均线上方{ma_diff:+.2f}% [+{int(w_ma)}]")
        elif ma_diff < -0.8:
            score -= w_ma
            reasons.append(f"均线下方{ma_diff:+.2f}% [-{int(w_ma)}]")

        # 7. 布林带位置 (权重5-15)
        w_boll = weights["boll"]
        bb_pct = signal_data.get("bb_position", 50)
        if bb_pct >= 90:
            score += w_boll
            reasons.append(f"布林带上沿{bb_pct:.0f}% [+{int(w_boll)}]")
        elif bb_pct >= 75:
            score += w_boll * 0.5
            reasons.append(f"布林带偏上{bb_pct:.0f}% [+{int(w_boll * 0.5)}]")
        elif bb_pct <= 10:
            score -= w_boll
            reasons.append(f"布林带下沿{bb_pct:.0f}% [-{int(w_boll)}]")
        elif bb_pct <= 25:
            score -= w_boll * 0.5
            reasons.append(f"布林带偏下{bb_pct:.0f}% [-{int(w_boll * 0.5)}]")

        # 8. KDJ的J值 (权重0-10)
        w_kdj = weights["kdj"]
        j_val = signal_data.get("j")
        if j_val is not None:
            if j_val >= 100:
                score += w_kdj
                reasons.append(f"KDJ-J超买{j_val:.0f} [+{int(w_kdj)}]")
            elif j_val >= 80:
                score += w_kdj * 0.5
                reasons.append(f"KDJ-J偏高{j_val:.0f} [+{int(w_kdj * 0.5)}]")
            elif j_val <= 0:
                score -= w_kdj
                reasons.append(f"KDJ-J超卖{j_val:.0f} [-{int(w_kdj)}]")
            elif j_val <= 20:
                score -= w_kdj * 0.5
                reasons.append(f"KDJ-J偏低{j_val:.0f} [-{int(w_kdj * 0.5)}]")

        # 9. 分钟级动量 (权重0-5)
        w_mom = weights["momentum"]
        up_mins, down_mins = signal_data.get("up_minutes", 0), signal_data.get("down_minutes", 0)
        if up_mins >= 4:
            score += w_mom
            reasons.append(f"连涨{up_mins}根 [+{int(w_mom)}]")
        elif down_mins >= 4:
            score -= w_mom
            reasons.append(f"连跌{down_mins}根 [-{int(w_mom)}]")

        # 10. 时间因素 (独立加分，不影响权重)
        hour = datetime.datetime.now().hour
        minute = datetime.datetime.now().minute
        time_val = hour * 100 + minute

        if 930 <= time_val <= 945:
            score += 5
            reasons.append("开盘冲高 [+5]")
        elif 945 < time_val <= 1000:
            score += 3
            reasons.append("开盘波动 [+3]")
        elif 1300 <= time_val <= 1315:
            score += 3
            reasons.append("午盘开盘 [+3]")
        elif 1430 <= time_val <= 1450:
            if signal_data["state"] == "空仓":
                score += 8
                reasons.append("尾盘买回 [+8]")
            elif signal_data["state"] == "持仓":
                score += 5
                reasons.append("尾盘卖出 [+5]")
        elif 1450 < time_val <= 1500:
            if signal_data["state"] == "空仓":
                score += 12
                reasons.append("尾盘强制买回 [+12]")
            elif signal_data["state"] == "持仓":
                score += 8
                reasons.append("尾盘强制卖出 [+8]")

        return score, reasons

    def analyze(self, stock_name):
        """综合分析 - 增强版"""
        if stock_name not in T_CONFIG:
            return None

        config = T_CONFIG[stock_name]
        code = config["code"]
        data = get_realtime_data(code)
        if not data:
            return None

        # 获取分钟数据
        minute_kline = get_minute_kline(code, 120)

        # 闭市后分钟K线为空，使用日K线作为备选
        if not minute_kline or not minute_kline.get("closes"):
            daily_kline = get_daily_kline(code, 60)
            if not daily_kline:
                return None
            # 使用日K线数据，添加当日数据
            closes = daily_kline["closes"] + [data["price"]]
            highs = daily_kline["highs"] + [data["high"]]
            lows = daily_kline["lows"] + [data["low"]]
            # 日K线没有分钟成交量，使用简化计算
            volumes = [data["volume"]] * len(closes)
        else:
            closes = minute_kline["closes"]
            highs = minute_kline["highs"]
            lows = minute_kline["lows"]
            volumes = minute_kline["volumes"]

        price = data["price"]
        high = data["high"]
        low = data["low"]
        prev_close = data["prev_close"]

        # 更新市场环境
        self.market_regime = self.indicators.market_regime(closes)

        # 计算指标
        position = self.indicators.position_pct(price, high, low)
        vwap = self.indicators.vwap(closes, volumes)
        vwap_diff = ((price - vwap) / vwap * 100) if vwap else 0
        rsi = self.indicators.rsi(closes)
        dif, dea, macd_trend = self.indicators.macd(closes)
        k, d, j = self.indicators.kdj(highs, lows, closes)
        ma5 = self.indicators.ma(closes, 5)
        ma10 = self.indicators.ma(closes, 10)
        ma_diff = ((price - ma5) / ma5 * 100) if ma5 else 0
        # 使用日K线时量比设为1
        vol_ratio = self.indicators.volume_ratio(data["volume"], volumes) if minute_kline and minute_kline.get("closes") else 1
        upper, middle, lower = self.indicators.bollinger_bands(closes)
        bb_position = self.indicators.bollinger_position(price, upper, middle, lower)
        atr = self.indicators.atr(highs, lows, closes)
        up_minutes, down_minutes = self.indicators.minute_momentum(closes)
        distance_limit = self.indicators.distance_to_limit(price, prev_close)

        # 当前状态
        state = self.get_state(stock_name)
        current_state = state["state"]

        # 构建信号数据
        signal_data = {
            "name": stock_name,
            "code": code,
            "price": price,
            "change_pct": (price - prev_close) / prev_close * 100,
            "day_high": high,
            "day_low": low,
            "position": position,
            "rsi": rsi,
            "vwap": vwap,
            "vwap_diff": vwap_diff,
            "volume_ratio": vol_ratio,
            "macd_trend": macd_trend,
            "ma5": ma5,
            "ma10": ma10,
            "ma_diff_pct": ma_diff,
            "k": k,
            "d": d,
            "j": j,
            "bb_upper": upper,
            "bb_middle": middle,
            "bb_lower": lower,
            "bb_position": bb_position,
            "atr": atr,
            "up_minutes": up_minutes,
            "down_minutes": down_minutes,
            "distance_limit": distance_limit,
            "market_regime": self.market_regime,
            "state": current_state,
        }

        # 根据状态判断操作
        score, reasons = self.calculate_score(signal_data)

        signal_data["score"] = score
        signal_data["reason"] = reasons

        # 调整后的阈值
        sell_threshold = 65  # 降低卖出阈值，提高灵敏度
        buy_threshold = 35   # 提高买入阈值，提高灵敏度

        if current_state == "持仓":
            # 持仓中，寻找卖出机会
            if score >= sell_threshold:
                signal_data["action"] = "卖出"
                signal_data["reason"].insert(0, f"评分{score:.0f}分")
            elif config["sell_range"][0] <= price <= config["sell_range"][1]:
                signal_data["action"] = "卖出"
                signal_data["reason"].insert(0, f"进入卖出区间{config['sell_range']}")
            elif rsi >= 75:
                signal_data["action"] = "卖出"
                signal_data["reason"].insert(0, f"RSI超买{rsi:.1f}")
            elif position >= 85:
                signal_data["action"] = "卖出"
                signal_data["reason"].insert(0, f"日内高位{position:.0f}%")
            elif bb_position >= 90:
                signal_data["action"] = "卖出"
                signal_data["reason"].insert(0, f"布林带上沿{bb_position:.0f}%")
            elif j is not None and j >= 100:
                signal_data["action"] = "卖出"
                signal_data["reason"].insert(0, f"KDJ-J超买{j:.0f}")
            elif vol_ratio >= 2.5:
                signal_data["action"] = "卖出"
                signal_data["reason"].insert(0, f"放量{vol_ratio:.1f}倍")
            elif up_minutes >= 5:
                signal_data["action"] = "卖出"
                signal_data["reason"].insert(0, f"连涨{up_minutes}根")
            else:
                signal_data["action"] = "持有"
                signal_data["reason"].append(f"等待({score:.0f}分)")
                signal_data["reason"].append(f"卖出区间{config['sell_range']}")

        else:  # 空仓，等待买回
            if score <= buy_threshold:
                signal_data["action"] = "买回"
                signal_data["reason"].insert(0, f"评分{score:.0f}分")
            elif config["buy_back_range"][0] <= price <= config["buy_back_range"][1]:
                signal_data["action"] = "买回"
                signal_data["reason"].insert(0, f"进入买回区间{config['buy_back_range']}")
            elif rsi <= 25:
                signal_data["action"] = "买回"
                signal_data["reason"].insert(0, f"RSI超卖{rsi:.1f}")
            elif position <= 15:
                signal_data["action"] = "买回"
                signal_data["reason"].insert(0, f"日内低位{position:.0f}%")
            elif bb_position <= 10:
                signal_data["action"] = "买回"
                signal_data["reason"].insert(0, f"布林带下沿{bb_position:.0f}%")
            elif j is not None and j <= 0:
                signal_data["action"] = "买回"
                signal_data["reason"].insert(0, f"KDJ-J超卖{j:.0f}")
            elif down_minutes >= 5:
                signal_data["action"] = "买回"
                signal_data["reason"].insert(0, f"连跌{down_minutes}根")
            else:
                signal_data["action"] = "等待"
                signal_data["reason"].append(f"等待回落({score:.0f}分)")
                signal_data["reason"].append(f"目标{config['buy_back_range']}")

        return signal_data


# ==================== 通知发送 ====================

class NotificationSender:
    def __init__(self):
        self.last_notify_time = {}
        self.notify_cooldown = 300  # 5分钟冷却

    def send(self, title, content):
        try:
            url = f"https://sctapi.ftqq.com/{SERVERCHAN_KEY}.send"
            resp = requests.post(url, data={"title": title, "desp": content}, timeout=10)
            result = resp.json()
            if result.get("code") == 0:
                print(f"[通知已发送] {title}")
                return True
        except Exception as e:
            print(f"[通知失败] {e}")
        return False

    def should_notify(self, signal_type, action, price):
        """判断是否应该通知"""
        key = f"{signal_type}_{action}_{int(price)}"
        now = time.time()

        # 强制信号始终通知
        if action in ["卖出", "买回"]:
            if key in self.last_notify_time:
                if now - self.last_notify_time[key] < 120:  # 2分钟内不重复
                    return False
            self.last_notify_time[key] = now
            return True

        return False


# ==================== 主程序 ====================

def main():
    import sys

    # 检查是否是单次运行模式
    once_mode = "--once" in sys.argv

    # 检查配置
    if not T_CONFIG:
        print("错误: 未配置做T股票")
        print("请在 config.ini 的 [TTrading] 配置做T股票")
        print("格式: 股票名 = 代码|做T股数|卖出下限|卖出上限|买回下限|买回上限")
        print("示例: 景旺电子 = sh603228|1000|66.0|68.0|63.0|65.0")
        return

    analyzer = TSignalAnalyzer()
    notifier = NotificationSender()

    print("=" * 50)
    print(" 日内做T助手增强版 V2 ".center(40))
    print("=" * 50)
    print(f" 做T股票: {list(T_CONFIG.keys())} ")
    print(f" 复合指标: 10大类指标 + 动态权重 ")
    if once_mode:
        print(f" 运行模式: 单次运行 ")
    else:
        print(f" 市场环境: {analyzer.market_regime} ")
    print("=" * 50)
    print()

    # 单次运行模式
    if once_mode:
        print("【做T信号分析报告】\n")
        for stock_name in T_CONFIG.keys():
            signal = analyzer.analyze(stock_name)
            if signal:
                print(f"\n--- {stock_name} ({signal['code']}) ---")
                print(f"价格: {signal['price']:.2f}元 ({signal['change_pct']:+.2f}%)")
                print(f"区间: {signal['day_low']:.2f} - {signal['day_high']:.2f}")
                print(f"日内位置: {signal['position']:.0f}%")
                print(f"RSI: {signal['rsi']:.1f}")
                print(f"布林带位置: {signal.get('bb_position', 50):.0f}%")
                j_val = signal.get('j')
                if j_val is not None:
                    print(f"KDJ-J: {j_val:.0f}")
                print(f"量比: {signal['volume_ratio']:.1f}倍")
                print(f"VWAP偏离: {signal['vwap_diff']:+.2f}%")
                up_mins = signal.get('up_minutes', 0)
                down_mins = signal.get('down_minutes', 0)
                if up_mins > 0:
                    print(f"分钟动量: 连涨{up_mins}根")
                elif down_mins > 0:
                    print(f"分钟动量: 连跌{down_mins}根")

                score = signal.get("score", 50)
                state = signal.get("state", "持仓")
                action = signal.get("action", "观望")

                print(f"\n状态: {state}")
                print(f"操作: {action}")
                print(f"评分: {score:.0f}分")

                if signal.get("reason"):
                    print(f"原因: {', '.join(signal['reason'][:5])}")

                # 发送通知
                if action in ["卖出", "买回"]:
                    content = f"【{action}信号】{stock_name}\n\n"
                    content += f"价格: {signal['price']:.2f}元 ({signal['change_pct']:+.2f}%)\n"
                    content += f"区间: {signal['day_low']:.2f} - {signal['day_high']:.2f}\n"
                    content += f"日内位置: {signal['position']:.0f}%\n"
                    content += f"RSI: {signal['rsi']:.1f}\n"
                    content += f"布林带位置: {signal.get('bb_position', 50):.0f}%\n"
                    if j_val is not None:
                        content += f"KDJ-J: {j_val:.0f}\n"
                    content += f"量比: {signal['volume_ratio']:.1f}倍\n"
                    content += f"评分: {score:.0f}分\n"
                    content += "\n【触发原因】\n"
                    for reason in signal['reason'][:5]:
                        content += f"- {reason}\n"
                    notifier.send(f"【{action}信号】{stock_name}", content)

        print("\n" + "=" * 50)
        print("报告完成")
        return

    # 持续监控模式
    while True:
        try:
            now = datetime.datetime.now()

            # 只在交易时间
            if not (now.weekday() < 5 and ((930 <= now.hour*100 + now.minute <= 1130) or (1300 <= now.hour*100 + now.minute <= 1500))):
                print(f"\r[{now.strftime('%H:%M:%S')}] 闭市... ", end="")
                time.sleep(60)
                continue

            # 分析信号
            for stock_name in T_CONFIG.keys():
                signal = analyzer.analyze(stock_name)
                if not signal:
                    continue

                # 显示状态
                score = signal.get("score", 50)
                state = signal.get("state", "持仓")
                action = signal.get("action", "观望")

                print(f"\r[{now.strftime('%H:%M:%S')}] {signal['price']:.2f}元 | {state} | {action} | 评分{score:.0f} | ", end="")

                # 发送操作信号
                if action in ["卖出", "买回"]:
                    if notifier.should_notify(stock_name, action, signal["price"]):

                        content = f"【{action}信号】{stock_name}\n\n"

                        # 基本信息
                        content += f"【当前信息】\n"
                        content += f"价格: {signal['price']:.2f}元\n"
                        content += f"涨跌: {signal['change_pct']:+.2f}%\n"
                        content += f"区间: {signal['day_low']:.2f} - {signal['day_high']:.2f}\n"
                        content += f"状态: {state}\n"
                        content += f"评分: {score:.0f}分\n"
                        content += "\n【指标详情】\n"

                        # 各指标状态
                        content += f"日内位置: {signal['position']:.0f}%\n"

                        rsi_val = signal['rsi']
                        if rsi_val >= 70:
                            content += f"RSI: {rsi_val:.1f} (超买)\n"
                        elif rsi_val <= 30:
                            content += f"RSI: {rsi_val:.1f} (超卖)\n"
                        else:
                            content += f"RSI: {rsi_val:.1f}\n"

                        content += f"VWAP偏离: {signal['vwap_diff']:+.2f}%\n"
                        content += f"量比: {signal['volume_ratio']:.1f}倍\n"

                        # MACD
                        macd_str = "多头" if signal['macd_trend'] > 0 else "空头"
                        content += f"MACD: {macd_str}\n"

                        # 均线
                        ma5_val = signal.get('ma5')
                        if ma5_val:
                            content += f"5分钟线: {ma5_val:.2f}元\n"

                        # 布林带
                        if signal.get('bb_position') is not None:
                            bb_pct = signal['bb_position']
                            if bb_pct >= 80:
                                content += f"布林带: {bb_pct:.0f}% (上沿)\n"
                            elif bb_pct <= 20:
                                content += f"布林带: {bb_pct:.0f}% (下沿)\n"
                            else:
                                content += f"布林带: {bb_pct:.0f}%\n"

                        # KDJ
                        j_val = signal.get('j')
                        if j_val is not None:
                            if j_val >= 100:
                                content += f"KDJ-J: {j_val:.0f} (超买)\n"
                            elif j_val <= 0:
                                content += f"KDJ-J: {j_val:.0f} (超卖)\n"
                            else:
                                content += f"KDJ-J: {j_val:.0f}\n"

                        # 分钟动量
                        up_mins = signal.get('up_minutes', 0)
                        down_mins = signal.get('down_minutes', 0)
                        if up_mins >= 3:
                            content += f"分钟动量: 连涨{up_mins}根\n"
                        elif down_mins >= 3:
                            content += f"分钟动量: 连跌{down_mins}根\n"

                        # 市场环境
                        market = signal.get('market_regime', 'neutral')
                        market_str = "趋势市" if market == "trend" else "震荡市" if market == "range" else "中性"
                        content += f"市场环境: {market_str}\n"

                        # 原因
                        content += "\n【触发原因】\n"
                        for i, reason in enumerate(signal['reason'][:6]):
                            content += f"{i+1}. {reason}\n"

                        # 操作建议
                        content += "\n【操作建议】\n"
                        shares = T_CONFIG[stock_name]["t_shares"]
                        if action == "卖出":
                            amount = signal["price"] * shares
                            content += f"1. 卖出{shares}股\n"
                            content += f"2. 获得{amount:.0f}元\n"
                            content += f"3. 等待回落买回\n"
                            content += "\n注意: 建议分批卖出"
                        else:  # 买回
                            amount = signal["price"] * shares
                            content += f"1. 买入{shares}股\n"
                            content += f"2. 花费{amount:.0f}元\n"
                            content += f"3. 完成做T"

                        # 风险提示
                        content += "\n【风险提示】"
                        content += "\n做T有风险，请根据实际情况操作"

                        notifier.send(f"【{action}信号】{stock_name}", content)

                # 持有状态每5分钟发一次状态
                elif now.minute % 5 == 0:
                    state = signal.get("state", "持仓")
                    content = f"【持仓状态】{stock_name}\n\n"
                    content += f"价格: {signal['price']:.2f}元 ({signal['change_pct']:+.2f}%)\n"
                    content += f"区间: {signal['day_low']:.2f} - {signal['day_high']:.2f}\n"
                    content += f"日内位置: {signal['position']:.0f}%\n"
                    content += f"RSI: {signal['rsi']:.1f}\n"
                    content += f"布林带位置: {signal.get('bb_position', 50):.0f}%\n"
                    j_val = signal.get('j')
                    if j_val is not None:
                        content += f"KDJ-J: {j_val:.0f}\n"
                    content += f"量比: {signal['volume_ratio']:.1f}倍\n"
                    content += f"评分: {score:.0f}分\n"

                    # 市场环境
                    market = signal.get('market_regime', 'neutral')
                    market_str = "趋势市" if market == "trend" else "震荡市" if market == "range" else "中性"
                    content += f"市场环境: {market_str}\n"

                    if state == "持仓":
                        sell_range = T_CONFIG[stock_name]["sell_range"]
                        content += f"\n等待卖出: {sell_range}元"
                    else:
                        buy_range = T_CONFIG[stock_name]["buy_back_range"]
                        content += f"\n等待买回: {buy_range}元"

                    notifier.send(f"【持仓状态】{stock_name}", content)

            time.sleep(30)

        except KeyboardInterrupt:
            print("\n\n系统已停止")
            break
        except Exception as e:
            print(f"\n异常: {e}")
            time.sleep(10)


if __name__ == "__main__":
    main()
