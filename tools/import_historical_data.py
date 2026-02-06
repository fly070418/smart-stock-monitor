#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票历史数据导入工具
获取所有关注股票的历史数据并计算所有指标，存入SQLite
"""

import sys
import os
# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
import sqlite3
import datetime
import time
import numpy as np
from pathlib import Path
from config_loader import get_config

# =================== 配置 ===================

config = get_config()
DB_FILE = config.get_db_file()

# 合并持仓股票和候选股票池
STOCKS = {}
holdings = config.get_holdings()
candidates = config.get_candidates()

# 添加持仓股票
for name, info in holdings.items():
    STOCKS[name] = {
        "code": info["code"],
        "sector": "持仓",
        "cost": info.get("cost", 0)
    }

# 添加候选股票
for name, info in candidates.items():
    if name not in STOCKS:  # 避免重复
        STOCKS[name] = {
            "code": info["code"],
            "sector": info["sector"]
        }

# 如果配置为空，使用示例数据
if not STOCKS:
    STOCKS = {
        "示例股票A": {"code": "sh600000", "sector": "金融"},
        "示例股票B": {"code": "sz000001", "sector": "科技"},
    }
    print("[提示] 未配置股票，使用示例数据。请在 config.ini 中配置 [Holding] 和 [Candidates]")

# 获取历史天数（约3年交易日）
HISTORICAL_DAYS = 800


# =================== 数据库操作 ===================

class StockDatabase:
    def __init__(self, db_file):
        self.db_file = db_file
        self._init_tables()

    def _init_tables(self):
        """初始化表结构"""
        with sqlite3.connect(self.db_file) as conn:
            # 日线数据表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS stock_daily (
                    code TEXT NOT NULL,
                    name TEXT NOT NULL,
                    date TEXT NOT NULL,
                    open REAL,
                    high REAL,
                    low REAL,
                    close REAL,
                    volume REAL,
                    amount REAL,
                    turnover REAL,
                    created_at TEXT,
                    PRIMARY KEY (code, date)
                )
            """)

            # 指标数据表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS stock_indicators (
                    code TEXT NOT NULL,
                    name TEXT NOT NULL,
                    date TEXT NOT NULL,
                    rsi REAL,
                    macd_dif REAL,
                    macd_dea REAL,
                    macd_hist REAL,
                    kdj_k REAL,
                    kdj_d REAL,
                    kdj_j REAL,
                    ma5 REAL,
                    ma10 REAL,
                    ma20 REAL,
                    ma60 REAL,
                    position_pct REAL,
                    volume_ratio REAL,
                    amplitude REAL,
                    change_pct REAL,
                    created_at TEXT,
                    PRIMARY KEY (code, date)
                )
            """)

            # 创建索引
            conn.execute("CREATE INDEX IF NOT EXISTS idx_daily_code_date ON stock_daily(code, date)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_indicators_code_date ON stock_indicators(code, date)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_daily_date ON stock_daily(date)")

            conn.commit()

    def save_daily_data(self, code, name, date, open_price, high, low, close, volume, amount=None):
        """保存日线数据"""
        try:
            with sqlite3.connect(self.db_file) as conn:
                conn.execute("""
                    INSERT OR REPLACE INTO stock_daily
                    (code, name, date, open, high, low, close, volume, amount, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (code, name, date, open_price, high, low, close, volume, amount, datetime.datetime.now().isoformat()))
                conn.commit()
                return True
        except Exception as e:
            print(f"  保存日线失败: {e}")
            return False

    def save_indicators(self, code, name, date, rsi, macd_dif, macd_dea, macd_hist,
                        kdj_k, kdj_d, kdj_j, ma5, ma10, ma20, ma60,
                        position_pct, volume_ratio, amplitude, change_pct):
        """保存指标数据"""
        try:
            with sqlite3.connect(self.db_file) as conn:
                conn.execute("""
                    INSERT OR REPLACE INTO stock_indicators
                    (code, name, date, rsi, macd_dif, macd_dea, macd_hist,
                     kdj_k, kdj_d, kdj_j, ma5, ma10, ma20, ma60,
                     position_pct, volume_ratio, amplitude, change_pct, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (code, name, date, rsi, macd_dif, macd_dea, macd_hist,
                      kdj_k, kdj_d, kdj_j, ma5, ma10, ma20, ma60,
                      position_pct, volume_ratio, amplitude, change_pct, datetime.datetime.now().isoformat()))
                conn.commit()
                return True
        except Exception as e:
            print(f"  保存指标失败: {e}")
            return False

    def get_existing_dates(self, code):
        """获取已存在的日期"""
        try:
            with sqlite3.connect(self.db_file) as conn:
                cursor = conn.execute("SELECT date FROM stock_daily WHERE code = ? ORDER BY date", (code,))
                return set(row[0] for row in cursor)
        except:
            return set()

    def get_stats(self):
        """获取统计信息"""
        try:
            with sqlite3.connect(self.db_file) as conn:
                cursor = conn.execute("SELECT COUNT(*) FROM stock_daily")
                daily_count = cursor.fetchone()[0]

                cursor = conn.execute("SELECT COUNT(DISTINCT code) FROM stock_daily")
                stock_count = cursor.fetchone()[0]

                cursor = conn.execute("SELECT COUNT(*) FROM stock_indicators")
                indicator_count = cursor.fetchone()[0]

                cursor = conn.execute("SELECT MIN(date), MAX(date) FROM stock_daily")
                min_date, max_date = cursor.fetchone()

                file_size = Path(self.db_file).stat().st_size / 1024

                return {
                    "daily_records": daily_count,
                    "indicator_records": indicator_count,
                    "stocks": stock_count,
                    "date_range": f"{min_date} ~ {max_date}" if min_date else "无数据",
                    "file_size": f"{file_size:.1f}KB"
                }
        except Exception as e:
            return {"error": str(e)}


# =================== 技术指标计算 ===================

class IndicatorsCalculator:
    """技术指标计算器"""

    @staticmethod
    def rsi(closes, period=14):
        """计算RSI"""
        if len(closes) < period + 1:
            return None
        gains = []
        losses = []
        for i in range(1, len(closes)):
            change = closes[i] - closes[i-1]
            gains.append(max(change, 0))
            losses.append(max(-change, 0))

        avg_gain = np.mean(gains[-period:]) if len(gains) >= period else np.mean(gains)
        avg_loss = np.mean(losses[-period:]) if len(losses) >= period else np.mean(losses)

        if avg_loss == 0:
            return 100
        rs = avg_gain / avg_loss
        return round(100 - (100 / (1 + rs)), 2)

    @staticmethod
    def macd(closes, fast=12, slow=26, signal=9):
        """计算MACD"""
        if len(closes) < slow:
            return None, None, None

        # 简化版EMA计算
        def ema(data, period):
            return data[-period:] if len(data) >= period else data

        ema_fast = np.mean(ema(closes, fast))
        ema_slow = np.mean(ema(closes, slow))
        dif = ema_fast - ema_slow
        dea = dif * 0.8  # 简化
        hist = (dif - dea) * 2

        return round(dif, 4), round(dea, 4), round(hist, 4)

    @staticmethod
    def kdj(highs, lows, closes, n=9):
        """计算KDJ"""
        if len(closes) < n:
            return None, None, None

        recent_high = max(highs[-n:])
        recent_low = min(lows[-n:])

        if recent_high == recent_low:
            return 50, 50, 50

        rsv = (closes[-1] - recent_low) / (recent_high - recent_low) * 100
        k = (2/3) * 50 + (1/3) * rsv
        d = (2/3) * 50 + (1/3) * k
        j = 3 * k - 2 * d

        return round(k, 2), round(d, 2), round(j, 2)

    @staticmethod
    def ma(data, period):
        """计算均线"""
        if len(data) < period:
            return None
        return round(np.mean(data[-period:]), 2)

    @staticmethod
    def position_pct(price, highs, lows, period=60):
        """计算位置百分比"""
        if len(highs) < period:
            period = len(highs)
        if period == 0:
            return 50
        high_period = max(highs[-period:])
        low_period = min(lows[-period:])
        if high_period == low_period:
            return 50
        return round((price - low_period) / (high_period - low_period) * 100, 1)

    @staticmethod
    def volume_ratio(volume, volumes):
        """计算量比"""
        if len(volumes) < 5:
            return 1
        avg_volume = np.mean(volumes[-5:])
        return round(volume / avg_volume, 2) if avg_volume > 0 else 1

    @staticmethod
    def amplitude(open_price, high, low):
        """计算振幅"""
        if open_price == 0:
            return 0
        return round((high - low) / open_price * 100, 2)


# =================== 数据获取 ===================

def get_historical_kline(code, days=HISTORICAL_DAYS):
    """获取历史K线数据"""
    try:
        url = "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get"
        params = {"param": f"{code},day,,,{days},qfq", "type": "rtjson"}
        resp = requests.get(url, params=params, timeout=15)

        if resp.status_code == 200:
            result = resp.json()
            if "data" in result and code in result["data"]:
                klines = result["data"][code]["qfqday"]
                if klines and isinstance(klines, list):
                    # 数据格式: [日期, 开, 收, 高, 低, 量, {}, 换手, 额, ""]
                    return {
                        "dates": [str(k[0]) for k in klines],
                        "opens": [float(k[1]) if k[1] else 0 for k in klines],
                        "closes": [float(k[2]) if k[2] else 0 for k in klines],
                        "highs": [float(k[3]) if k[3] else 0 for k in klines],
                        "lows": [float(k[4]) if k[4] else 0 for k in klines],
                        "volumes": [float(k[5]) if k[5] else 0 for k in klines],
                        "amounts": [float(k[8]) if len(k) > 8 and k[8] else 0 for k in klines],
                    }
    except Exception as e:
        print(f"  获取数据失败: {e}")
    return None


# =================== 导入主程序 ===================

def import_stock_data(name, code, db, calculator, progress_callback=None):
    """导入单只股票数据"""
    print(f"\n{name} ({code})")

    # 获取历史数据
    kline = get_historical_kline(code)
    if not kline:
        print(f"  [X] 获取数据失败")
        return False

    dates = kline["dates"]
    opens = kline["opens"]
    closes = kline["closes"]
    highs = kline["highs"]
    lows = kline["lows"]
    volumes = kline["volumes"]
    amounts = kline["amounts"]

    total = len(dates)
    print(f"  获取{total}天数据")

    # 获取已存在的日期
    existing_dates = db.get_existing_dates(code)
    new_count = 0

    # 逐日处理
    for i in range(len(dates)):
        date = dates[i]
        if date in existing_dates and i < len(dates) - 1:  # 跳过已存在的（除了今天可能更新）
            continue

        open_price = opens[i]
        close = closes[i]
        high = highs[i]
        low = lows[i]
        volume = volumes[i]
        amount = amounts[i]

        # 保存日线
        db.save_daily_data(code, name, date, open_price, high, low, close, volume, amount)

        # 计算指标（需要足够的历史数据）
        if i >= 26:  # 至少需要26天计算MACD
            hist_closes = closes[:i+1]
            hist_highs = highs[:i+1]
            hist_lows = lows[:i+1]
            hist_volumes = volumes[:i+1]

            # 计算所有指标
            rsi = calculator.rsi(hist_closes)
            macd_dif, macd_dea, macd_hist = calculator.macd(hist_closes)
            kdj_k, kdj_d, kdj_j = calculator.kdj(hist_highs, hist_lows, hist_closes)
            ma5 = calculator.ma(hist_closes, 5)
            ma10 = calculator.ma(hist_closes, 10)
            ma20 = calculator.ma(hist_closes, 20)
            ma60 = calculator.ma(hist_closes, 60)
            position_pct = calculator.position_pct(close, hist_highs, hist_lows)
            vol_ratio = calculator.volume_ratio(volume, hist_volumes)
            amplitude = calculator.amplitude(open_price, high, low)

            # 计算涨跌幅
            change_pct = 0
            if i > 0:
                change_pct = round((close - closes[i-1]) / closes[i-1] * 100, 2)

            # 保存指标
            db.save_indicators(code, name, date, rsi, macd_dif, macd_dea, macd_hist,
                              kdj_k, kdj_d, kdj_j, ma5, ma10, ma20, ma60,
                              position_pct, vol_ratio, amplitude, change_pct)

        new_count += 1

        # 进度回调
        if progress_callback and i % 100 == 0:
            progress_callback(i, total)

    print(f"  [OK] 完成，新增{new_count}条记录")
    return True


def main():
    """主函数"""
    print("=" * 60)
    print(" 股票历史数据导入工具 ".center(54))
    print("=" * 60)
    print(f" 目标股票: {len(STOCKS)}只")
    print(f" 历史天数: ~{HISTORICAL_DAYS}天 (约3年)")
    print(f" 数据库: {DB_FILE}")
    print("=" * 60)

    # 初始化
    db = StockDatabase(DB_FILE)
    calculator = IndicatorsCalculator()

    # 显示当前统计
    stats = db.get_stats()
    print(f"\n当前数据库:")
    print(f"  日线记录: {stats.get('daily_records', 0)}条")
    print(f"  指标记录: {stats.get('indicator_records', 0)}条")
    print(f"  股票数量: {stats.get('stocks', 0)}只")
    print(f"  时间范围: {stats.get('date_range', '无数据')}")
    print(f"  文件大小: {stats.get('file_size', 'N/A')}")

    print("\n开始导入...\n")

    success_count = 0
    failed = []
    total_stocks = len(STOCKS)

    for idx, (name, info) in enumerate(STOCKS.items(), 1):
        code = info["code"]

        def progress(i, total):
            pct = i / total * 100
            print(f"    进度: {i}/{total} ({pct:.1f}%)", end="\r")

        print(f"[{idx}/{total_stocks}]", end=" ")

        if import_stock_data(name, code, db, calculator, progress):
            success_count += 1
        else:
            failed.append(name)

        # 避免请求过快
        time.sleep(0.5)

    # 最终统计
    print("\n" + "=" * 60)
    print(" 导入完成 ".center(54))
    print("=" * 60)

    stats = db.get_stats()
    print(f"\n数据库统计:")
    print(f"  日线记录: {stats.get('daily_records', 0)}条")
    print(f"  指标记录: {stats.get('indicator_records', 0)}条")
    print(f"  股票数量: {stats.get('stocks', 0)}只")
    print(f"  时间范围: {stats.get('date_range', '无数据')}")
    print(f"  文件大小: {stats.get('file_size', 'N/A')}")

    print(f"\n导入结果:")
    print(f"  成功: {success_count}/{total_stocks}")

    if failed:
        print(f"  失败: {len(failed)}只")
        print(f"  失败股票: {', '.join(failed)}")


if __name__ == "__main__":
    main()
