#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
策略回测分析工具
通用减仓策略回测，支持任意股票代码
"""

import sys
import os
# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
import numpy as np
from datetime import datetime, timedelta
import matplotlib.pyplot as plt
import matplotlib
import argparse
import sqlite3
from config_loader import get_config

matplotlib.use('Agg')
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
plt.rcParams['axes.unicode_minus'] = False

# 获取配置
config = get_config()
DB_FILE = config.get_db_file()


def get_stock_info(stock_name_or_code):
    """从数据库或配置中获取股票信息"""
    # 先尝试从持仓配置中查找
    holdings = config.get_holdings()
    for name, info in holdings.items():
        if stock_name_or_code == name or stock_name_or_code == info["code"]:
            return {
                "name": name,
                "code": info["code"],
                "cost": info.get("cost", 0),
                "shares": info.get("shares", 0)
            }

    # 再尝试从候选配置中查找
    candidates = config.get_candidates()
    for name, info in candidates.items():
        if stock_name_or_code == name or stock_name_or_code == info["code"]:
            return {
                "name": name,
                "code": info["code"],
                "cost": 0,
                "shares": 0
            }

    # 最后从数据库中查找
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT code, name, sector FROM stock_list WHERE code = ? OR name = ?",
                (stock_name_or_code, stock_name_or_code)
            )
            row = cursor.fetchone()
            if row:
                return {
                    "name": row["name"],
                    "code": row["code"],
                    "cost": 0,
                    "shares": 0
                }
    except Exception as e:
        print(f"[警告] 从数据库获取股票失败: {e}")

    # 如果直接输入的是股票代码，返回默认值
    if stock_name_or_code.startswith(("sh", "sz")):
        return {
            "name": "未知股票",
            "code": stock_name_or_code,
            "cost": 0,
            "shares": 0
        }

    return None


class BacktestEngine:
    """回测引擎"""

    def __init__(self):
        self.cash = 100000  # 初始资金10万
        self.shares = 0     # 持股数
        self.cost_price = 0  # 成本价
        self.position_value = 0  # 持仓市值

    def get_kline_data(self, stock_code, days=1000):
        """获取历史K线数据"""
        try:
            url = "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get"
            params = {"param": f"{stock_code},day,,,{days},qfq", "type": "rtjson"}
            response = requests.get(url, params=params, timeout=15)

            if response.status_code != 200:
                return None

            result = response.json()
            if 'data' not in result or stock_code not in result['data']:
                return None

            klines = result['data'][stock_code]['qfqday']

            data = {
                'dates': [k[0] for k in klines],
                'opens': [float(k[1]) for k in klines],
                'highs': [float(k[3]) for k in klines],
                'lows': [float(k[4]) for k in klines],
                'closes': [float(k[2]) for k in klines],
                'volumes': [float(k[5]) for k in klines],
            }

            return data
        except Exception as e:
            print(f"获取K线数据失败: {e}")
            return None

    def backtest_reduce_strategy(self, stock_code, buy_price=0,
                                   reduce_start=0, reduce_end=0,
                                   reduce_ratio=0.20, hold_days=252):
        """
        回测减仓策略

        策略描述:
        1. 以买入价建仓
        2. 价格首次进入减仓区间时，减仓指定比例
        3. 持有剩余仓位直到卖出或到期
        """
        kline = self.get_kline_data(stock_code, days=1000)
        if not kline:
            return None

        closes = kline['closes']
        highs = kline['highs']
        lows = kline['lows']
        dates = kline['dates']

        # 模拟建仓（使用买入价或历史第一天的收盘价）
        if buy_price <= 0:
            buy_price = closes[0]

        self.shares = self.cash / buy_price
        self.cost_price = buy_price
        self.cash = 0

        trades = []  # 交易记录
        position = 1.0  # 仓位比例（1.0=满仓）
        reduced = False  # 是否已减仓

        for i, (date, high, low, close) in enumerate(zip(dates, highs, lows, closes)):
            # 检查是否达到减仓条件
            if not reduced and reduce_start > 0 and high >= reduce_start:
                # 价格触及或超过减仓区间
                actual_price = max(reduce_start, min(high, reduce_end if reduce_end > reduce_start else high))
                sell_shares = self.shares * reduce_ratio
                sell_amount = sell_shares * actual_price

                self.cash += sell_amount
                self.shares -= sell_shares
                position = (self.shares * buy_price) / (self.cash + self.shares * close)
                reduced = True

                trades.append({
                    'date': date,
                    'type': '减仓',
                    'price': actual_price,
                    'ratio': reduce_ratio,
                    'shares': sell_shares,
                    'amount': sell_amount,
                    'position': position
                })

            # 记录每日持仓
            current_value = self.cash + self.shares * close

            # 记录最终状态
            if i == len(closes) - 1:
                self.position_value = current_value

        return {
            'trades': trades,
            'start_value': self.cash + self.shares * closes[0],
            'end_value': self.position_value,
            'return': (self.position_value - buy_price * (self.cash / buy_price + self.shares)) / (self.cash + self.shares * buy_price) if buy_price > 0 else 0,
            'kline': kline,
            'buy_price': buy_price
        }


def analyze_strategy_performance(result, stock_name, buy_price=0, reduce_start=0, reduce_end=0):
    """分析策略表现"""
    if not result:
        return None

    kline = result['kline']
    closes = kline['closes']
    dates = kline['dates']
    trades = result['trades']

    start_value = result['start_value']
    end_value = result['end_value']
    total_return = result['return']
    actual_buy_price = result.get('buy_price', buy_price)

    start_date = dates[0]
    end_date = dates[-1]

    # 计算买入持有收益（基准）
    buy_hold_return = (closes[-1] - actual_buy_price) / actual_buy_price

    print("=" * 60)
    print(f"【策略回测报告 - {stock_name}】")
    print("=" * 60)
    print()
    print("【策略描述】")
    print(f"  股票代码: {result.get('code', 'N/A')}")
    print(f"  买入价: {actual_buy_price:.2f}元")

    if reduce_start > 0 and reduce_end > 0:
        print(f"  减仓区间: {reduce_start}-{reduce_end}元")
        print(f"  减仓比例: 20%")
    else:
        print(f"  减仓策略: 未启用")

    print(f"  回测期间: {start_date} 至 {end_date}")
    print(f"  数据天数: {len(dates)}天")
    print()

    print("【交易记录】")
    if trades:
        for i, trade in enumerate(trades):
            print(f"  {i+1}. {trade['date']}")
            print(f"     操作: 减仓 {trade['ratio']*100:.0f}%")
            print(f"     价格: {trade['price']:.2f}元")
            print(f"     套现: {trade['amount']/10000:.2f}万元")
            print(f"     剩余仓位: {trade['position']*100:.0f}%")
            print()
    else:
        if reduce_start > 0:
            print(f"  未触发减仓条件（价格未达到{reduce_start}元）")
        else:
            print("  未配置减仓策略")
        print()

    print("【收益对比】")
    print(f"  期初资金: {start_value/10000:.2f}万元")
    print(f"  期末资金: {end_value/10000:.2f}万元")
    print(f"  策略收益: {total_return*100:+.2f}%")
    print(f"  买入持有: {buy_hold_return*100:+.2f}%")
    print()

    # 判断策略优劣
    if total_return > buy_hold_return:
        outperformance = total_return - buy_hold_return
        print("  [结论] 策略跑赢买入持有")
        print(f"  超额收益: {outperformance*100:+.2f}%")
    else:
        underperformance = total_return - buy_hold_return
        print("  [结论] 策略跑输买入持有")
        print(f"  机会成本: {underperformance*100:+.2f}%")
    print()

    # 统计价格历史分布
    print("【历史价格分布】")
    print(f"  最高价: {max(closes):.2f}元")
    print(f"  最低价: {min(closes):.2f}元")
    print(f"  平均价: {np.mean(closes):.2f}元")
    print(f"  中位数: {np.median(closes):.2f}元")

    # 价格区间统计
    if reduce_start > 0:
        price_ranges = [
            (reduce_start - 5, reduce_start, f"{reduce_start-5}-{reduce_start}元区间"),
            (reduce_start, reduce_end, f"{reduce_start}-{reduce_end}元区间 [减仓区]"),
            (reduce_end, reduce_end + 5, f"{reduce_end}-{reduce_end+5}元区间"),
            (reduce_end + 5, 9999, f"{reduce_end+5}元以上")
        ]

        print()
        print("  价格区间   天数   占比")
        print("  --------   ----   ----")
        for low, high, name in price_ranges:
            if high == 9999:
                count = sum(1 for c in closes if c >= low)
            else:
                count = sum(1 for c in closes if low <= c < high)
            pct = count / len(closes) * 100
            print(f"  {name:16s} {count:3d}天    {pct:5.1f}%")

    print()
    print("=" * 60)

    return result


def main():
    """主函数，支持命令行参数"""
    parser = argparse.ArgumentParser(description='股票减仓策略回测工具')
    parser.add_argument('stock', nargs='?', help='股票名称或代码（如：景旺电子 或 sh603228）')
    parser.add_argument('--buy-price', type=float, default=0, help='买入价格（默认从配置获取）')
    parser.add_argument('--reduce-start', type=float, default=0, help='减仓价格区间下限')
    parser.add_argument('--reduce-end', type=float, default=0, help='减仓价格区间上限')
    parser.add_argument('--reduce-ratio', type=float, default=0.20, help='减仓比例（默认20%%）')

    args = parser.parse_args()

    # 如果没有指定股票，列出可用持仓股
    if not args.stock:
        holdings = config.get_holdings()
        if holdings:
            print("=" * 60)
            print("可用持仓股票：")
            print("=" * 60)
            for name, info in holdings.items():
                print(f"  {name} ({info['code']}) - 成本: {info.get('cost', 0):.2f}元")
            print()
            print("使用方法: python backtest_strategy.py <股票名称或代码>")
            print("示例: python backtest_strategy.py 景旺电子")
            print("      python backtest_strategy.py sh603228 --reduce-start 65 --reduce-end 68")
        else:
            print("未找到持仓配置，请在 config.ini 中配置 [Holding]")

        # 同时列出数据库中的股票
        try:
            with sqlite3.connect(DB_FILE) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute("SELECT code, name, sector FROM stock_list LIMIT 20")
                stocks = cursor.fetchall()
                if stocks:
                    print()
                    print("=" * 60)
                    print("数据库中的部分股票：")
                    print("=" * 60)
                    for row in stocks:
                        print(f"  {row['name']} ({row['code']}) - {row['sector']}")
                    print("  ...（更多股票请查询数据库）")
        except Exception:
            pass

        return

    # 获取股票信息
    stock_info = get_stock_info(args.stock)
    if not stock_info:
        print(f"错误: 未找到股票 '{args.stock}'")
        print("请检查股票名称或代码，或在 config.ini 中配置")
        return

    stock_name = stock_info["name"]
    stock_code = stock_info["code"]

    # 获取买入价格（命令行 > 配置 > 0）
    buy_price = args.buy_price
    if buy_price <= 0:
        buy_price = stock_info.get("cost", 0)

    # 获取减仓参数
    reduce_start = args.reduce_start
    reduce_end = args.reduce_end
    reduce_ratio = args.reduce_ratio

    backtest = BacktestEngine()

    print(f"正在获取 {stock_name}({stock_code}) 历史数据...")
    print()

    result = backtest.backtest_reduce_strategy(
        stock_code=stock_code,
        buy_price=buy_price,
        reduce_start=reduce_start,
        reduce_end=reduce_end,
        reduce_ratio=reduce_ratio
    )

    # 保存股票代码到结果中
    if result:
        result['code'] = stock_code
        analyze_strategy_performance(
            result,
            stock_name,
            buy_price,
            reduce_start,
            reduce_end
        )
    else:
        print("获取数据失败，请稍后重试")


if __name__ == "__main__":
    main()
