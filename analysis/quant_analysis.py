#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
量化分析系统
包含: 多因子选股、行业轮动、量化择时、动态仓位、事件驱动

重构版：使用config_loader读取配置，与选股系统共享数据
"""

import sys
import os
# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
import numpy as np
import datetime
from collections import defaultdict
from config_loader import get_config

# ==================== 配置 ====================

# 从配置读取
config = get_config()
SERVERCHAN_KEY = config.get_sendkey()

# 获取持仓和候选股票池
HOLDINGS = config.get_holdings()
CANDIDATES = config.get_candidates()

# 合并所有股票（用于量化分析）
STOCKS = {}

# 添加持仓股
for name, info in HOLDINGS.items():
    STOCKS[name] = {
        "code": info["code"],
        "sector": info.get("sector", "持仓"),
        "cost": info.get("cost", 0)
    }

# 添加候选股票池
for name, info in CANDIDATES.items():
    if name not in STOCKS:
        STOCKS[name] = {
            "code": info["code"],
            "sector": info.get("sector", "候选")
        }


def get_realtime_data(code):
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
                "open": float(parts[5]),
                "volume": float(parts[6]),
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
                    "dates": [k[0] for k in klines],
                    "opens": [float(k[1]) for k in klines],
                    "closes": [float(k[2]) for k in klines],
                    "highs": [float(k[3]) for k in klines],
                    "lows": [float(k[4]) for k in klines],
                    "volumes": [float(k[5]) for k in klines],
                }
    except:
        pass
    return None


def calculate_returns(closes):
    """计算收益率序列"""
    returns = []
    for i in range(1, len(closes)):
        returns.append((closes[i] - closes[i-1]) / closes[i-1])
    return returns


def calculate_rsi(closes, period=14):
    """计算RSI"""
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
    return 100 - (100 / (1 + rs))


def calculate_macd(closes):
    """计算MACD"""
    if len(closes) < 26:
        return None, None, 0
    # 简化计算
    ema12 = np.mean(closes[-12:])
    ema26 = np.mean(closes[-26:])
    dif = ema12 - ema26
    dea = dif * 0.8
    trend = 1 if dif > 0 else -1
    return dif, dea, trend


def calculate_kdj(highs, lows, closes, period=9):
    """计算KDJ"""
    if len(closes) < period:
        return 50, 50, 50
    recent_highs = highs[-period:]
    recent_lows = lows[-period:]
    high_n = max(recent_highs)
    low_n = min(recent_lows)
    if high_n == low_n:
        return 50, 50, 50
    rsv = (closes[-1] - low_n) / (high_n - low_n) * 100
    k = rsv * (1/3) + 50 * (2/3)
    d = k * (1/3) + 50 * (2/3)
    j = 3 * k - 2 * d
    return k, d, j


def get_position_pct(price, closes):
    """计算在60日中的位置百分比"""
    if len(closes) < 10:
        return 50
    high_60 = max(closes)
    low_60 = min(closes)
    if high_60 == low_60:
        return 50
    return (price - low_60) / (high_60 - low_60) * 100


def get_selected_stocks_from_selector():
    """从选股系统获取已选股票数据（避免重复计算）"""
    try:
        from stock_selector import SmartStockSelector
        selector = SmartStockSelector()
        selected_stocks = selector.get_selected_stocks()
        if selected_stocks:
            print(f"[量化分析] 从选股系统获取到 {len(selected_stocks)} 只股票数据")
            return selected_stocks
    except Exception as e:
        print(f"[量化分析] 获取选股数据失败: {e}")
    return None


# ==================== 多因子选股 ====================

def multi_factor_selection():
    """多因子选股模型"""
    results = {}

    for name, info in STOCKS.items():
        code = info["code"]
        data = get_realtime_data(code)
        if not data:
            continue

        kline = get_kline_data(code, 60)
        if not kline:
            continue

        closes = kline["closes"]
        highs = kline["highs"]
        lows = kline["lows"]

        price = data["price"]
        returns = calculate_returns(closes)

        # 因子计算
        factors = {}

        # 动量因子 (20日涨幅)
        if len(closes) >= 20:
            momentum_20 = (closes[-1] - closes[-20]) / closes[-20] * 100
            factors["momentum"] = momentum_20
        else:
            factors["momentum"] = 0

        # 波动率因子 (标准差)
        factors["volatility"] = np.std(returns) * 100 if returns else 0

        # 价值因子 (倒数，低估值高分)
        position_pct = get_position_pct(price, closes)
        factors["value"] = 100 - position_pct  # 位置越低分数越高

        # RSI因子 (超卖高分)
        rsi = calculate_rsi(closes)
        if rsi < 30:
            factors["rsi_score"] = 100 - rsi  # 超卖区域高分
        elif rsi > 70:
            factors["rsi_score"] = rsi  # 超买低分
        else:
            factors["rsi_score"] = 50

        # 今日涨跌幅
        change_pct = (price - data["prev_close"]) / data["prev_close"] * 100
        factors["today"] = change_pct

        # 综合评分 (等权重)
        score = (
            (factors["momentum"] + 100) / 4 +  # 归一化
            (100 - factors["volatility"]) / 4 +
            factors["value"] / 4 +
            (100 - factors["rsi_score"]) / 4
        )

        results[name] = {
            "code": code,
            "sector": info["sector"],
            "price": price,
            "score": score,
            "factors": factors,
            "change_pct": change_pct,
        }

    # 按评分排序
    sorted_results = sorted(results.items(), key=lambda x: x[1]["score"], reverse=True)
    return sorted_results


# ==================== 行业轮动 ====================

def sector_rotation(use_selector_data=True):
    """
    行业轮动策略
    优先使用选股系统的板块轮动数据，避免重复计算
    """
    # 尝试从选股系统获取板块轮动数据
    if use_selector_data:
        try:
            from stock_selector import SmartStockSelector
            selector = SmartStockSelector()
            # 获取选股结果（包含板块轮动数据）
            selected_stocks = selector.get_selected_stocks()
            if selected_stocks and hasattr(selector, 'sector_rotation_scores'):
                print(f"[行业轮动] 使用选股系统的板块轮动数据")
                sector_rotation_scores = selector.sector_rotation_scores

                # 转换为旧格式（保持兼容性）
                sector_data = defaultdict(list)
                for stock in selected_stocks:
                    sector = stock.get("sector", "其他")
                    sector_data[sector].append({
                        "name": stock["name"],
                        "price": stock["price"],
                        "change_pct": stock["change_pct"],
                    })

                # 使用选股系统的轮动评分
                sector_scores = {}
                for sector, rotation_data in sector_rotation_scores.items():
                    sector_scores[sector] = {
                        "avg_change": rotation_data["avg_change"],
                        "avg_momentum": rotation_data["avg_momentum"],
                        "avg_rsi": rotation_data["avg_rsi"],
                        "strength": rotation_data["strength_pct"],
                        "score": rotation_data["rotation_score"],
                        "count": rotation_data["total_count"],
                        "rotation_score": rotation_data["rotation_score"],
                        "momentum_score": rotation_data["momentum_score"],
                        "rsi_score": rotation_data["rsi_score"],
                        "trend_score": rotation_data["trend_score"],
                    }

                sorted_sectors = sorted(sector_scores.items(), key=lambda x: x[1]["score"], reverse=True)
                return sorted_sectors, sector_data

        except Exception as e:
            print(f"[行业轮动] 获取选股系统数据失败，使用独立计算: {e}")

    # 如果无法获取选股系统数据，使用独立计算
    print(f"[行业轮动] 使用独立计算")
    sector_data = defaultdict(list)

    # 收集各板块数据
    for name, info in STOCKS.items():
        code = info["code"]
        sector = info["sector"]
        data = get_realtime_data(code)
        if not data:
            continue

        kline = get_kline_data(code, 20)
        if not kline:
            continue

        closes = kline["closes"]

        price = data["price"]
        change_pct = (price - data["prev_close"]) / data["prev_close"] * 100

        # 20日涨跌幅
        momentum_20 = (closes[-1] - closes[0]) / closes[0] * 100 if len(closes) >= 20 else 0

        # RSI
        rsi = calculate_rsi(closes)

        sector_data[sector].append({
            "name": name,
            "price": price,
            "change_pct": change_pct,
            "momentum_20": momentum_20,
            "rsi": rsi,
        })

    # 计算板块指标
    sector_scores = {}
    for sector, stocks in sector_data.items():
        if not stocks:
            continue

        avg_change = np.mean([s["change_pct"] for s in stocks])
        avg_momentum = np.mean([s["momentum_20"] for s in stocks])
        avg_rsi = np.mean([s["rsi"] for s in stocks])

        up_count = sum(1 for s in stocks if s["change_pct"] > 0)
        strength = up_count / len(stocks) * 100

        # 板块得分（简化版，与选股系统保持一致）
        score = (
            (avg_momentum + 50) * 0.4 +
            (avg_change + 10) * 0.3 +
            strength * 0.3
        )

        sector_scores[sector] = {
            "avg_change": avg_change,
            "avg_momentum": avg_momentum,
            "avg_rsi": avg_rsi,
            "strength": strength,
            "score": score,
            "count": len(stocks),
        }

    # 排序
    sorted_sectors = sorted(sector_scores.items(), key=lambda x: x[1]["score"], reverse=True)
    return sorted_sectors, sector_data


# ==================== 量化择时 ====================

def timing_signal(code, name, data, kline):
    """量化择时信号"""
    if not data or not kline:
        return "观望", 0

    closes = kline["closes"]
    highs = kline["highs"]
    lows = kline["lows"]

    price = data["price"]
    rsi = calculate_rsi(closes)
    k, d, j = calculate_kdj(highs, lows, closes)
    dif, dea, trend = calculate_macd(closes)
    position_pct = get_position_pct(price, closes)

    signals = []
    score = 50  # 中性

    # RSI信号
    if rsi <= 30:
        signals.append("RSI超卖")
        score += 20
    elif rsi >= 70:
        signals.append("RSI超买")
        score -= 20

    # KDJ信号
    if k <= 20:
        signals.append("KDJ超卖")
        score += 15
    elif k >= 80:
        signals.append("KDJ超买")
        score -= 15
    elif k > d and d < 50:  # 金叉
        signals.append("KDJ金叉")
        score += 10

    # MACD信号
    if dif > 0 and trend > 0:
        signals.append("MACD多头")
        score += 10
    elif dif < 0 and trend < 0:
        signals.append("MACD空头")
        score -= 10

    # 位置信号
    if position_pct <= 20:
        signals.append("位置低位")
        score += 15
    elif position_pct >= 80:
        signals.append("位置高位")
        score -= 15

    # 综合判断
    if score >= 75:
        return "强烈买入", score
    elif score >= 60:
        return "买入", score
    elif score >= 40:
        return "观望", score
    elif score >= 25:
        return "减持", score
    else:
        return "卖出", score


# ==================== 动态仓位管理 ====================

def dynamic_position():
    """动态仓位管理"""
    # 计算市场整体波动率
    all_changes = []
    for name, info in STOCKS.items():
        data = get_realtime_data(info["code"])
        if data:
            change = (data["price"] - data["prev_close"]) / data["prev_close"]
            all_changes.append(change)

    if not all_changes:
        market_volatility = 0.02
    else:
        market_volatility = np.std(all_changes)

    # 根据市场波动率调整仓位
    if market_volatility < 0.01:
        market_state = "低波动"
        base_position = 0.9  # 高仓位
    elif market_volatility < 0.02:
        market_state = "中波动"
        base_position = 0.7  # 中等仓位
    elif market_volatility < 0.03:
        market_state = "高波动"
        base_position = 0.5  # 低仓位
    else:
        market_state = "极高波动"
        base_position = 0.3  # 极低仓位

    # 板块配置建议
    sector_allocation = {
        "AI算力": 0.25,
        "有色": 0.25,
        "航天": 0.20,
        "PCB": 0.15,
        "银行": 0.10,
        "券商": 0.05,
    }

    # 根据市场状态调整
    if market_state == "高波动":
        sector_allocation["银行"] = 0.25  # 增加防御
        sector_allocation["AI算力"] = 0.15
        sector_allocation["航天"] = 0.15

    return {
        "market_state": market_state,
        "market_volatility": market_volatility,
        "base_position": base_position,
        "sector_allocation": sector_allocation,
    }


# ==================== 事件驱动 ====================

def event_monitor():
    """事件驱动策略"""
    events = []

    for name, info in STOCKS.items():
        code = info["code"]
        data = get_realtime_data(code)
        if not data:
            continue

        kline = get_kline_data(code, 30)
        if not kline:
            continue

        closes = kline["closes"]
        volumes = kline["volumes"]

        price = data["price"]
        change_pct = (price - data["prev_close"]) / data["prev_close"] * 100
        volume = data["volume"]
        avg_volume = np.mean(volumes[-20:]) if len(volumes) >= 20 else volume

        # 事件1: 放量突破
        if len(closes) >= 10:
            high_10 = max(closes[-10:-1])
            if price > high_10 and volume > avg_volume * 1.5:
                events.append({
                    "stock": name,
                    "code": code,
                    "event": "放量突破",
                    "price": price,
                    "volume_ratio": volume / avg_volume,
                })

        # 事件2: 暴涨
        if change_pct > 5:
            events.append({
                "stock": name,
                "code": code,
                "event": "暴涨",
                "change_pct": change_pct,
            })

        # 事件3: 暴跌
        if change_pct < -5:
            events.append({
                "stock": name,
                "code": code,
                "event": "暴跌",
                "change_pct": change_pct,
            })

        # 事件4: 涨停/跌停
        if change_pct >= 9.9:
            events.append({
                "stock": name,
                "code": code,
                "event": "涨停",
                "price": price,
            })
        elif change_pct <= -9.9:
            events.append({
                "stock": name,
                "code": code,
                "event": "跌停",
                "price": price,
            })

        # 事件5: RSI极值
        rsi = calculate_rsi(closes)
        if rsi <= 20:
            events.append({
                "stock": name,
                "code": code,
                "event": "RSI极度超卖",
                "rsi": rsi,
            })
        elif rsi >= 80:
            events.append({
                "stock": name,
                "code": code,
                "event": "RSI极度超买",
                "rsi": rsi,
            })

    return events


# ==================== 生成报告 ====================

def generate_quant_report():
    """生成量化分析报告"""
    now = datetime.datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%H:%M")

    lines = []
    lines.append("【量化分析报告】")
    lines.append(f"{date_str} {time_str}")
    lines.append("")

    # 1. 多因子选股（优先使用选股系统数据）
    lines.append("【多因子选股】")
    lines.append("")

    # 尝试从选股系统获取数据
    selected_stocks = get_selected_stocks_from_selector()

    if selected_stocks:
        lines.append(f"（数据来源：智能选股系统）")
        lines.append("")
        lines.append("综合评分 前10名")
        lines.append("-" * 20)

        for i, stock in enumerate(selected_stocks[:10], 1):
            lines.append(f"{i}.{stock['name']}")
            lines.append(f"{stock['code']}")
            lines.append(f"评分{stock['score']:.0f}")
            lines.append(f"现价{stock['price']:.2f}")
            lines.append(f"今日{stock['change_pct']:+.2f}%")
            lines.append("")
    else:
        # 如果无法获取选股系统数据，使用独立计算
        lines.append(f"（数据来源：独立计算）")
        lines.append("")

        multi_factor = multi_factor_selection()
        top10 = multi_factor[:10]

        lines.append("综合评分 前10名")
        lines.append("-" * 20)

        for i, (name, data) in enumerate(top10, 1):
            lines.append(f"{i}.{name}")
            lines.append(f"{data['code']}")
            lines.append(f"评分{data['score']:.0f}")
            lines.append(f"现价{data['price']:.2f}")
            lines.append(f"今日{data['change_pct']:+.2f}%")
            lines.append("")

    # 2. 行业轮动（增强版）
    lines.append("")
    lines.append("【行业轮动】")
    lines.append("")

    rotation, sector_detail = sector_rotation(use_selector_data=True)

    lines.append("板块强弱排名（含轮动评分）")
    lines.append("-" * 20)

    for i, (sector, data) in enumerate(rotation, 1):
        lines.append(f"{i}.{sector}")
        lines.append(f"今日{data['avg_change']:+.2f}%")
        lines.append(f"20日{data['avg_momentum']:+.2f}%")
        lines.append(f"强度{data['strength']:.0f}%")

        # 如果有详细的轮动评分，显示
        if "rotation_score" in data:
            lines.append(f"轮动评分{data['rotation_score']:.0f}/15")
            lines.append(f"  动量{data['momentum_score']}/5 | RSI{data['rsi_score']}/5 | 趋势{data['trend_score']}/5")
        else:
            lines.append(f"得分{data['score']:.0f}")

        lines.append("")

    # 轮动建议（增强版）
    if rotation:
        top_sector = rotation[0][0]
        weak_sector = rotation[-1][0]

        lines.append("【轮动建议】")
        lines.append(f"增持：{top_sector}")

        # 显示强势板块理由
        top_data = rotation[0][1]
        if "rotation_score" in top_data:
            lines.append(f"  轮动评分{top_data['rotation_score']}/15")
            lines.append(f"  20日动量{top_data['avg_momentum']:+.2f}%，上涨占比{top_data['strength']:.0f}%")
        else:
            lines.append(f"  综合得分{top_data['score']:.0f}分")

        lines.append(f"减持：{weak_sector}")

        # 显示弱势板块理由
        weak_data = rotation[-1][1]
        if "rotation_score" in weak_data:
            lines.append(f"  轮动评分{weak_data['rotation_score']}/15")
            lines.append(f"  20日动量{weak_data['avg_momentum']:+.2f}%，上涨占比{weak_data['strength']:.0f}%")
        else:
            lines.append(f"  综合得分{weak_data['score']:.0f}分")

        lines.append("")

    # 3. 量化择时
    lines.append("")
    lines.append("【量化择时】")
    lines.append("")

    buy_signals = []
    sell_signals = []

    for name, info in STOCKS.items():
        if info["sector"] not in ["AI算力", "有色", "航天"]:
            continue
        data = get_realtime_data(info["code"])
        kline = get_kline_data(info["code"], 60)
        signal, score = timing_signal(info["code"], name, data, kline)
        if signal in ["强烈买入", "买入"]:
            buy_signals.append((name, info["code"], signal, score, data["price"] if data else 0))
        elif signal in ["卖出", "减持"]:
            sell_signals.append((name, info["code"], signal, score, data["price"] if data else 0))

    if buy_signals:
        lines.append("买入信号")
        for name, code, signal, score, price in buy_signals[:5]:
            lines.append(f"{name} {code}")
            lines.append(f"{signal} {score:.0f}分")
            lines.append(f"{price:.2f}元")
        lines.append("")

    if sell_signals:
        lines.append("卖出信号")
        for name, code, signal, score, price in sell_signals[:5]:
            lines.append(f"{name} {code}")
            lines.append(f"{signal} {score:.0f}分")
        lines.append("")

    # 4. 动态仓位
    lines.append("")
    lines.append("【动态仓位】")
    lines.append("")

    pos_info = dynamic_position()

    lines.append(f"市场状态")
    lines.append(f"{pos_info['market_state']}")
    lines.append(f"波动率{pos_info['market_volatility']*100:.2f}%")
    lines.append(f"建议仓位{pos_info['base_position']*100:.0f}%")
    lines.append("")

    lines.append("板块配置")
    for sector, weight in pos_info["sector_allocation"].items():
        lines.append(f"{sector}{weight*100:.0f}%")
    lines.append("")

    # 5. 事件驱动
    lines.append("")
    lines.append("【事件监控】")
    lines.append("")

    events = event_monitor()

    if events:
        for event in events[:10]:
            lines.append(f"{event['stock']}")
            lines.append(f"{event['event']}")
            if "price" in event:
                lines.append(f"{event['price']:.2f}元")
            if "change_pct" in event:
                lines.append(f"{event['change_pct']:+.2f}%")
            lines.append("")
    else:
        lines.append("暂无重要事件")
        lines.append("")

    lines.append("=" * 20)
    lines.append("")
    lines.append(f"报告时间{date_str}{time_str}")

    return "\n".join(lines)


def main():
    """主函数"""
    report = generate_quant_report()

    api_url = f"https://sctapi.ftqq.com/{SERVERCHAN_KEY}.send"
    response = requests.post(
        api_url,
        data={"title": "【量化分析报告】", "desp": report},
        timeout=10
    )

    result = response.json()
    if result.get("code") == 0:
        print(f"[{datetime.datetime.now()}] 量化分析报告发送成功")
    else:
        print(f"[{datetime.datetime.now()}] 发送失败: {result}")

    return result


if __name__ == "__main__":
    main()
