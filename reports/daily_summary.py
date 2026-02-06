#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能选股日报
每天15:10自动发送，选出30只最具潜力股票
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

SERVERCHAN_KEY = config.get_sendkey()
REDIS_HOST = config.get_redis_config()["host"]
REDIS_PORT = config.get_redis_config()["port"]
REDIS_DB = config.get_redis_config()["db"]
REPORT_TIME = config.get_schedule()["daily_report_time"]
DB_FILE = config.get_db_file()

# 当前持仓
HOLDINGS = config.get_holdings()
# 做T配置
T_CONFIG = config.get_t_config()

# ==================== 选股模块导入 ====================

# 导入选股器
try:
    from analysis.stock_selector import SmartStockSelector, get_all_stocks_from_db
    SELECTOR_AVAILABLE = True
except:
    SELECTOR_AVAILABLE = False
    print("[警告] 选股模块不可用，使用备用方案")


# ==================== 数据获取 ====================

class RedisDataReader:
    """从Redis读取股票数据"""

    def __init__(self, host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB):
        try:
            self.redis = Redis(host=host, port=port, db=db, decode_responses=False)
            self.redis.ping()
            self.enabled = True
        except:
            self.enabled = False
            self.redis = None

    def get_all_data(self):
        """获取所有股票数据"""
        if not self.enabled:
            return None
        try:
            data = self.redis.get("stock:realtime:all")
            if data:
                return json.loads(data)
        except:
            pass
        return None

    def get_selected_stocks(self):
        """获取已选的30只股票"""
        if not self.enabled:
            return None
        try:
            data = self.redis.get("stock:selected:30")
            if data:
                return json.loads(data)
        except:
            pass
        return None


# ==================== 推荐股票池管理 ====================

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


def calculate_position_pct(price, closes):
    """计算价格位置百分比"""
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
    return round((price - low_period) / (high_period - low_period) * 100, 1)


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
    return round(100 - (100 / (1 + rs)), 1)


def calculate_kdj(highs, lows, closes, n=9):
    """计算KDJ"""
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


def get_stocks_from_db():
    """从数据库获取所有股票代码"""
    stocks = {}
    try:
        with sqlite3.connect(DB_FILE) as conn:
            # 确保stock_list表存在
            conn.execute("""
                CREATE TABLE IF NOT EXISTS stock_list (
                    code TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    sector TEXT
                )
            """)

            cursor = conn.execute("SELECT code, name, sector FROM stock_list")
            for row in cursor.fetchall():
                code, name, sector = row
                stocks[name] = {"code": code, "sector": sector or "自选"}

            print(f"[数据库] 获取 {len(stocks)} 只股票")
    except Exception as e:
        print(f"[数据库] 获取股票失败: {e}")

    return stocks


def init_stock_list():
    """初始化股票列表到数据库（首次运行时执行）"""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS stock_list (
                    code TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    sector TEXT
                )
            """)

            # 检查是否已有数据
            cursor = conn.execute("SELECT COUNT(*) FROM stock_list")
            if cursor.fetchone()[0] > 0:
                return  # 已有数据，不需要初始化

            # 从配置文件获取候选股票进行初始化
            candidates = config.get_candidates()
            holdings = config.get_holdings()

            initial_stocks = []

            # 添加候选股
            for name, info in candidates.items():
                initial_stocks.append((info["code"], name, info.get("sector", "候选")))

            # 添加持仓股
            for name, info in holdings.items():
                initial_stocks.append((info["code"], name, "持仓"))

            if initial_stocks:
                conn.executemany(
                    "INSERT OR REPLACE INTO stock_list (code, name, sector) VALUES (?, ?, ?)",
                    initial_stocks
                )
                conn.commit()
                print(f"[初始化] 已从配置添加 {len(initial_stocks)} 只股票到数据库")
            else:
                print("[初始化] 数据库为空，请通过以下方式添加股票：")
                print("  1. 在 config.ini [Candidates] 中配置候选股票")
                print("  2. 在 config.ini [Holding] 中配置持仓股票")
                print("  3. 使用 SQL 直接插入 stock_list 表")

    except Exception as e:
        print(f"[初始化] 失败: {e}")


def auto_select_top30():
    """自动从市场选出TOP30股票 - 使用SmartStockSelector获取详细评分"""
    print("=" * 50)
    print(" 智能选股系统启动 ".center(40))
    print("=" * 50)

    # 如果SmartStockSelector可用，使用它获取详细评分
    if SELECTOR_AVAILABLE:
        return _auto_select_with_selector()

    # 否则使用简化版
    return _auto_select_simple()


def _auto_select_with_selector():
    """使用SmartStockSelector选出TOP30（包含详细评分）"""
    try:
        from analysis.stock_selector import SmartStockSelector

        selector = SmartStockSelector()
        top30_stocks, sectors = selector.select_stocks()

        if not top30_stocks:
            print("[错误] SmartStockSelector未选出任何股票")
            return [], {}

        # 保存到Redis
        _save_top30_to_redis(top30_stocks)

        # 保存到数据库
        today = datetime.datetime.now().strftime("%Y-%m-%d")
        _save_top30_to_db(top30_stocks, today)

        return top30_stocks, sectors

    except Exception as e:
        print(f"[错误] SmartStockSelector执行失败: {e}")
        return [], {}


def _auto_select_simple():
    """简化版选股（备用方案）"""
    print("=" * 50)
    print(" 智能选股系统启动 ".center(40))
    print("=" * 50)

    # 初始化股票列表（首次）
    init_stock_list()

    # 1. 从数据库获取股票池
    market_stocks = get_stocks_from_db()
    if not market_stocks:
        print("[错误] 无法获取市场股票池")
        return [], {}

    # 2. 获取持仓和候选股票（必选）
    all_stocks = {}
    all_stocks.update(market_stocks)

    # 添加持仓股（如果有）
    if HOLDINGS:
        for name, info in HOLDINGS.items():
            all_stocks[name] = {"code": info["code"], "sector": "持仓"}

    # 添加候选股（如果有）
    candidates = config.get_candidates()
    if candidates:
        for name, info in candidates.items():
            all_stocks[name] = {"code": info["code"], "sector": info.get("sector", "候选")}

    print(f"[选股范围] 共 {len(all_stocks)} 只股票")

    # 3. 分析筛选
    stock_analysis = []
    today = datetime.datetime.now().strftime("%Y-%m-%d")

    print(f"[选股分析] 开始分析...")

    checked_count = 0
    filtered_count = 0

    for name, stock_info in all_stocks.items():
        try:
            # 获取代码和板块
            if isinstance(stock_info, str):
                code = stock_info
                sector = "自选"
            else:
                code = stock_info["code"]
                sector = stock_info.get("sector", "自选")

            checked_count += 1

            # 1. 过滤ST股票
            if "ST" in name or name.startswith("ST"):
                continue

            # 2. 只过滤科创板(688)，创业板保留
            if code.startswith("sh688") or code.startswith("sz301"):
                continue

            # 获取实时行情
            url = f"https://qt.gtimg.cn/q={code}"
            resp = requests.get(url, timeout=3)
            resp.encoding = "gbk"
            if "~" not in resp.text:
                continue

            parts = resp.text.split('"')[1].split('~')
            price = float(parts[3])
            prev_close = float(parts[4])
            change_pct = ((price - prev_close) / prev_close) * 100
            amount = float(parts[37]) if len(parts) > 37 and parts[37] else 0

            # 获取K线数据
            kline = get_kline_data(code)
            if not kline or len(kline["closes"]) < 20:
                # 没有K线数据也保留，用基础评分
                position_pct = 50
                rsi = 50
                kdj_k = 50
                vol_ratio = 1
                amounts = [amount]
                closes = [price]
            else:
                closes = kline["closes"]
                highs = kline["highs"]
                lows = kline["lows"]
                volumes = kline["volumes"]
                amounts = kline["amounts"]

                # 计算技术指标
                position_pct = calculate_position_pct(price, closes)
                rsi = calculate_rsi(closes)
                kdj_k, kdj_d, kdj_j = calculate_kdj(highs, lows, closes)

                # 量比
                avg_volume = sum(volumes[-5:]) / 5 if len(volumes) >= 5 else volumes[-1]
                vol_ratio = volumes[-1] / avg_volume if avg_volume > 0 else 1

            # 基础评分（确保所有股票都有评分）
            score = 30  # 基础分

            # 1. 位置评分
            if position_pct <= 20:
                score += 25
            elif position_pct <= 40:
                score += 15
            elif position_pct >= 80:
                score -= 10

            # 2. RSI评分
            if rsi <= 30:
                score += 20
            elif rsi <= 45:
                score += 10
            elif rsi >= 75:
                score -= 10

            # 3. KDJ评分
            if kdj_k <= 20:
                score += 15
            elif kdj_k >= 80:
                score -= 5

            # 4. 成交额评分
            avg_amount = sum(amounts[-5:]) / 5 if len(amounts) >= 5 else amount
            if avg_amount >= 50000:
                score += 20
            elif avg_amount >= 20000:
                score += 15
            elif avg_amount >= 5000:
                score += 10

            # 5. 量比评分
            if 1.2 <= vol_ratio <= 3:
                score += 10
            elif vol_ratio > 3:
                score += 5

            # 6. 涨跌幅评分
            if -2 <= change_pct <= 2:
                score += 10
            elif -5 <= change_pct < -2:
                score += 5
            elif change_pct > 7:
                score -= 15

            # 7. 持仓加分
            is_holding = name in HOLDINGS
            if is_holding:
                score += 30

            # 8. 候选股加分
            is_candidate = name in candidates if candidates else False
            if is_candidate:
                score += 10

            # 过滤极端低分股票
            if score < 30:
                filtered_count += 1
                continue

            stock_analysis.append({
                "name": name,
                "code": code,
                "score": score,
                "price": price,
                "change_pct": change_pct,
                "position_pct": position_pct,
                "rsi": rsi,
                "kdj_k": kdj_k,
                "vol_ratio": vol_ratio,
                "amount": avg_amount,
                "sector": sector,
                "is_holding": is_holding,
                "is_low_buy": position_pct <= 30 and rsi <= 40,
            })
        except Exception as e:
            continue

    print(f"[选股分析] 检查 {checked_count} 只，过滤 {filtered_count} 只，剩余 {len(stock_analysis)} 只")

    # 4. 排序选出TOP30
    stock_analysis.sort(key=lambda x: x["score"], reverse=True)

    # 先按分数取TOP30
    top30 = stock_analysis[:30]

    # 必须包含的股票：持仓股 + 候选股
    required_stocks = []

    # 添加持仓股
    if HOLDINGS:
        for name in HOLDINGS.keys():
            required_stocks.append(("持仓", name))

    # 添加候选股
    candidates = config.get_candidates()
    if candidates:
        for name in candidates.keys():
            if (name, "候选") not in [(t[1], t[0]) for t in required_stocks]:
                required_stocks.append(("候选", name))

    # 确保必选股票都在TOP30中
    if required_stocks:
        top30_names = {s["name"] for s in top30}
        for stock_type, name in required_stocks:
            if name not in top30_names:
                # 检查该股票是否在stock_analysis中
                required_stock = next((s for s in stock_analysis if s["name"] == name), None)
                if required_stock:
                    # 替换TOP30中分数最低的非必选股
                    non_required_stocks = [s for s in top30 if not (
                        s["name"] in HOLDINGS or
                        (candidates and s["name"] in candidates)
                    )]
                    if non_required_stocks:
                        lowest_stock = min(non_required_stocks, key=lambda x: x["score"])
                        if required_stock["score"] > lowest_stock["score"]:
                            # 替换
                            top30[top30.index(lowest_stock)] = required_stock
                            print(f"[{stock_type}股] {name} 已加入TOP30（替换 {lowest_stock['name']}）")
                        else:
                            # 直接添加，超过30只
                            required_stock["force_include"] = True
                            top30.append(required_stock)
                            print(f"[{stock_type}股] {name} 已加入（追加）")
                    else:
                        # 所有股票都是必选股，直接追加
                        required_stock["force_include"] = True
                        top30.append(required_stock)
                        print(f"[{stock_type}股] {name} 已加入（追加）")
                    # 更新已包含的名称集合
                    top30_names.add(name)
                else:
                    print(f"[{stock_type}股] {name} 未在分析列表中，可能被过滤")

    # 按分数重新排序
    top30.sort(key=lambda x: x["score"], reverse=True)
    top30 = top30[:30]  # 限制为30只

    print(f"[选股完成] 从 {len(all_stocks)} 只中筛选出 {len(top30)} 只")

    # 5. 按板块分组
    sectors = {}
    for stock in top30:
        sector = stock["sector"]
        if sector not in sectors:
            sectors[sector] = []
        sectors[sector].append(stock)

    # 6. 保存到Redis
    _save_top30_to_redis(top30)

    # 7. 保存到数据库
    _save_top30_to_db(top30, today)

    return top30, sectors


def _save_top30_to_redis(stocks):
    """保存TOP30到Redis"""
    try:
        redis = Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=False)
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
        redis.setex("stock:selected:30", 86400, data_json)
        print(f"[Redis] 已保存 {len(stock_list)} 只股票到选股列表")
    except Exception as e:
        print(f"[Redis] 保存失败: {e}")


def _save_top30_to_db(stocks, date):
    """保存TOP30到数据库"""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS daily_top30 (
                    date TEXT NOT NULL,
                    rank INTEGER NOT NULL,
                    code TEXT NOT NULL,
                    name TEXT NOT NULL,
                    sector TEXT,
                    score REAL,
                    price REAL,
                    change_pct REAL,
                    position_pct REAL,
                    rsi REAL,
                    created_at TEXT,
                    PRIMARY KEY (date, rank)
                )
            """)
            conn.execute("DELETE FROM daily_top30 WHERE date = ?", (date,))
            for rank, stock in enumerate(stocks, 1):
                conn.execute("""
                    INSERT INTO daily_top30 (date, rank, code, name, sector, score, price, change_pct, position_pct, rsi, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (date, rank, stock["code"], stock["name"], stock["sector"],
                      stock["score"], stock["price"], stock["change_pct"],
                      stock["position_pct"], stock["rsi"], datetime.datetime.now().isoformat()))
            conn.commit()
            print(f"[数据库] 已保存 {len(stocks)} 只股票到TOP30表")
    except Exception as e:
        print(f"[数据库] 保存失败: {e}")


def generate_recommended_stocks():
    """生成推荐股票池并保存到数据库"""
    try:
        # 从数据库获取所有有数据的股票
        all_stocks = get_all_stocks_from_db()
        if not all_stocks:
            print("[推荐股票池] 数据库中无股票数据")
            return

        print(f"[推荐股票池] 从数据库获取 {len(all_stocks)} 只股票，开始筛选...")

        stock_analysis = []
        today = datetime.datetime.now().strftime("%Y-%m-%d")

        for name, code in all_stocks.items():
            try:
                # 1. 非ST股票
                if "ST" in name or name.startswith("ST"):
                    continue
                # 2. 不在科创板(688)和创业板(301)中
                if code.startswith("sh688") or code.startswith("sz301"):
                    continue

                url = f"https://qt.gtimg.cn/q={code}"
                resp = requests.get(url, timeout=3)
                resp.encoding = "gbk"
                if "~" not in resp.text:
                    continue

                parts = resp.text.split('"')[1].split('~')
                price = float(parts[3])
                prev_close = float(parts[4])
                change_pct = ((price - prev_close) / prev_close) * 100
                amount = float(parts[37]) if len(parts) > 37 and parts[37] else 0

                kline = get_kline_data(code)
                if not kline or len(kline["closes"]) < 26:
                    continue

                closes = kline["closes"]
                highs = kline["highs"]
                lows = kline["lows"]
                volumes = kline["volumes"]
                amounts = kline["amounts"]

                position_pct = calculate_position_pct(price, closes)
                rsi = calculate_rsi(closes)
                kdj_k, kdj_d, kdj_j = calculate_kdj(highs, lows, closes)

                # 低吸位置筛选
                low_position_score = 0
                if position_pct <= 20:
                    low_position_score += 30
                elif position_pct <= 40:
                    low_position_score += 20
                elif position_pct >= 80:
                    low_position_score -= 20
                if rsi <= 30:
                    low_position_score += 25
                elif rsi <= 45:
                    low_position_score += 15
                elif rsi >= 70:
                    low_position_score -= 15
                if kdj_k <= 20:
                    low_position_score += 20
                elif kdj_k >= 80:
                    low_position_score -= 10
                if low_position_score < 20:  # 排除追涨
                    continue

                avg_amount = sum(amounts[-5:]) / 5 if len(amounts) >= 5 else amount
                if avg_amount < 10000:  # 热门板块（成交额>1亿）
                    continue

                # 多因子评分
                score = 0
                score += min(low_position_score, 40)  # 低吸位置
                if avg_amount >= 50000:
                    score += 30
                elif avg_amount >= 20000:
                    score += 25
                else:
                    score += 20

                avg_volume = sum(volumes[-5:]) / 5 if len(volumes) >= 5 else 0
                vol_ratio = volumes[-1] / avg_volume if avg_volume > 0 else 1
                if 1.2 <= vol_ratio <= 3:
                    score += 15
                elif vol_ratio >= 3:
                    score += 10

                if -3 <= change_pct <= 1:
                    score += 15
                elif -5 <= change_pct < -3:
                    score += 10
                elif change_pct > 5:
                    score -= 10

                stock_analysis.append({
                    "name": name, "code": code, "score": score,
                    "price": price, "change_pct": change_pct,
                    "position_pct": position_pct, "rsi": rsi,
                    "kdj_k": kdj_k, "amount": avg_amount
                })
            except:
                continue

        stock_analysis.sort(key=lambda x: x["score"], reverse=True)
        top_stocks = stock_analysis[:100]

        _save_recommended_stocks_to_db(top_stocks, today)
        _save_recommended_stocks_to_redis(top_stocks)

        print(f"[推荐股票池] 已生成 {len(top_stocks)} 只推荐股票")
        if len(top_stocks) > 0:
            print(f"[推荐股票池] 平均得分: {sum(s['score'] for s in top_stocks)/len(top_stocks):.0f}分")
            print(f"[推荐股票池] 平均位置: {sum(s['position_pct'] for s in top_stocks)/len(top_stocks):.0f}%")
            print(f"[推荐股票池] 平均RSI: {sum(s['rsi'] for s in top_stocks)/len(top_stocks):.0f}")

    except Exception as e:
        print(f"[推荐股票池] 生成失败: {e}")


def _save_recommended_stocks_to_db(stocks, date):
    """保存推荐股票到数据库"""
    try:
        # 确保数据库表存在
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS recommended_stocks (
                    date TEXT NOT NULL,
                    code TEXT NOT NULL,
                    name TEXT NOT NULL,
                    sector TEXT,
                    score REAL,
                    created_at TEXT,
                    PRIMARY KEY (date, code)
                )
            """)

            conn.execute("DELETE FROM recommended_stocks WHERE date = ?", (date,))

            for stock in stocks:
                conn.execute("""
                    INSERT INTO recommended_stocks (date, code, name, sector, score, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (date, stock["code"], stock["name"], "推荐", stock["score"], datetime.datetime.now().isoformat()))

            conn.commit()
    except Exception as e:
        print(f"[推荐股票池] 保存数据库失败: {e}")


def _save_recommended_stocks_to_redis(stocks):
    """保存推荐股票到Redis"""
    try:
        redis = Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=False)

        stock_list = []
        for s in stocks:
            stock_list.append({
                "name": s["name"],
                "code": s["code"],
                "sector": "推荐"
            })

        data_json = json.dumps(stock_list, ensure_ascii=False)
        # 保存7天
        redis.setex("stock:recommended:100", 86400 * 7, data_json)
        print(f"[推荐股票池] 已保存 {len(stock_list)} 只到Redis")
    except Exception as e:
        print(f"[推荐股票池] 保存Redis失败: {e}")


# ==================== 报告生成 ====================

def generate_selection_report(top30, sectors=None):
    """生成选股报告 - 按评分排序的TOP30"""
    lines = []
    lines.append("=" * 40)
    lines.append(" 智能选股日报 ".center(36))
    lines.append("=" * 40)
    lines.append(f" 日期: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append(f" 选股数量: {len(top30)}只")
    lines.append("")

    # ==================== 当前持仓分析 ====================
    lines.append("【当前持仓分析】")
    lines.append("")

    total_cost = 0
    total_value = 0

    if HOLDINGS:
        for name, info in HOLDINGS.items():
            code = info["code"]
            cost = info["cost"]

            # 从Redis获取实时数据（优先）或直接获取
            selected = RedisDataReader()
            all_data = selected.get_all_data()

            if all_data and name in all_data:
                data = all_data[name]
                price = data["price"]
                change_pct = data["change_pct"]
            else:
                # 直接获取实时数据
                data = get_realtime_data(code)
                if not data:
                    continue
                price = data["price"]
                change_pct = (price - data["prev_close"]) / data["prev_close"] * 100

            shares = info.get("shares", 0)
            position_value = price * shares
            position_cost = cost * shares
            profit_pct = (price - cost) / cost * 100

            total_cost += position_cost
            total_value += position_value

            symbol = "" if change_pct > 0 else ""
            lines.append(f"{symbol} {name}")
            lines.append(f"  现价: {price:.2f}元 ({change_pct:+.2f}%)")
            lines.append(f"  成本: {cost:.2f}元 | 盈亏: {profit_pct:+.2f}%")
            lines.append(f"  市值: {position_value/10000:.2f}万")
            lines.append("")

        if total_cost > 0:
            total_profit = (total_value - total_cost) / total_cost * 100
            lines.append(f"总成本: {total_cost/10000:.2f}万")
            lines.append(f"现值: {total_value/10000:.2f}万")
            lines.append(f"总盈亏: {total_profit:+.2f}%")
        lines.append("")
    else:
        lines.append("暂无持仓配置")
        lines.append("")

    # ==================== 做T信号 ====================
    lines.append("【做T信号】")
    lines.append("")

    t_signal_found = False
    if T_CONFIG:
        for name, t_info in T_CONFIG.items():
            code = t_info["code"]
            data = get_realtime_data(code)
            if not data:
                continue

            price = data["price"]
            sell_min, sell_max = t_info["sell_range"]
            buy_min, buy_max = t_info["buy_back_range"]

            if sell_min <= price <= sell_max:
                lines.append(f"  {name}: {price:.2f}元 → 建议卖出{t_info['t_shares']}股")
                t_signal_found = True

            if buy_min <= price <= buy_max:
                lines.append(f"  {name}: {price:.2f}元 → 建议买回{t_info['t_shares']}股")
                t_signal_found = True

    if not t_signal_found:
        lines.append("  暂无做T信号")

    lines.append("")

    # ==================== 操作建议 ====================
    lines.append("【次日操作建议】")
    lines.append("")

    # 收集持仓股数据用于分析
    holding_analysis = []
    if HOLDINGS:
        for name, info in HOLDINGS.items():
            code = info["code"]
            data = get_realtime_data(code)
            if not data:
                continue

            # 获取K线数据用于技术分析
            kline = get_kline_data(code)
            if kline and len(kline["closes"]) >= 20:
                closes = kline["closes"]
                highs = kline["highs"]
                lows = kline["lows"]

                # 计算技术指标
                from analysis.stock_selector import TechnicalIndicators
                indicators = TechnicalIndicators()

                position_pct = indicators.position_pct(data["price"], closes)
                rsi = indicators.rsi(closes)
                kdj_k, _, _ = indicators.kdj(highs, lows, closes)
                macd_dif, macd_dea, macd_trend = indicators.macd(closes)

                # 判断趋势
                ma5 = indicators.ma(closes, 5)
                ma20 = indicators.ma(closes, 20)
                ma_trend = 1 if ma5 and ma20 and ma5 > ma20 else -1 if ma5 and ma20 else 0

                holding_analysis.append({
                    "name": name,
                    "price": data["price"],
                    "change_pct": (data["price"] - data["prev_close"]) / data["prev_close"] * 100,
                    "position_pct": position_pct,
                    "rsi": rsi,
                    "kdj_k": kdj_k,
                    "macd_trend": macd_trend,
                    "ma_trend": ma_trend,
                    "profit_pct": (data["price"] - info["cost"]) / info["cost"] * 100
                })

    # 生成持仓股操作建议
    if holding_analysis:
        for stock in holding_analysis:
            name = stock["name"]
            change_pct = stock["change_pct"]
            position_pct = stock["position_pct"]
            rsi = stock["rsi"]
            kdj_k = stock["kdj_k"]
            profit_pct = stock["profit_pct"]
            ma_trend = stock["ma_trend"]

            advice = []
            advice_type = ""  # 持有/观望/加仓/减仓

            # 综合判断
            if position_pct <= 20 and rsi <= 30:
                # 超卖区域，可能是低吸机会
                advice.append(f"位置低位({position_pct:.0f}%) RSI超卖({rsi:.0f})")
                if change_pct < -3:
                    advice.append("大跌后可考虑低吸")
                    advice_type = "低吸"
                else:
                    advice.append("持有待反弹")
                    advice_type = "持有"
            elif position_pct >= 80 or rsi >= 70:
                # 高位区域，注意风险
                advice.append(f"位置高位({position_pct:.0f}%) RSI超买({rsi:.0f})")
                if profit_pct > 10:
                    advice.append("获利较多建议分批止盈")
                    advice_type = "止盈"
                else:
                    advice.append("注意回调风险")
                    advice_type = "谨慎"
            elif ma_trend > 0 and kdj_k > kdj_k - 10:
                # 多头趋势
                advice.append("均线多头排列")
                if profit_pct < 5:
                    advice.append("趋势向好可继续持有")
                    advice_type = "持有"
                else:
                    advice.append("趋势良好，持有为主")
                    advice_type = "持有"
            elif ma_trend < 0:
                # 空头趋势
                advice.append("均线空头排列")
                if profit_pct > 5:
                    advice.append("建议减仓保护利润")
                    advice_type = "减仓"
                else:
                    advice.append("观望等待企稳")
                    advice_type = "观望"
            else:
                # 震荡整理
                advice.append("震荡整理中")
                if rsi < 40:
                    advice.append("RSI偏低可持有")
                    advice_type = "持有"
                elif rsi > 60:
                    advice.append("RSI偏高宜谨慎")
                    advice_type = "谨慎"
                else:
                    advice.append("持有观望")
                    advice_type = "观望"

            # 输出建议
            type_tag = {
                "低吸": "[低吸]",
                "持有": "[持有]",
                "观望": "[观望]",
                "止盈": "[止盈]",
                "减仓": "[减仓]",
                "谨慎": "[谨慎]"
            }.get(advice_type, "")

            lines.append(f"{type_tag} {name} - {advice_type}")
            for item in advice:
                lines.append(f"   - {item}")
            lines.append("")

    # 推荐关注建议
    if top30:
        # 找出TOP5中的非持仓股
        top_picks = [s for s in top30[:10] if s["name"] not in HOLDINGS][:3]
        if top_picks:
            lines.append("【推荐关注】")
            for stock in top_picks:
                name = stock["name"]
                sector = stock.get("sector", "其他")
                score = stock["score"]
                change_pct = stock["change_pct"]
                rsi = stock.get("rsi", 50)

                reason = []
                if score >= 190:
                    reason.append("综合评分优秀")
                if rsi <= 35:
                    reason.append("RSI超卖")
                if change_pct > 0:
                    reason.append("今日上涨")
                if stock.get("is_low_buy", False):
                    reason.append("低吸位置")

                lines.append(f"  - {name}({sector}) {score}分")
                if reason:
                    lines.append(f"    [{', '.join(reason)}]")
            lines.append("")

    lines.append("=" * 40)

    # ==================== TOP30 推荐 ====================
    lines.append("")
    lines.append("【TOP30 智能选股】")
    lines.append("")

    for rank, stock in enumerate(top30, 1):
        low_buy_tag = " [低吸]" if stock.get("is_low_buy", False) else ""
        holding_tag = " [持仓]" if stock["name"] in HOLDINGS else ""
        candidate_tag = " [候选]" if stock["name"] in config.get_candidates() else ""

        lines.append(f"{rank}. {stock['name']}{holding_tag}{candidate_tag}{low_buy_tag}")
        lines.append(f"   总分: {stock['score']}分 | 板块: {stock.get('sector', '其他')}")
        lines.append(f"   价格: {stock['price']:.2f}元 | 涨跌: {stock['change_pct']:+.2f}%")
        lines.append(f"   位置: {stock['position_pct']:.0f}% | RSI: {stock['rsi']:.1f} | 量比: {stock['vol_ratio']:.2f}")

        # 显示详细得分
        score_details = stock.get("score_details", {})
        if score_details:
            lines.append(f"   ┌─ 得分明细:")
            for factor, score in score_details.items():
                if score > 0:
                    lines.append(f"   │   +{factor}: {score}")
                elif score < 0:
                    lines.append(f"   │   -{factor}: {score}")
            lines.append(f"   └─ 基础分: 100")
        lines.append("")

    lines.append("=" * 40)

    return "\n".join(lines)


# ==================== 交易日判断 ====================

def is_trading_day():
    """判断是否为交易日"""
    now = datetime.datetime.now()

    # 周末不是交易日
    if now.weekday() >= 5:
        return False

    # 检查大盘是否有数据
    try:
        resp = requests.get("https://qt.gtimg.cn/q=sh000001", timeout=5)
        return resp.status_code == 200 and "~" in resp.text
    except:
        return False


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


# ==================== 主程序 ====================

class DailySummaryScheduler:
    """每日选股报告调度器"""

    def __init__(self):
        self.last_run_date = None

    def job(self):
        """定时任务"""
        today = datetime.date.today().isoformat()

        # 避免重复运行
        if self.last_run_date == today:
            return

        # 检查是否为交易日
        if not is_trading_day():
            print(f"[{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 非交易日，跳过报告")
            return

        print(f"[{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 开始智能选股...")

        # 1. 先生成推荐股票池（TOP100优质股票）
        print(f"[{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 正在生成推荐股票池...")
        generate_recommended_stocks()

        # 2. 从市场选出TOP30
        top30, sectors = auto_select_top30()

        # 生成报告
        if top30:
            report = generate_selection_report(top30, sectors)

            # 发送报告
            send_notification("【智能选股日报】TOP30潜力股", report)
        else:
            print("[错误] 未选出任何股票")

        self.last_run_date = today

    def run(self):
        """运行调度器"""
        print("=" * 50)
        print(" 智能选股日报调度器 ".center(40))
        print("=" * 50)
        print(f" 报告时间: 每天 {REPORT_TIME} ")
        print(f" 仅交易日发送 ")
        print("=" * 50)
        print()

        while True:
            try:
                now = datetime.datetime.now()
                current_time = now.strftime("%H:%M")

                # 检查是否到达报告时间
                if current_time == REPORT_TIME:
                    self.job()

                # 每分钟检查一次
                time.sleep(60)

            except KeyboardInterrupt:
                print("\n\n调度器已停止")
                break
            except Exception as e:
                print(f"\n异常: {e}")
                time.sleep(60)


if __name__ == "__main__":
    scheduler = DailySummaryScheduler()
    scheduler.run()
