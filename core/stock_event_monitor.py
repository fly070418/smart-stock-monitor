#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
持仓股票大事件监控脚本
专注监控持仓股票的快速涨跌、资金流向、涨跌停、做T信号
做T信号使用 t0_helper.py 的增强版分析器
"""

import sys
import os
# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
import time
import datetime
import json
from redis import Redis
from config_loader import get_config

# ==================== 配置 ====================

config = get_config()
REDIS_HOST = config.get_redis_config()["host"]
REDIS_PORT = config.get_redis_config()["port"]
REDIS_DB = config.get_redis_config()["db"]
SERVERCHAN_KEY = config.get_sendkey()

HOLDINGS = config.get_holdings()
T_CONFIG = config.get_t_config()

# 大事件阈值
SURGE_THRESHOLD = 2.0          # 快速涨跌阈值 (%)
FUND_THRESHOLD = 50000000    # 大资金流入/流出 (元)
LIMIT_UP = 9.8                 # 涨停阈值 (%)
LIMIT_DOWN = -9.8              # 跌停阈值 (%)

# 做T配置（每天一次）
DAILY_T_OPS = {}  # {name: {"buy_done": False, "sell_done": False, "date": ""}}


# ==================== Redis数据读取 ====================

class RedisDataReader:
    """从Redis读取股票数据"""

    def __init__(self, host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB):
        try:
            self.redis = Redis(host=host, port=port, db=db, decode_responses=False)
            self.redis.ping()
            self.enabled = True
            print("[Redis] 连接成功")
        except Exception as e:
            print(f"[Redis] 连接失败: {e}")
            self.enabled = False
            self.redis = None

    def get_stock_data(self):
        """从Redis获取股票数据"""
        if not self.enabled:
            return None
        try:
            data = self.redis.get("stock:realtime:all")
            if data:
                return json.loads(data)
        except:
            pass
        return None


# ==================== 做T操作管理（使用 t0_helper.py 增强版分析）====================

class TSignalAnalyzer:
    """做T信号分析器 - 复用 t0_helper.py 的逻辑"""

    def __init__(self):
        self.indicators = self._TechnicalIndicators()
        # 每日状态
        self.daily_state = {}

    def _get_realtime_data(self, code):
        """获取实时行情"""
        try:
            url = f"https://qt.gtimg.cn/q={code}"
            resp = requests.get(url, timeout=5)
            resp.encoding = "gbk"
            if "~" in resp.text:
                parts = resp.text.split('"')[1].split('~')
                return {
                    "price": float(parts[3]),
                    "prev_close": float(parts[4]),
                    "high": float(parts[41]),
                    "low": float(parts[42]),
                    "volume": float(parts[6]),
                }
        except:
            pass
        return None

    def _get_minute_kline(self, code, minutes=120):
        """获取分钟K线"""
        try:
            url = "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get"
            params = {"param": f"{code},m5,,,{minutes},qfq", "type": "rtjson"}
            resp = requests.get(url, params=params, timeout=10)
            if resp.status_code == 200:
                result = resp.json()
                if "data" in result and code in result["data"]:
                    klines = result["data"][code]["m5"]
                    if klines:
                        return {
                            "closes": [float(k[2]) for k in klines],
                            "highs": [float(k[3]) for k in klines],
                            "lows": [float(k[4]) for k in klines],
                            "volumes": [float(k[5]) for k in klines],
                        }
        except:
            pass
        return None

    class _TechnicalIndicators:
        """技术指标计算"""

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
            import numpy as np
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
            import numpy as np
            ema12 = np.mean(closes[-12:])
            ema26 = np.mean(closes[-26:])
            dif = ema12 - ema26
            dea = dif * 0.8
            trend = 1 if dif > 0 else -1
            return round(dif, 4), round(dea, 4), trend

        @staticmethod
        def kdj(highs, lows, closes, n=9):
            if len(closes) < n:
                return None, None, None
            import numpy as np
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
        def vwap(prices, volumes):
            """计算VWAP"""
            if not prices or not volumes:
                return None
            total_value = sum(p * v for p, v in zip(prices, volumes))
            total_volume = sum(volumes)
            return total_value / total_volume if total_volume > 0 else None

        @staticmethod
        def position_pct(price, high, low):
            """计算日内位置"""
            if high == low:
                return 50
            return round((price - low) / (high - low) * 100, 0)

        @staticmethod
        def volume_ratio(current_volume, volumes):
            """计算量比"""
            if len(volumes) < 20:
                return 1
            import numpy as np
            avg_volume = np.mean(volumes[-20:])
            return current_volume / avg_volume if avg_volume > 0 else 1

        @staticmethod
        def ma(data, period):
            if len(data) < period:
                return None
            import numpy as np
            return np.mean(data[-period:])

        @staticmethod
        def bollinger_bands(prices, period=20, multiplier=2):
            """布林带"""
            if len(prices) < period:
                return None, None, None
            import numpy as np
            ma = np.mean(prices[-period:])
            std = np.std(prices[-period:])
            upper = ma + multiplier * std
            lower = ma - multiplier * std
            return upper, ma, lower

    def get_state(self, stock_name):
        """获取当前做T状态"""
        today = datetime.date.today().isoformat()
        if today not in self.daily_state:
            self.daily_state[today] = {}
        if stock_name not in self.daily_state[today]:
            # 初始状态：持仓，今天未卖出未买回
            self.daily_state[today][stock_name] = {
                "state": "持仓",
                "sell_done": False,
                "buy_done": False
            }
        return self.daily_state[today][stock_name]

    def set_state(self, stock_name, state, price=None):
        """设置做T状态"""
        today = datetime.date.today().isoformat()
        current = self.get_state(stock_name)

        new_state = {
            "state": state,
            "price": price,
            "time": datetime.datetime.now().strftime("%H:%M"),
            "sell_done": current["sell_done"],
            "buy_done": current["buy_done"]
        }

        if state == "空仓":
            # 卖出操作，标记卖出已完成
            new_state["sell_done"] = True
        elif state == "持仓":
            # 买回操作，标记买回已完成
            new_state["buy_done"] = True

        self.daily_state[today][stock_name] = new_state

    def is_operation_done(self, stock_name, operation):
        """检查今天某操作是否已完成"""
        state = self.get_state(stock_name)
        if operation == "sell":
            return state["sell_done"]
        elif operation == "buy":
            return state["buy_done"]
        return False

    def analyze(self, stock_name, realtime_data=None):
        """
        分析做T信号（增强版）
        使用分钟K线数据进行综合评分

        Args:
            stock_name: 股票名称
            realtime_data: 可选的实时数据，如果为None则自动获取

        Returns:
            dict: 信号数据，包含 action, reason, score 等，如果无法分析则返回 None
        """
        if stock_name not in T_CONFIG:
            return None

        config = T_CONFIG[stock_name]
        code = config["code"]

        # 获取实时数据
        if not realtime_data:
            realtime_data = self._get_realtime_data(code)
        if not realtime_data:
            return None

        # 获取分钟数据
        minute_kline = self._get_minute_kline(code, 120)
        if not minute_kline:
            return None

        closes = minute_kline["closes"]
        highs = minute_kline["highs"]
        lows = minute_kline["lows"]
        volumes = minute_kline["volumes"]

        price = realtime_data["price"]
        high = realtime_data["high"]
        low = realtime_data["low"]

        # 计算指标
        position = self.indicators.position_pct(price, high, low)
        vwap = self.indicators.vwap(closes, volumes)
        vwap_diff = ((price - vwap) / vwap * 100) if vwap else 0
        rsi = self.indicators.rsi(closes)
        dif, dea, macd_trend = self.indicators.macd(closes)
        k, d, j = self.indicators.kdj(highs, lows, closes)
        ma5 = self.indicators.ma(closes, 5)
        ma_diff = ((price - ma5) / ma5 * 100) if ma5 else 0
        vol_ratio = self.indicators.volume_ratio(realtime_data["volume"], volumes)
        upper, middle, lower = self.indicators.bollinger_bands(closes)

        # 当前状态
        state = self.get_state(stock_name)
        current_state = state["state"]

        # 构建信号数据
        signal_data = {
            "name": stock_name,
            "code": code,
            "price": price,
            "change_pct": (price - realtime_data["prev_close"]) / realtime_data["prev_close"] * 100,
            "day_high": high,
            "day_low": low,
            "position": position,
            "rsi": rsi,
            "vwap": vwap,
            "vwap_diff": vwap_diff,
            "volume_ratio": vol_ratio,
            "macd_trend": macd_trend,
            "ma_diff_pct": ma_diff,
            "k": k,
            "d": d,
            "j": j,
            "bb_upper": upper,
            "bb_lower": lower,
            "state": current_state,
        }

        # 综合评分
        score = 50
        reasons = []

        # 1. 日内位置 (25分)
        if position >= 80:
            score += 25
            reasons.append(f"日内高位{position:.0f}%")
        elif position >= 60:
            score += 15
            reasons.append(f"偏高位{position:.0f}%")
        elif position <= 20:
            score -= 25
            reasons.append(f"日内低位{position:.0f}%")
        elif position <= 40:
            score -= 15
            reasons.append(f"偏低位{position:.0f}%")

        # 2. RSI (20分)
        if rsi >= 75:
            score += 20
            reasons.append(f"RSI超买{rsi:.1f}")
        elif rsi >= 65:
            score += 10
            reasons.append(f"RSI偏高{rsi:.1f}")
        elif rsi <= 30:
            score -= 20
            reasons.append(f"RSI超卖{rsi:.1f}")
        elif rsi <= 40:
            score -= 10
            reasons.append(f"RSI偏低{rsi:.1f}")

        # 3. VWAP偏离 (15分)
        if vwap_diff > 0.5:
            score += 15
            reasons.append(f"高于VWAP{vwap_diff:+.2f}%")
        elif vwap_diff < -0.5:
            score -= 15
            reasons.append(f"低于VWAP{vwap_diff:+.2f}%")

        # 4. 量比 (15分)
        if vol_ratio >= 2:
            score += 15
            reasons.append(f"放量{vol_ratio:.1f}倍")
        elif vol_ratio <= 0.5:
            score -= 10
            reasons.append(f"缩量{vol_ratio:.1f}倍")

        # 5. MACD (10分)
        if macd_trend > 0:
            score += 10
            reasons.append("MACD多头")
        elif macd_trend < 0:
            score -= 10
            reasons.append("MACD空头")

        # 6. 均线偏离 (10分)
        if ma_diff > 0.5:
            score += 10
            reasons.append(f"均线上方{ma_diff:+.2f}%")
        elif ma_diff < -0.5:
            score -= 10
            reasons.append(f"均线下方{ma_diff:+.2f}%")

        # 7. 时间因素 (5分)
        hour = datetime.datetime.now().hour
        minute = datetime.datetime.now().minute
        time_val = hour * 100 + minute

        if 930 <= time_val <= 1000:
            score += 5
            reasons.append("开盘波动")
        elif 1450 <= time_val <= 1500:
            if current_state == "空仓":
                score += 10
                reasons.append("尾盘买回")
            elif current_state == "持仓":
                score += 5
                reasons.append("尾盘卖出")

        signal_data["score"] = score
        signal_data["reason"] = reasons

        # 根据状态和配置区间判断操作
        sell_min, sell_max = config["sell_range"]
        buy_min, buy_max = config["buy_back_range"]

        # 检查今天是否已完成某操作
        sell_done = self.is_operation_done(stock_name, "sell")
        buy_done = self.is_operation_done(stock_name, "buy")

        if current_state == "持仓":
            # 持仓中，寻找卖出机会
            if sell_done:
                # 今天已卖出过，不再发送卖出信号
                signal_data["action"] = "持有"
                signal_data["reason"].append(f"今日已卖出，等待明天({score:.0f}分)")
            elif score >= 70:
                signal_data["action"] = "卖出"
                signal_data["reason"].insert(0, f"评分{score:.0f}分")
            elif sell_min <= price <= sell_max:
                signal_data["action"] = "卖出"
                signal_data["reason"].insert(0, f"进入卖出区间{sell_min:.2f}-{sell_max:.2f}")
            elif rsi >= 75:
                signal_data["action"] = "卖出"
                signal_data["reason"].insert(0, f"RSI超买{rsi:.1f}")
            elif position >= 85:
                signal_data["action"] = "卖出"
                signal_data["reason"].insert(0, f"日内高位{position:.0f}%")
            elif vol_ratio >= 2:
                signal_data["action"] = "卖出"
                signal_data["reason"].insert(0, f"放量{vol_ratio:.1f}倍")
            else:
                signal_data["action"] = "持有"
                signal_data["reason"].append(f"等待({score:.0f}分)")
                signal_data["reason"].append(f"卖出区间{sell_min:.2f}-{sell_max:.2f}")

        else:  # 空仓，等待买回
            if buy_done:
                # 今天已买回过，不再发送买回信号
                signal_data["action"] = "等待"
                signal_data["reason"].append(f"今日已买回，保持空仓({score:.0f}分)")
            elif score <= 30:
                signal_data["action"] = "买回"
                signal_data["reason"].insert(0, f"评分{score:.0f}分")
            elif buy_min <= price <= buy_max:
                signal_data["action"] = "买回"
                signal_data["reason"].insert(0, f"进入买回区间{buy_min:.2f}-{buy_max:.2f}")
            elif rsi <= 30:
                signal_data["action"] = "买回"
                signal_data["reason"].insert(0, f"RSI超卖{rsi:.1f}")
            elif position <= 20:
                signal_data["action"] = "买回"
                signal_data["reason"].insert(0, f"日内低位{position:.0f}%")
            else:
                signal_data["action"] = "等待"
                signal_data["reason"].append(f"等待回落({score:.0f}分)")
                signal_data["reason"].append(f"目标{buy_min:.2f}-{buy_max:.2f}")

        return signal_data


# ==================== 大事件检测 ====================

class BigEventDetector:
    """大事件检测器"""

    def __init__(self):
        self.last_states = {}
        self.t_analyzer = TSignalAnalyzer()

    def is_trading_time(self):
        """判断是否为交易时间"""
        now = datetime.datetime.now()
        if now.weekday() >= 5:
            return False
        hour_min = now.hour * 100 + now.minute
        if not ((915 <= hour_min <= 1130) or (1300 <= hour_min <= 1500)):
            return False
        try:
            resp = requests.get("https://qt.gtimg.cn/q=sh000001", timeout=3)
            return resp.status_code == 200 and "~" in resp.text
        except:
            return False

    def detect_big_events(self, all_data):
        """检测大事件"""
        events = []

        for name, info in HOLDINGS.items():
            if name not in all_data:
                continue

            data = all_data[name]
            ind = data["indicators"]
            price = data["price"]
            change_pct = data["change_pct"]
            volume = data.get("volume", 0)

            # 当前状态
            current_state = {
                "price": price,
                "change_pct": change_pct,
                "time": time.time()
            }

            # 获取上次状态
            last_state = self.last_states.get(name, {})

            # 1. 涨停/跌停检测
            if change_pct >= LIMIT_UP:
                events.append({
                    "name": name,
                    "type": "涨停",
                    "priority": "高",
                    "msg": f"涨停! {price:.2f}元 ({change_pct:+.2f}%)",
                    "data": data
                })
            elif change_pct <= LIMIT_DOWN:
                events.append({
                    "name": name,
                    "type": "跌停",
                    "priority": "高",
                    "msg": f"跌停! {price:.2f}元 ({change_pct:+.2f}%)",
                    "data": data
                })

            # 2. 快速涨跌检测 (状态变化时通知)
            last_change = last_state.get("change_pct", 0)

            # 快速上涨: 从低位涨到高位 (例如从-1%涨到+2%)
            if last_change < 0.5 and change_pct >= SURGE_THRESHOLD:
                events.append({
                    "name": name,
                    "type": "快速上涨",
                    "priority": "中",
                    "msg": f"快速上涨! {last_change:+.2f}% → {change_pct:+.2f}%, 当前{price:.2f}元",
                    "data": data
                })

            # 快速下跌: 从高位跌到低位 (例如从+1%跌到-2%)
            elif last_change > -0.5 and change_pct <= -SURGE_THRESHOLD:
                events.append({
                    "name": name,
                    "type": "快速下跌",
                    "priority": "中",
                    "msg": f"快速下跌! {last_change:+.2f}% → {change_pct:+.2f}%, 当前{price:.2f}元",
                    "data": data
                })

            # 3. 大资金流入/流出检测
            last_volume = last_state.get("volume", volume)
            amount_change = (volume - last_volume) * price if last_volume > 0 else 0

            # 大资金流入 (放量上涨)
            if amount_change > FUND_THRESHOLD and change_pct > 1:
                events.append({
                    "name": name,
                    "type": "大资金流入",
                    "priority": "中",
                    "msg": f"大资金流入! 增量{amount_change/10000:.1f}万元, 量比{ind['vol_ratio']:.1f}倍",
                    "data": data
                })

            # 大资金流出 (放量下跌)
            elif amount_change < -FUND_THRESHOLD and change_pct < -1:
                events.append({
                    "name": name,
                    "type": "大资金流出",
                    "priority": "中",
                    "msg": f"大资金流出! 流出{abs(amount_change)/10000:.1f}万元, 量比{ind['vol_ratio']:.1f}倍",
                    "data": data
                })

            # 4. 做T信号检测 (使用 t0_helper.py 的增强分析器)
            if name in T_CONFIG:
                # 使用增强版分析器分析做T信号
                t_signal = self.t_analyzer.analyze(name, realtime_data=data)

                if t_signal and t_signal.get("action") in ["卖出", "买回"]:
                    action = t_signal["action"]
                    t_conf = T_CONFIG[name]

                    events.append({
                        "name": name,
                        "type": f"做T-{action}",
                        "priority": "高",
                        "msg": f"{action}信号! 评分{t_signal['score']:.0f}分, {', '.join(t_signal['reason'][:3])}",
                        "data": data,
                        "t_shares": t_conf["t_shares"],
                        "target_price": price,
                        "t_details": t_signal  # 保存完整信号数据供通知使用
                    })

                    # 更新做T状态
                    self.t_analyzer.set_state(name, "空仓" if action == "卖出" else "持仓", price)

            # 更新状态
            self.last_states[name] = current_state

        return events


# ==================== 通知发送 ====================

def send_notification(title, content):
    """发送通知"""
    try:
        url = f"https://sctapi.ftqq.com/{SERVERCHAN_KEY}.send"
        resp = requests.post(url, data={"title": title, "desp": content}, timeout=10)
        return resp.json().get("code") == 0
    except:
        return False


def format_event_notification(event):
    """格式化事件通知内容"""
    name = event["name"]
    data = event["data"]
    ind = data["indicators"]
    now = datetime.datetime.now()

    content = f"【{event['type']}】{name}\n\n"
    content += f"{event['msg']}\n\n"
    content += f"【当前数据】\n"
    content += f"价格: {data['price']:.2f}元\n"
    content += f"涨跌: {data['change_pct']:+.2f}%\n"

    # 做T事件：使用增强版分析器的详细信息
    if "t_details" in event:
        t_details = event["t_details"]
        content += f"\n【技术指标】\n"
        content += f"日内位置: {t_details['position']:.0f}% ("
        if t_details['position'] >= 80:
            content += "高位"
        elif t_details['position'] <= 20:
            content += "低位"
        else:
            content += "中性"
        content += ")\n"

        rsi = t_details['rsi']
        content += f"RSI: {rsi:.1f} ("
        if rsi >= 70:
            content += "超买"
        elif rsi <= 30:
            content += "超卖"
        else:
            content += "中性"
        content += ")\n"

        content += f"VWAP偏离: {t_details['vwap_diff']:+.2f}%\n"
        content += f"量比: {t_details['volume_ratio']:.1f}倍\n"
        content += f"综合评分: {t_details['score']:.0f}分\n"
        content += f"\n【触发原因】\n"
        for reason in t_details['reason'][:5]:
            content += f"• {reason}\n"
    else:
        content += f"【技术指标】\n"
        content += f"RSI: {ind['rsi']:.1f} ({'超卖' if ind['rsi'] <= 30 else '超买' if ind['rsi'] >= 70 else '中性'})\n"
        content += f"KDJ: K={ind['kdj_k']:.1f} D={ind['kdj_d']:.1f} J={ind['kdj_j']:.1f}\n"
        content += f"位置: {ind['position']:.0f}% | 量比: {ind['vol_ratio']:.1f}倍\n"
        content += f"【评分】{ind['score']:.0f}\n"

    content += f"时间: {now.strftime('%H:%M:%S')}"

    # 做T信息
    if "t_shares" in event:
        content += f"\n【做T操作】\n"
        content += f"操作股数: {event['t_shares']}股\n"
        content += f"目标价格: {event['target_price']:.2f}元\n"
        amount = event['t_shares'] * event['target_price']
        content += f"操作金额: {amount:.0f}元"

    return content


# ==================== 主程序 ====================

def main():
    """主程序 - 监控持仓股票大事件"""
    print("=" * 50)
    print(" 持仓股票大事件监控 ".center(40))
    print("=" * 50)
    print(f" 持仓: {list(HOLDINGS.keys())}")
    print(f" 做T配置: {list(T_CONFIG.keys()) if T_CONFIG else '无'}")
    print("=" * 50)
    print()
    print("[监控事件]")
    print("  1. 涨停/跌停")
    print("  2. 快速涨跌 (状态变化)")
    print("  3. 大资金流入/流出")
    print("  4. 做T信号 (增强版分析，每天1卖1买)")
    print()

    reader = RedisDataReader()
    detector = BigEventDetector()
    QUERY_INTERVAL = 5

    while True:
        try:
            now = datetime.datetime.now()

            # 只在交易时间运行
            if not detector.is_trading_time():
                print(f"\r[{now.strftime('%H:%M:%S')}] 闭市中... ", end="")
                time.sleep(60)
                continue

            # 从Redis获取数据
            all_data = reader.get_stock_data()

            if not all_data:
                print(f"\r[{now.strftime('%H:%M:%S')}] 等待数据... ", end="")
                time.sleep(QUERY_INTERVAL)
                continue

            # 过滤出持仓股数据
            holdings_data = {k: v for k, v in all_data.items() if k in HOLDINGS}

            # 检测大事件
            events = detector.detect_big_events(holdings_data)

            # 按优先级排序
            priority_order = {"高": 0, "中": 1, "低": 2}
            events.sort(key=lambda e: priority_order.get(e["priority"], 2))

            # 发送通知（去重同类事件）
            sent_types = set()
            for event in events:
                event_key = f"{event['name']}_{event['type']}"

                if event_key not in sent_types:
                    content = format_event_notification(event)
                    send_notification(f"【{event['type']}】{event['name']}", content)
                    print(f"\n[{now.strftime('%H:%M:%S')}] {event['name']} - {event['type']}")
                    sent_types.add(event_key)

            # 状态显示
            print(f"\r[{now.strftime('%H:%M:%S')}] 监控中 | 事件: {len(events)} | ", end="")

            time.sleep(QUERY_INTERVAL)

        except KeyboardInterrupt:
            print("\n\n已停止")
            break
        except Exception as e:
            print(f"\n错误: {e}")
            time.sleep(10)


if __name__ == "__main__":
    main()
