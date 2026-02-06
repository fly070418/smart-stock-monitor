#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
10分钟监控报告（200分评分版）
自动运行，每10分钟发送包含股价、KDJ、RSI、MACD及多因子评分的报告
使用与daily_summary.py相同的200分评分体系
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
import time
import datetime
import json
import numpy as np
import sqlite3
from redis import Redis
from config_loader import get_config

# ==================== 配置加载 ====================

config = get_config()

SERVERCHAN_KEY = config.get_sendkey()
DB_FILE = config.get_db_file()
REDIS_CONFIG = config.get_redis_config()

REDIS_HOST = REDIS_CONFIG["host"]
REDIS_PORT = REDIS_CONFIG["port"]
REDIS_DB = REDIS_CONFIG["db"]

HOLDINGS = config.get_holdings()
CANDIDATES = config.get_candidates()

REPORT_INTERVAL = 600  # 10分钟

# ==================== 导入SmartStockSelector用于评分 ====================

try:
    from analysis.stock_selector import SmartStockSelector
    SELECTOR_AVAILABLE = True
    print("[启动] 使用SmartStockSelector进行200分评分")
except Exception as e:
    SELECTOR_AVAILABLE = False
    print(f"[警告] SmartStockSelector不可用: {e}")
    print("[警告] 将使用简化评分系统")


# ==================== Redis数据读取 ====================

class RedisDataReader:
    """从Redis读取数据（优先使用）"""

    def __init__(self, host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB):
        try:
            self.redis = Redis(host=host, port=port, db=db, decode_responses=False)
            self.redis.ping()
            self.enabled = True
        except Exception as e:
            self.enabled = False
            self.redis = None

    def get_all_data(self):
        """获取所有股票实时数据"""
        if not self.enabled:
            return None
        try:
            data = self.redis.get("stock:realtime:all")
            if data:
                return json.loads(data)
        except:
            pass
        return None

    def get_kline_cache(self, code):
        """从Redis获取K线数据"""
        if not self.enabled:
            return None
        try:
            data = self.redis.get(f"stock:kline:{code}")
            if data:
                return json.loads(data)
        except:
            pass
        return None


# ==================== 数据获取 ====================

def get_realtime_data(code):
    """获取实时行情"""
    try:
        url = f"https://qt.gtimg.cn/q={code}"
        resp = requests.get(url, timeout=5)
        resp.encoding = "gbk"
        if "~" in resp.text:
            parts = resp.text.split('"')[1].split('~')

            # 解析成交额
            amount = 0
            if len(parts) > 37 and parts[37]:
                try:
                    amount = float(parts[37]) / 10000  # 转换为万元
                except:
                    pass

            # 解析换手率
            turnover = 0
            if len(parts) > 38 and parts[38]:
                try:
                    turnover = float(parts[38])
                except:
                    pass

            return {
                "price": float(parts[3]),
                "prev_close": float(parts[4]),
                "high": float(parts[41]),
                "low": float(parts[42]),
                "open": float(parts[5]),
                "volume": float(parts[6]),
                "amount": amount,
                "turnover": turnover,
            }
    except:
        pass
    return None


def get_kline_data(code, days=60, redis_reader=None):
    """获取K线数据（优先使用Redis缓存）"""
    # 先查Redis缓存
    if redis_reader:
        cached = redis_reader.get_kline_cache(code)
        if cached:
            return cached

    # 缓存未命中，请求API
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
                    "closes": [float(k[2]) for k in klines],
                    "highs": [float(k[3]) for k in klines],
                    "lows": [float(k[4]) for k in klines],
                    "opens": [float(k[1]) for k in klines],
                    "volumes": [float(k[5]) for k in klines],
                    "amounts": [float(k[8]) if len(k) > 8 else 0 for k in klines],
                }
    except:
        pass
    return None


# ==================== 交易时间判断 ====================

def is_trading_time():
    """判断是否为交易时间"""
    now = datetime.datetime.now()

    # 周末不是交易日
    if now.weekday() >= 5:
        return False

    hour_min = now.hour * 100 + now.minute

    # 检查是否在交易时间段内
    if not ((915 <= hour_min <= 1130) or (1300 <= hour_min <= 1500)):
        return False

    # 检查是否为交易日
    try:
        url = "https://qt.gtimg.cn/q=sh000001"
        resp = requests.get(url, timeout=3)
        if resp.status_code != 200 or "~" not in resp.text:
            return False
    except:
        return False

    return True


# ==================== 通知发送 ====================

def send_notification(title, content):
    """发送通知"""
    try:
        url = f"https://sctapi.ftqq.com/{SERVERCHAN_KEY}.send"
        resp = requests.post(url, data={"title": title, "desp": content}, timeout=10)
        result = resp.json()
        if result.get("code") == 0:
            print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] 通知已发送: {title}")
            return True
        else:
            print(f"通知失败: {result}")
    except Exception as e:
        print(f"通知异常: {e}")
    return False


# ==================== 报告生成 ====================

def generate_10min_report():
    """生成10分钟监控报告（200分评分版）"""
    lines = []
    lines.append("=" * 40)
    lines.append(" 10分钟监控报告 ".center(36))
    lines.append("=" * 40)
    lines.append(f"时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append("")

    # 初始化Redis读取器
    redis_reader = RedisDataReader()

    # 获取所有需要监控的股票
    all_stocks = {}

    # 添加持仓股
    for name, info in HOLDINGS.items():
        all_stocks[name] = {
            "code": info["code"],
            "sector": "持仓",
            "cost": info.get("cost", 0),
            "shares": info.get("shares", 0),
        }

    # 添加候选股
    for name, info in CANDIDATES.items():
        if name not in all_stocks:
            all_stocks[name] = {
                "code": info["code"],
                "sector": info.get("sector", "候选"),
                "cost": 0,
                "shares": 0,
            }

    # 从Redis获取选股列表
    try:
        selected_data = redis_reader.get_all_data()
        if selected_data:
            for name, data in selected_data.items():
                if name not in all_stocks:
                    all_stocks[name] = {
                        "code": data["code"],
                        "sector": data.get("sector", "选股"),
                        "cost": 0,
                        "shares": 0,
                    }
    except:
        pass

    # 从数据库获取更多股票
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("SELECT code, name, sector FROM stock_list")
            for row in cursor.fetchall():
                if row["name"] not in all_stocks:
                    all_stocks[row["name"]] = {
                        "code": row["code"],
                        "sector": row["sector"] or "自选",
                        "cost": 0,
                        "shares": 0,
                    }
    except Exception as e:
        print(f"[警告] 从数据库获取股票失败: {e}")

    # 分析每只股票
    stock_analysis = []

    print(f"[DEBUG] SELECTOR_AVAILABLE={SELECTOR_AVAILABLE}")

    if SELECTOR_AVAILABLE:
        # 使用SmartStockSelector进行200分评分
        print(f"[评分] 使用SmartStockSelector进行200分评分")
        print(f"[评分] 待评分股票数量: {len(all_stocks)}")

        selector = SmartStockSelector()

        for name, info in all_stocks.items():
            code = info["code"]
            sector = info["sector"]

            # 优先使用Redis数据
            realtime = None
            redis_data = None
            if redis_reader.enabled:
                redis_all_data = redis_reader.get_all_data()
                if redis_all_data and name in redis_all_data:
                    redis_data = redis_all_data[name]
                    realtime = {
                        "price": redis_data["price"],
                        "prev_close": redis_data["price"] / (1 + redis_data["change_pct"] / 100),
                        "volume": redis_data.get("volume", 0),
                        "high": redis_data.get("high", 0),
                        "low": redis_data.get("low", 0),
                        "open": redis_data.get("open", 0),
                        "amount": redis_data.get("amount", 0),
                        "turnover": redis_data.get("turnover", 0),
                    }

            # Redis无数据则实时获取
            if not realtime:
                realtime = get_realtime_data(code)

            if not realtime:
                continue

            # 获取K线数据
            kline = get_kline_data(code, redis_reader=redis_reader)
            if not kline or len(kline["closes"]) < 26:
                continue

            # 使用SmartStockSelector计算得分
            stock_score = selector.calculate_stock_score(name, code, realtime, kline)

            if stock_score:
                stock_score["sector"] = sector
                stock_analysis.append(stock_score)

        # 按得分排序
        stock_analysis.sort(key=lambda x: x["score"], reverse=True)
        print(f"[评分] 完成，共{len(stock_analysis)}只股票获得评分")

    else:
        # 简化评分系统（备用）
        print(f"[评分] 使用简化评分系统")

        for name, info in all_stocks.items():
            code = info["code"]
            sector = info["sector"]

            # 获取实时数据
            realtime = get_realtime_data(code)
            if not realtime:
                continue

            # 获取K线数据
            kline = get_kline_data(code, redis_reader=redis_reader)
            if not kline or len(kline["closes"]) < 20:
                continue

            # 计算得分
            score_data = calculate_simple_score(name, code, realtime, kline, sector)
            if score_data:
                stock_analysis.append(score_data)

        # 按得分排序
        stock_analysis.sort(key=lambda x: x["score"], reverse=True)

    # 只显示TOP30
    top30 = stock_analysis[:30]

    # ==================== 生成报告内容 ====================

    # 当前持仓概况
    if HOLDINGS:
        lines.append("【当前持仓】")
        lines.append("")

        for name, info in HOLDINGS.items():
            code = info["code"]
            cost = info.get("cost", 0)
            shares = info.get("shares", 0)

            # 从评分数据中查找
            stock_data = next((s for s in stock_analysis if s["name"] == name), None)
            if stock_data:
                price = stock_data["price"]
                change_pct = stock_data["change_pct"]
            else:
                realtime = get_realtime_data(code)
                if not realtime:
                    continue
                price = realtime["price"]
                change_pct = (price - realtime["prev_close"]) / realtime["prev_close"] * 100

            position_value = price * shares
            profit_pct = (price - cost) / cost * 100 if cost > 0 else 0

            lines.append(f"- {name}")
            lines.append(f"  现价: {price:.2f}元 ({change_pct:+.2f}%)")
            lines.append(f"  成本: {cost:.2f}元 | 盈亏: {profit_pct:+.2f}%")
            lines.append(f"  评分: {stock_data['score'] if stock_data else 'N/A'}分")
            lines.append("")

    # TOP30排行
    lines.append("【TOP30 智能选股】(200分评分)")
    lines.append("")

    for rank, stock in enumerate(top30, 1):
        name = stock["name"]
        score = stock["score"]
        price = stock["price"]
        change_pct = stock["change_pct"]
        position_pct = stock.get("position_pct", 50)
        rsi = stock.get("rsi", 50)
        kdj_k = stock.get("kdj_k", 50)
        vol_ratio = stock.get("vol_ratio", 1)
        sector = stock.get("sector", "其他")

        # 标记
        tags = []
        if name in HOLDINGS:
            tags.append("[持仓]")
        if name in CANDIDATES:
            tags.append("[候选]")
        if stock.get("is_low_buy", False):
            tags.append("[低吸]")

        tag_str = " ".join(tags)

        # 信号标记
        signals = []
        if position_pct <= 30 and rsi <= 40:
            signals.append("超卖")
        if kdj_k <= 20:
            signals.append("KDJ低位")
        if stock.get("macd_trend") == "金叉":
            signals.append("MACD金叉")
        if position_pct <= 20:
            signals.append("低位")

        signal_str = " | ".join(signals) if signals else ""

        lines.append(f"{rank}. {name} {tag_str}")
        lines.append(f"   总分: {score}分 | 板块: {sector}")
        lines.append(f"   价格: {price:.2f}元 | 涨跌: {change_pct:+.2f}%")
        lines.append(f"   位置: {position_pct:.0f}% | RSI: {rsi:.1f} | KDJ: {kdj_k:.1f} | 量比: {vol_ratio:.2f}")

        if signal_str:
            lines.append(f"   信号: {signal_str}")

        # 显示详细得分
        score_details = stock.get("score_details", {})
        if score_details:
            lines.append(f"   + 得分明细:")
            for factor, s in score_details.items():
                if s > 0:
                    lines.append(f"     +{factor}: {s}")
                elif s < 0:
                    lines.append(f"     -{factor}: {s}")
            lines.append(f"   = 基础分: 100")
        lines.append("")

    lines.append("=" * 40)

    return "\n".join(lines)


def calculate_simple_score(name, code, realtime, kline, sector):
    """简化评分系统（备用方案）"""
    closes = kline["closes"]
    highs = kline["highs"]
    lows = kline["lows"]
    volumes = kline["volumes"]
    amounts = kline["amounts"]
    price = realtime["price"]

    # 计算技术指标
    rsi_val = 50
    if len(closes) >= 15:
        gains = []
        losses = []
        for i in range(1, len(closes)):
            change = closes[i] - closes[i-1]
            gains.append(max(change, 0))
            losses.append(max(-change, 0))
        avg_gain = np.mean(gains[-14:])
        avg_loss = np.mean(losses[-14:])
        if avg_loss > 0:
            rs = avg_gain / avg_loss
            rsi_val = 100 - (100 / (1 + rs))

    # RSI
    rsi = round(rsi_val, 1) if isinstance(rsi_val, (int, float)) else 50

    # KDJ
    if len(closes) >= 9:
        recent_high = max(highs[-9:])
        recent_low = min(lows[-9:])
        if recent_high != recent_low:
            rsv = (closes[-1] - recent_low) / (recent_high - recent_low) * 100
            k = (2/3) * 50 + (1/3) * rsv
            kdj_k = round(k, 1)
        else:
            kdj_k = 50
    else:
        kdj_k = 50

    # MACD
    macd_trend = "震荡"
    if len(closes) >= 26:
        ema12 = sum(closes[-12:]) / 12
        ema26 = sum(closes[-26:]) / 26
        dif = ema12 - ema26
        dea = dif * 0.8
        macd_trend = "金叉" if dif > dea else "死叉"

    # 位置
    high_period = max(closes[-60:]) if len(closes) >= 60 else max(closes)
    low_period = min(closes[-60:]) if len(closes) >= 60 else min(closes)
    if high_period != low_period:
        position_pct = round((price - low_period) / (high_period - low_period) * 100, 1)
    else:
        position_pct = 50

    # 量比
    avg_volume = sum(volumes[-5:]) / 5 if len(volumes) >= 5 else volumes[-1]
    vol_ratio = volumes[-1] / avg_volume if avg_volume > 0 else 1

    # 资金流向
    avg_amount = sum(amounts[-5:]) / 5 if len(amounts) >= 5 else amounts[-1]
    money_ratio = realtime["amount"] / avg_amount if avg_amount > 0 else 1

    # 涨跌幅
    change_pct = (price - realtime["prev_close"]) / realtime["prev_close"] * 100

    # 简化版200分评分
    total_score = 100  # 基础分
    score_details = {}

    # 1. 低吸位置 (0-25分)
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

    # 2. 技术面 (0-18分)
    tech_score = 0
    if macd_trend == "金叉":
        tech_score += 7
    if kdj_k > 50:
        tech_score += 6
    if rsi < 70:
        tech_score += 5

    total_score += tech_score
    score_details["技术面"] = tech_score

    # 3. 资金流向 (0-12分)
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

    # 4. 涨跌幅 (0-12分)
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

    # 5. 持仓加成 (0-10分)
    holding_bonus = 10 if name in HOLDINGS else 0
    total_score += holding_bonus
    score_details["持仓加成"] = holding_bonus

    # 6. 候选加成 (0-10分)
    candidate_bonus = 10 if name in CANDIDATES else 0
    total_score += candidate_bonus
    score_details["候选加成"] = candidate_bonus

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
        "vol_ratio": round(vol_ratio, 2),
        "sector": sector,
        "is_low_buy": (position_pct <= 30 and rsi <= 40),
        "score_details": score_details,
    }


# ==================== 主程序 ====================

class MinReportScheduler:
    """10分钟报告调度器"""

    def __init__(self):
        self.last_run_time = None

    def job(self):
        """定时任务"""
        now = datetime.datetime.now()

        # 避免重复运行 - 检查距离上次运行是否已经过了10分钟
        if self.last_run_time:
            elapsed_seconds = (now - self.last_run_time).total_seconds()
            if elapsed_seconds < REPORT_INTERVAL:
                return

        # 检查是否为交易时间
        if not is_trading_time():
            return

        print(f"[{now.strftime('%Y-%m-%d %H:%M:%S')}] 开始生成10分钟报告...")

        # 生成报告
        report = generate_10min_report()

        # 发送报告
        send_notification("【10分钟监控】TOP30股票(200分评分)", report)

        self.last_run_time = now

    def run(self):
        """运行调度器"""
        print("=" * 50)
        print(" 10分钟监控报告调度器 ".center(40))
        print("=" * 50)
        print(f" 报告间隔: 每{REPORT_INTERVAL//60}分钟 ")
        print(f" 仅交易时间发送 ")
        print("=" * 50)
        print()

        while True:
            try:
                self.job()

                # 每30秒检查一次
                time.sleep(30)

            except KeyboardInterrupt:
                print("\n\n调度器已停止")
                break
            except Exception as e:
                print(f"\n异常: {e}")
                time.sleep(30)


if __name__ == "__main__":
    import sys

    # 单次运行模式
    if "--once" in sys.argv:
        print("[模式] 单次运行")
        report = generate_10min_report()
        print(report)
        send_notification("【10分钟监控】TOP30股票(200分评分)", report)
    else:
        # 自动定时模式
        scheduler = MinReportScheduler()
        scheduler.run()
