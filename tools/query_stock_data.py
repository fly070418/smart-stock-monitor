#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票历史数据查询工具
从SQLite数据库查询历史行情
"""

import sys
import os
# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sqlite3
import datetime
from pathlib import Path
from config_loader import get_config

# ==================== 配置 ====================

config = get_config()
DB_FILE = config.get_db_file()

# 从配置读取股票列表
STOCKS = {}
holdings = config.get_holdings()
candidates = config.get_candidates()

# 添加持仓股票
for name, info in holdings.items():
    STOCKS[name] = info["code"]

# 添加候选股票
for name, info in candidates.items():
    if name not in STOCKS:
        STOCKS[name] = info["code"]

# 如果配置为空，使用示例数据
if not STOCKS:
    STOCKS = {
        "示例股票A": "sh600000",
        "示例股票B": "sz000001",
    }
    print("[提示] 未配置股票，使用示例数据。请在 config.ini 中配置 [Holding] 和 [Candidates]")


# ==================== 数据查询 ====================

def get_daily_data(name, code, days=30):
    """获取日线数据"""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT date, open, high, low, close, volume
                FROM stock_daily
                WHERE code = ?
                ORDER BY date DESC
                LIMIT ?
            """, (code, days))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    except Exception as e:
        return []

def get_indicators(name, code, days=30):
    """获取指标数据"""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT date, rsi, macd_dif, macd_dea, macd_hist,
                       kdj_k, kdj_d, kdj_j, ma5, ma10, ma20, ma60,
                       position_pct, volume_ratio, amplitude, change_pct
                FROM stock_indicators
                WHERE code = ?
                ORDER BY date DESC
                LIMIT ?
            """, (code, days))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    except Exception as e:
        return []


def get_realtime_data(name, code, minutes=60):
    """获取实时数据（分钟级）"""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT datetime, price, change_pct, volume
                FROM stock_realtime
                WHERE code = ?
                ORDER BY datetime DESC
                LIMIT ?
            """, (code, minutes))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    except Exception as e:
        print(f"查询失败: {e}")
        return []


def get_signals(name, code, days=7):
    """获取历史信号"""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT datetime, signal_type, score, rsi, macd, kdj_k, position_pct, reason
                FROM stock_signals
                WHERE code = ?
                ORDER BY datetime DESC
                LIMIT ?
            """, (code, days))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    except Exception as e:
        print(f"查询失败: {e}")
        return []


def get_db_stats():
    """获取数据库统计"""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            stats = {}

            cursor = conn.execute("SELECT COUNT(*) FROM stock_daily")
            stats["daily_count"] = cursor.fetchone()[0]

            cursor = conn.execute("SELECT COUNT(DISTINCT code) FROM stock_daily")
            stats["stock_count"] = cursor.fetchone()[0]

            cursor = conn.execute("SELECT MIN(date), MAX(date) FROM stock_daily")
            stats["date_range"] = cursor.fetchone()

            cursor = conn.execute("SELECT COUNT(*) FROM stock_indicators")
            stats["indicator_count"] = cursor.fetchone()[0]

            file_size = Path(DB_FILE).stat().st_size / 1024
            stats["file_size_kb"] = f"{file_size:.1f}"

            return stats
    except Exception as e:
        return {}


def show_stock_summary(name, code):
    """显示股票摘要"""
    print(f"\n{'='*50}")
    print(f" {name} ({code}) ".center(46))
    print(f"{'='*50}")

    # 最新日线
    daily = get_daily_data(name, code, 10)
    if daily:
        print(f"\n【最近10天】")
        for row in daily[::-1]:
            date = row["date"][5:]
            change = ((row["close"] - row["open"]) / row["open"] * 100)
            symbol = "+" if change >= 0 else ""
            print(f"  {date}  开{row['open']:.2f}  高{row['high']:.2f}  低{row['low']:.2f}  收{row['close']:.2f}  ({symbol}{change:.2f}%)")

    # 最新指标
    indicators = get_indicators(name, code, 5)
    if indicators:
        latest = indicators[0]
        print(f"\n【最新指标】{latest['date']}")
        print(f"  RSI: {latest['rsi']:.1f}")
        print(f"  MACD: {latest['macd_dif']:.4f}")
        print(f"  KDJ: K={latest['kdj_k']:.1f} D={latest['kdj_d']:.1f} J={latest['kdj_j']:.1f}")
        print(f"  均线: MA5={latest['ma5']:.2f} MA10={latest['ma10']:.2f} MA20={latest['ma20']:.2f}")
        print(f"  位置: {latest['position_pct']:.1f}%")
        print(f"  振幅: {latest['amplitude']:.2f}%")


def export_to_csv(name, code, days=30):
    """导出到CSV"""
    data = get_daily_data(name, code, days)
    if not data:
        print("无数据")
        return

    filename = f"data/{code}_历史数据.csv"
    with open(filename, "w", encoding="utf-8-sig") as f:
        f.write("日期,开盘,最高,最低,收盘,成交量\n")
        for row in data[::-1]:
            f.write(f"{row['date']},{row['open']},{row['high']},{row['low']},{row['close']},{row['volume']}\n")
    print(f"已导出: {filename}")


def list_all_stocks():
    """列出所有配置的股票"""
    print(f"\n【已配置股票】({len(STOCKS)}只)")
    for name, code in STOCKS.items():
        holding_tag = " [持仓]" if name in holdings else ""
        print(f"  {name} ({code}){holding_tag}")


# ==================== 主程序 ====================

if __name__ == "__main__":
    print("=" * 50)
    print(" 股票历史数据查询 ".center(40))
    print("=" * 50)

    # 显示数据库统计
    stats = get_db_stats()
    print(f"\n【数据库统计】")
    print(f"  日线记录: {stats.get('daily_count', 0)}条")
    print(f"  指标记录: {stats.get('indicator_count', 0)}条")
    print(f"  股票数量: {stats.get('stock_count', 0)}只")
    print(f"  时间范围: {stats.get('date_range', ('-', '-'))[0]} ~ {stats.get('date_range', ('-', '-'))[1]}")
    print(f"  文件大小: {stats.get('file_size_kb', 'N/A')}KB")

    # 如果有参数，查询指定股票
    if len(sys.argv) > 1:
        name = sys.argv[1]
        if name in STOCKS:
            show_stock_summary(name, STOCKS[name])
        else:
            print(f"未找到股票: {name}")
            list_all_stocks()
    else:
        # 显示所有持仓
        if holdings:
            print(f"\n【当前持仓】({len(holdings)}只)")
            for name, info in holdings.items():
                code = info["code"]
                data = get_daily_data(name, code, 1)
                if data:
                    latest = data[0]
                    change = ((latest["close"] - latest["open"]) / latest["open"] * 100)
                    cost = info.get("cost", 0)
                    cost_profit = ((latest["close"] - cost) / cost * 100) if cost > 0 else 0
                    print(f"  {name}: {latest['close']:.2f}元 ({change:+.2f}%) | 成本{cost:.2f} 盈亏{cost_profit:+.2f}%")
        else:
            print(f"\n【当前持仓】未配置")
            list_all_stocks()

    print("\n" + "=" * 50)
    print(" 使用方法: python query_stock_data.py 股票名称 ".center(40))
    print("=" * 50)
