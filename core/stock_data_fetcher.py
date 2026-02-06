#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票数据获取脚本
专注获取股票数据并存储到Redis/SQLite，不做事件检测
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

# ==================== 配置 ====================

config = get_config()
REDIS_HOST = config.get_redis_config()["host"]
REDIS_PORT = config.get_redis_config()["port"]
REDIS_DB = config.get_redis_config()["db"]
DB_FILE = config.get_db_file()


# ==================== Redis管理 ====================

class RedisDataManager:
    """Redis数据管理器"""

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

    def save_stock_data(self, stock_data):
        """保存股票数据到Redis"""
        if not self.enabled:
            return
        try:
            data_json = json.dumps(stock_data, ensure_ascii=False)
            # 实时数据缓存60秒 (获取95只股票约需30-50秒)
            self.redis.setex("stock:realtime:all", 60, data_json)
        except Exception as e:
            print(f"[Redis] Save failed: {e}")

    def save_kline_cache(self, code, kline_data):
        """保存K线数据到Redis"""
        if not self.enabled:
            return
        try:
            data_json = json.dumps(kline_data, ensure_ascii=False)
            # K线缓存1小时
            self.redis.setex(f"stock:kline:{code}", 3600, data_json)
        except:
            pass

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


# ==================== SQLite管理 ====================

class SQLiteManager:
    """SQLite数据管理"""

    def __init__(self, db_file):
        self.db_file = db_file
        self.last_daily_update = None
        self._ensure_table()

    def _ensure_table(self):
        """确保表存在"""
        with sqlite3.connect(self.db_file) as conn:
            # stock_realtime表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS stock_realtime (
                    code TEXT NOT NULL,
                    name TEXT NOT NULL,
                    datetime TEXT NOT NULL,
                    price REAL,
                    change_pct REAL,
                    volume REAL,
                    rsi REAL,
                    macd_dif REAL,
                    macd_dea REAL,
                    kdj_k REAL,
                    kdj_d REAL,
                    kdj_j REAL,
                    position_pct REAL,
                    score REAL,
                    PRIMARY KEY (code, datetime)
                )
            """)

            # stock_daily表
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
                    created_at TEXT,
                    PRIMARY KEY (code, date)
                )
            """)

            # stock_indicators表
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
            conn.commit()

    def sync_realtime_data(self, all_data):
        """同步实时数据到SQLite"""
        try:
            now = datetime.datetime.now().isoformat(timespec='minutes')[:16]
            with sqlite3.connect(self.db_file) as conn:
                for name, data in all_data.items():
                    if "indicators" in data:
                        ind = data["indicators"]
                        conn.execute("""
                            INSERT OR REPLACE INTO stock_realtime
                            (code, name, datetime, price, change_pct, volume,
                             rsi, macd_dif, macd_dea, kdj_k, kdj_d, kdj_j, position_pct, score)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            data["code"], name, now,
                            data["price"], data["change_pct"], data.get("volume", 0),
                            ind.get("rsi"), ind.get("macd_dif"), ind.get("macd_dea"),
                            ind.get("kdj_k"), ind.get("kdj_d"), ind.get("kdj_j"),
                            ind.get("position"), ind.get("score")
                        ))
                conn.commit()
        except Exception as e:
            print(f"[SQLite] 同步失败: {e}")

    def should_update_daily(self):
        """判断是否需要更新日线数据"""
        now = datetime.datetime.now()
        today = now.date().isoformat()

        if self.last_daily_update == today:
            return False

        if now.weekday() >= 5:
            return False

        hour_min = now.hour * 100 + now.minute
        if not (1500 <= hour_min <= 1530):
            return False

        try:
            with sqlite3.connect(self.db_file) as conn:
                cursor = conn.execute("SELECT COUNT(*) FROM stock_daily WHERE date = ?", (today,))
                if cursor.fetchone()[0] > 0:
                    self.last_daily_update = today
                    return False
        except:
            pass

        return True

    def save_daily_data(self, all_data, kline_cache):
        """保存日线数据"""
        if not self.should_update_daily():
            return False

        today = datetime.date.today().isoformat()
        now_iso = datetime.datetime.now().isoformat()

        try:
            with sqlite3.connect(self.db_file) as conn:
                for name, data in all_data.items():
                    code = data["code"]
                    kline = kline_cache.get(code)
                    if not kline:
                        continue

                    closes = kline["closes"]
                    highs = kline["highs"]
                    lows = kline["lows"]
                    volumes = kline["volumes"]

                    ma5 = round(np.mean(closes[-5:]), 2) if len(closes) >= 5 else None
                    ma10 = round(np.mean(closes[-10:]), 2) if len(closes) >= 10 else None
                    ma20 = round(np.mean(closes[-20:]), 2) if len(closes) >= 20 else None
                    ma60 = round(np.mean(closes[-60:]), 2) if len(closes) >= 60 else None

                    conn.execute("""
                        INSERT OR REPLACE INTO stock_daily
                        (code, name, date, open, high, low, close, volume, amount, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        code, name, today,
                        data.get("open"), data.get("high"), data.get("low"),
                        data.get("price"), data.get("volume"), None, now_iso
                    ))

                    ind = data.get("indicators", {})
                    conn.execute("""
                        INSERT OR REPLACE INTO stock_indicators
                        (code, name, date, rsi, macd_dif, macd_dea, macd_hist,
                         kdj_k, kdj_d, kdj_j, ma5, ma10, ma20, ma60,
                         position_pct, volume_ratio, amplitude, change_pct, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        code, name, today,
                        ind.get("rsi"), ind.get("macd_dif"), ind.get("macd_dea"), None,
                        ind.get("kdj_k"), ind.get("kdj_d"), ind.get("kdj_j"),
                        ma5, ma10, ma20, ma60,
                        ind.get("position"), ind.get("vol_ratio"),
                        round((data.get("high", 0) - data.get("low", 0)) / data.get("open", 1) * 100, 2) if data.get("open", 0) > 0 else 0,
                        data.get("change_pct"), now_iso
                    ))

                conn.commit()
                self.last_daily_update = today
                print(f"[SQLite] 已更新今日日线数据 {today}")
                return True

        except Exception as e:
            print(f"[SQLite] 日线更新失败: {e}")
            return False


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
            }
    except:
        pass
    return None


def get_kline_data(code, days=60, redis_mgr=None):
    """获取K线数据"""
    # 先查Redis缓存
    if redis_mgr:
        cached = redis_mgr.get_kline_cache(code)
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
                data = {
                    "closes": [float(k[2]) for k in klines],
                    "highs": [float(k[3]) for k in klines],
                    "lows": [float(k[4]) for k in klines],
                    "volumes": [float(k[5]) for k in klines],
                }
                # 存入Redis缓存
                if redis_mgr:
                    redis_mgr.save_kline_cache(code, data)
                return data
    except:
        pass
    return None


def get_watchlist():
    """获取监控股票列表"""
    watchlist = {}

    # 1. 从配置获取
    HOLDINGS = config.get_holdings()
    CANDIDATES = config.get_candidates()

    for name, info in HOLDINGS.items():
        watchlist[name] = {"code": info["code"], "sector": "持仓"}

    for name, info in CANDIDATES.items():
        if name not in watchlist:
            watchlist[name] = {"code": info["code"], "sector": info.get("sector", "候选")}

    # 2. 从Redis获取动态选股
    try:
        redis = Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=False)
        data = redis.get("stock:selected:30")
        if data:
            selected = json.loads(data)
            for s in selected:
                if s["name"] not in watchlist:
                    watchlist[s["name"]] = {
                        "code": s["code"],
                        "sector": s["sector"]
                    }
    except:
        pass

    # 3. 从数据库获取
    if len(watchlist) < 50:
        try:
            with sqlite3.connect(DB_FILE) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute("SELECT code, name, sector FROM stock_list")
                for row in cursor.fetchall():
                    if row["name"] not in watchlist:
                        watchlist[row["name"]] = {
                            "code": row["code"],
                            "sector": row["sector"] or "自选"
                        }
        except:
            pass

    return watchlist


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
        if len(closes) < 10:
            return 50
        high_60 = max(closes)
        low_60 = min(closes)
        if high_60 == low_60:
            return 50
        return round((price - low_60) / (high_60 - low_60) * 100, 0)

    @staticmethod
    def volume_ratio(current_volume, volumes):
        if len(volumes) < 5:
            return 1
        avg_volume = np.mean(volumes[-5:])
        return round(current_volume / avg_volume, 2) if avg_volume > 0 else 1

    @staticmethod
    def calculate_score(price, change_pct, rsi, macd_trend, kdj_k, position, vol_ratio):
        """多因子复合评分"""
        score = 50
        if rsi <= 30:
            score += 20
        elif rsi <= 40:
            score += 10
        elif rsi >= 70:
            score -= 20
        elif rsi >= 60:
            score -= 10
        if macd_trend > 0:
            score += 10
        else:
            score -= 10
        if kdj_k <= 20:
            score += 15
        elif kdj_k >= 80:
            score -= 15
        if position <= 20:
            score += 20
        elif position <= 40:
            score += 10
        elif position >= 80:
            score -= 20
        elif position >= 60:
            score -= 10
        if change_pct >= 3:
            score += 15
        elif change_pct >= 1:
            score += 8
        elif change_pct <= -3:
            score -= 15
        elif change_pct <= -1:
            score -= 8
        if vol_ratio >= 2:
            score += 10
        elif vol_ratio <= 0.5:
            score -= 5
        return round(score)


# ==================== 数据采集器 ====================

class DataFetcher:
    """数据采集器 - 专注获取数据"""

    def __init__(self):
        self.redis = RedisDataManager()
        self.sqlite = SQLiteManager(DB_FILE)
        self.indicators = TechnicalIndicators()
        self.last_fetch_time = 0
        self.watchlist = get_watchlist()

    def fetch_all_data(self):
        """获取所有股票数据"""
        now = time.time()

        # 避免频繁请求
        if now - self.last_fetch_time < 5:
            return None

        all_data = {}
        kline_cache = {}

        for name, info in self.watchlist.items():
            code = info["code"]

            # 获取实时数据
            data = get_realtime_data(code)
            if not data:
                continue

            # 获取K线数据
            if code not in kline_cache:
                kline_cache[code] = get_kline_data(code, redis_mgr=self.redis)

            kline = kline_cache.get(code)
            if not kline:
                continue

            closes = kline["closes"]
            highs = kline["highs"]
            lows = kline["lows"]
            volumes = kline["volumes"]

            # 计算指标
            rsi = self.indicators.rsi(closes)
            macd_dif, macd_dea, macd_trend = self.indicators.macd(closes)
            kdj_k, kdj_d, kdj_j = self.indicators.kdj(highs, lows, closes)
            position = self.indicators.position_pct(data["price"], closes)
            vol_ratio = self.indicators.volume_ratio(data["volume"], volumes)
            change_pct = (data["price"] - data["prev_close"]) / data["prev_close"] * 100
            score = self.indicators.calculate_score(data["price"], change_pct, rsi, macd_trend, kdj_k, position, vol_ratio)

            all_data[name] = {
                "code": code,
                "sector": info["sector"],
                "price": data["price"],
                "change_pct": change_pct,
                "high": data["high"],
                "low": data["low"],
                "open": data["open"],
                "volume": data["volume"],
                "indicators": {
                    "rsi": rsi,
                    "macd_dif": macd_dif,
                    "macd_dea": macd_dea,
                    "macd_trend": macd_trend,
                    "kdj_k": kdj_k,
                    "kdj_d": kdj_d,
                    "kdj_j": kdj_j,
                    "position": position,
                    "vol_ratio": vol_ratio,
                    "score": score,
                }
            }

        # 保存到Redis
        self.redis.save_stock_data(all_data)

        # 同步到SQLite
        self.sqlite.sync_realtime_data(all_data)

        # 更新日线数据
        self.sqlite.save_daily_data(all_data, kline_cache)

        self.last_fetch_time = now
        return all_data


# ==================== 主程序 ====================

def main():
    """主程序 - 持续获取数据"""
    print("=" * 50)
    print(" 股票数据获取脚本 ".center(40))
    print("=" * 50)
    print(" 功能: 获取股票数据并存储到Redis/SQLite ")
    print(" 间隔: 5秒 ")
    print("=" * 50)
    print()

    fetcher = DataFetcher()
    print(f"[初始化] 监控股票: {len(fetcher.watchlist)}只")

    QUERY_INTERVAL = 5

    while True:
        try:
            now = datetime.datetime.now()

            # 只在交易时间更新数据
            if now.weekday() >= 5:
                print(f"\r[{now.strftime('%H:%M:%S')}] 周末休市... ", end="")
                time.sleep(60)
                continue

            hour_min = now.hour * 100 + now.minute
            if not ((915 <= hour_min <= 1130) or (1300 <= hour_min <= 1500)):
                print(f"\r[{now.strftime('%H:%M:%S')}] 闭市中... ", end="")
                time.sleep(60)
                continue

            # 获取数据
            data = fetcher.fetch_all_data()

            if data:
                print(f"\r[{now.strftime('%H:%M:%S')}] 已更新 | 股票: {len(data)}只 | ", end="")
            else:
                print(f"\r[{now.strftime('%H:%M:%S')}] 跳过(缓存) | ", end="")

            time.sleep(QUERY_INTERVAL)

        except KeyboardInterrupt:
            print("\n\n已停止")
            break
        except Exception as e:
            print(f"\n错误: {e}")
            time.sleep(10)


if __name__ == "__main__":
    main()
