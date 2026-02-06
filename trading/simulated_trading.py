#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
模拟交易系统
先验证策略，发送信号通知，用户手动交易
"""

import sys
import os
# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
import datetime
import time
import json
import os
import sqlite3
from pathlib import Path
from config_loader import get_config

# ==================== 配置加载 ====================

config = get_config()

SERVERCHAN_KEY = config.get_sendkey()
DB_FILE = config.get_db_file()
DATA_FILE = "simulated_trading_data.json"

# 模拟账户初始设置
INITIAL_CAPITAL = 100000  # 初始资金10万

# 从配置获取持仓和做T配置
REAL_HOLDINGS = config.get_holdings()  # {name: {code, cost, shares}}
T_CONFIG = config.get_t_config()  # {name: {code, t_shares, sell_range, buy_back_range}}

# 监控股票（候选股 + 数据库股票）
def get_watchlist():
    """获取监控股票列表"""
    watchlist = {}

    # 1. 从候选配置获取
    candidates = config.get_candidates()
    for name, info in candidates.items():
        watchlist[name] = info["code"]

    # 2. 如果候选为空，从数据库获取部分股票
    if not watchlist:
        try:
            with sqlite3.connect(DB_FILE) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute("SELECT code, name FROM stock_list LIMIT 20")
                for row in cursor.fetchall():
                    watchlist[row["name"]] = row["code"]
        except Exception as e:
            print(f"[警告] 从数据库获取股票失败: {e}")

    return watchlist

WATCHLIST = get_watchlist()


# ==================== 数据获取 ====================

def get_realtime_data(code):
    """获取实时行情"""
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


def get_kline_data(code, days=30):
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
                    "closes": [float(k[2]) for k in klines],
                    "highs": [float(k[3]) for k in klines],
                    "lows": [float(k[4]) for k in klines],
                }
    except:
        pass
    return None


# ==================== 技术分析 ====================

class TechnicalAnalyzer:
    """技术分析器"""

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
        avg_gain = sum(gains[-period:]) / period
        avg_loss = sum(losses[-period:]) / period
        if avg_loss == 0:
            return 100
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))

    @staticmethod
    def macd(closes):
        if len(closes) < 26:
            return 0, 0
        ema12 = sum(closes[-12:]) / 12
        ema26 = sum(closes[-26:]) / 26
        dif = ema12 - ema26
        return dif, dif * 0.8

    @staticmethod
    def position_pct(price, closes):
        if len(closes) < 10:
            return 50
        high = max(closes)
        low = min(closes)
        return (price - low) / (high - low) * 100 if high != low else 50


# ==================== 模拟账户管理 ====================

class SimulatedAccount:
    """模拟账户"""

    def __init__(self, data_file):
        self.data_file = data_file
        self.cash = INITIAL_CAPITAL
        self.holdings = {}  # {name: {shares, cost}}
        self.trades = []  # 交易历史
        self.daily_snapshots = []  # 每日快照
        self.load_data()

    def load_data(self):
        """加载数据"""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.cash = data.get("cash", INITIAL_CAPITAL)
                    self.holdings = data.get("holdings", {})
                    self.trades = data.get("trades", [])
                    self.daily_snapshots = data.get("daily_snapshots", [])
            except:
                pass

    def save_data(self):
        """保存数据"""
        data = {
            "cash": self.cash,
            "holdings": self.holdings,
            "trades": self.trades,
            "daily_snapshots": self.daily_snapshots,
        }
        with open(self.data_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def get_position_value(self, name):
        """获取持仓市值"""
        if name not in self.holdings:
            return 0
        holding = self.holdings[name]
        # 获取当前价
        code = REAL_HOLDINGS.get(name, {}).get("code", "")
        data = get_realtime_data(code)
        if data:
            return data["price"] * holding["shares"]
        return holding["shares"] * holding.get("avg_cost", 0)

    def get_total_value(self):
        """获取总资产"""
        total = self.cash
        for name in self.holdings:
            total += self.get_position_value(name)
        return total

    def execute_trade(self, action, name, price, shares, reason=""):
        """执行交易"""
        trade_id = len(self.trades) + 1
        trade = {
            "id": trade_id,
            "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "action": action,
            "name": name,
            "price": price,
            "shares": shares,
            "amount": price * shares,
            "reason": reason,
        }

        if action == "买入":
            if self.cash >= trade["amount"]:
                self.cash -= trade["amount"]
                if name in self.holdings:
                    old_shares = self.holdings[name]["shares"]
                    old_cost = self.holdings[name]["avg_cost"]
                    new_shares = old_shares + shares
                    new_cost = (old_cost * old_shares + price * shares) / new_shares
                    self.holdings[name] = {"shares": new_shares, "avg_cost": new_cost}
                else:
                    self.holdings[name] = {"shares": shares, "avg_cost": price}
                self.trades.append(trade)
                return True, f"买入{name} {shares}股 @{price:.2f}元"

        elif action == "卖出":
            if name in self.holdings and self.holdings[name]["shares"] >= shares:
                self.cash += trade["amount"]
                profit = (price - self.holdings[name]["avg_cost"]) * shares
                self.holdings[name]["shares"] -= shares
                if self.holdings[name]["shares"] == 0:
                    del self.holdings[name]
                trade["profit"] = profit
                self.trades.append(trade)
                return True, f"卖出{name} {shares}股 @{price:.2f}元 盈利{profit:.2f}元"

        return False, f"交易失败: {action} {name}"

    def get_summary(self):
        """获取账户摘要"""
        lines = []
        lines.append("【模拟账户】")
        lines.append("")

        total_value = self.get_total_value()
        total_return = (total_value - INITIAL_CAPITAL) / INITIAL_CAPITAL * 100

        lines.append(f"现金{self.cash:.2f}元")
        lines.append(f"持仓市值{total_value - self.cash:.2f}元")
        lines.append(f"总资产{total_value:.2f}元")
        lines.append(f"收益率{total_return:+.2f}%")
        lines.append("")

        # 持仓明细
        if self.holdings:
            lines.append("持仓:")
            for name, holding in self.holdings.items():
                code = REAL_HOLDINGS.get(name, {}).get("code", "")
                data = get_realtime_data(code)
                if data:
                    price = data["price"]
                    market_value = price * holding["shares"]
                    profit = (price - holding["avg_cost"]) * holding["shares"]
                    profit_pct = (price - holding["avg_cost"]) / holding["avg_cost"] * 100
                    lines.append(f"{name} {holding['shares']}股")
                    lines.append(f"成本{holding['avg_cost']:.2f} 现价{price:.2f}")
                    lines.append(f"市值{market_value:.2f} 盈利{profit:+.2f}({profit_pct:+.2f}%)")
        else:
            lines.append("当前空仓")

        lines.append("")

        # 交易记录
        if self.trades:
            lines.append("最近交易:")
            for trade in self.trades[-5:]:
                lines.append(f"{trade['time']} {trade['action']} {trade['name']} {trade['shares']}股 @{trade['price']:.2f}")

        return "\n".join(lines)


# ==================== 策略分析 ====================

class StrategyAnalyzer:
    """策略分析器"""

    def __init__(self):
        self.analyzer = TechnicalAnalyzer()

    def analyze_t_signal(self, stock_name):
        """分析做T信号"""
        if stock_name not in T_CONFIG:
            return None

        config = T_CONFIG[stock_name]
        code = config["code"]
        data = get_realtime_data(code)
        if not data:
            return None

        price = data["price"]
        kline = get_kline_data(code)
        if not kline:
            return None

        closes = kline["closes"]
        rsi = self.analyzer.rsi(closes)
        position = self.analyzer.position_pct(price, closes)

        signal = {
            "name": stock_name,
            "code": code,
            "price": price,
            "change_pct": (price - data["prev_close"]) / data["prev_close"] * 100,
            "rsi": rsi,
            "position": position,
            "action": None,
            "reason": [],
        }

        # 卖出信号
        if config["sell_range"][0] <= price <= config["sell_range"][1]:
            signal["action"] = "卖出"
            signal["reason"].append(f"进入卖出区间{config['sell_range']}")
        elif rsi >= 75:
            signal["action"] = "卖出"
            signal["reason"].append(f"RSI超买({rsi:.1f})")
        elif position >= 80:
            signal["action"] = "卖出"
            signal["reason"].append(f"日内高位({position:.0f}%)")

        # 买入信号
        elif config["buy_back_range"][0] <= price <= config["buy_back_range"][1]:
            signal["action"] = "买入"
            signal["reason"].append(f"进入买回区间{config['buy_back_range']}")
        elif rsi <= 25:
            signal["action"] = "买入"
            signal["reason"].append(f"RSI超卖({rsi:.1f})")
        elif position <= 20:
            signal["action"] = "买入"
            signal["reason"].append(f"日内低位({position:.0f}%)")

        return signal

    def analyze_watchlist_signals(self):
        """分析监控股票信号"""
        signals = []
        for name, code in WATCHLIST.items():
            data = get_realtime_data(code)
            if not data:
                continue

            kline = get_kline_data(code)
            if not kline:
                continue

            closes = kline["closes"]
            rsi = self.analyzer.rsi(closes)
            position = self.analyzer.position_pct(data["price"], closes)

            signal = {
                "name": name,
                "code": code,
                "price": data["price"],
                "change_pct": (data["price"] - data["prev_close"]) / data["prev_close"] * 100,
                "rsi": rsi,
                "position": position,
                "action": "观望",
            }

            # 综合评分
            score = 50
            if rsi <= 30:
                score += 25
            elif rsi >= 70:
                score -= 25
            if position <= 20:
                score += 25
            elif position >= 80:
                score -= 25

            if score >= 70:
                signal["action"] = "买入"
                signal["reason"] = f"评分{score:.0f}"
            elif score <= 30:
                signal["action"] = "卖出"
                signal["reason"] = f"评分{score:.0f}"
            else:
                signal["reason"] = f"评分{score:.0f}"

            signals.append(signal)

        return signals

    def compare_real_vs_sim(self, account):
        """对比实盘和模拟"""
        lines = []
        lines.append("【实盘vs模拟对比】")
        lines.append("")

        # 实盘
        real_total = 0
        real_cost = 0
        for name, info in REAL_HOLDINGS.items():
            data = get_realtime_data(info["code"])
            if data:
                value = data["price"] * info["shares"]
                cost = info["cost"] * info["shares"]
                real_total += value
                real_cost += cost

        real_profit = real_total - real_cost
        real_profit_pct = real_profit / real_cost * 100 if real_cost > 0 else 0

        lines.append(f"实盘:")
        lines.append(f"成本{real_cost/10000:.2f}万")
        lines.append(f"市值{real_total/10000:.2f}万")
        lines.append(f"盈亏{real_profit/10000:+.2f}万({real_profit_pct:+.2f}%)")
        lines.append("")

        # 模拟
        sim_total = account.get_total_value()
        sim_profit_pct = (sim_total - INITIAL_CAPITAL) / INITIAL_CAPITAL * 100

        lines.append(f"模拟:")
        lines.append(f"初始{INITIAL_CAPITAL/10000:.2f}万")
        lines.append(f"当前{sim_total/10000:.2f}万")
        lines.append(f"收益率{sim_profit_pct:+.2f}%")
        lines.append("")

        # 对比结论
        if sim_profit_pct > real_profit_pct:
            outperformance = sim_profit_pct - real_profit_pct
            lines.append(f"模拟跑赢实盘{outperformance:.2f}%")
        else:
            lines.append(f"模拟落后实盘")

        return "\n".join(lines)


# ==================== 通知发送 ====================

def send_notification(title, content):
    """发送微信通知"""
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

class SimulatedTradingSystem:
    """模拟交易系统"""

    def __init__(self):
        self.account = SimulatedAccount(DATA_FILE)
        self.analyzer = StrategyAnalyzer()
        self.last_signals = {}
        self.last_summary_time = 0

    def run(self):
        """主运行循环"""
        print("=" * 50)
        print(" 模拟交易系统 ".center(40))
        print("=" * 50)
        print(f" 初始资金: {INITIAL_CAPITAL/10000:.1f}万 ")
        if T_CONFIG:
            print(f" 做T标的: {list(T_CONFIG.keys())} ")
        if WATCHLIST:
            print(f" 监控股票: {list(WATCHLIST.keys())} ")
        print("=" * 50)
        print()

        while True:
            try:
                now = datetime.datetime.now()

                # 只在交易时间运行
                if not (now.weekday() < 5 and ((930 <= now.hour*100 + now.minute <= 1130) or (1300 <= now.hour*100 + now.minute <= 1500))):
                    print(f"\r[{now.strftime('%H:%M:%S')}] 闭市中... ", end="")
                    time.sleep(60)
                    continue

                # 分析做T信号
                for stock_name in T_CONFIG.keys():
                    signal = self.analyzer.analyze_t_signal(stock_name)
                    if signal and signal["action"] in ["买入", "卖出"]:
                        signal_key = f"{stock_name}_{signal['action']}_{int(signal['price'])}"

                        # 避免重复通知
                        if signal_key not in self.last_signals or now.timestamp() - self.last_signals[signal_key] > 600:
                            # 发送信号通知
                            content = f"【{signal['action']}信号】{stock_name}\n\n"
                            content += f"价格: {signal['price']:.2f}元\n"
                            content += f"涨跌: {signal['change_pct']:+.2f}%\n"
                            content += f"RSI: {signal['rsi']:.1f}\n"
                            content += f"日内位置: {signal['position']:.0f}%\n"
                            content += "\n触发原因:\n"
                            for reason in signal["reason"]:
                                content += f"•{reason}\n"

                            # 模拟执行（仅记录）
                            shares = T_CONFIG[stock_name]["t_shares"]
                            content += "\n【模拟执行】\n"
                            content += f"操作: {signal['action']} {shares}股\n"
                            content += f"金额: {signal['price'] * shares:.2f}元\n"
                            content += "\n请您根据信号手动交易"

                            send_notification(f"【{signal['action']}信号】{stock_name}", content)
                            self.last_signals[signal_key] = now.timestamp()

                            # 实际执行模拟交易
                            if signal['action'] == "买入":
                                self.account.execute_trade("买入", stock_name, signal['price'], shares, "做T买入")
                            elif signal['action'] == "卖出":
                                self.account.execute_trade("卖出", stock_name, signal['price'], shares, "做T卖出")
                            self.account.save_data()

                # 分析监控股票
                watch_signals = self.analyzer.analyze_watchlist_signals()
                buy_watch = [s for s in watch_signals if s["action"] == "买入"]
                if buy_watch:
                    content = "【选股信号】\n\n"
                    for s in buy_watch[:3]:
                        content += f"{s['name']} {s['code']}\n"
                        content += f"价格: {s['price']:.2f}元\n"
                        content += f"理由: {s['reason']}\n"
                        content += "\n"
                    send_notification("【选股信号】", content)

                # 每10分钟发送账户摘要
                if now.timestamp() - self.last_summary_time >= 600:
                    summary = self.account.get_summary()
                    comparison = self.analyzer.compare_real_vs_sim(self.account)

                    full_content = summary + "\n\n" + comparison
                    send_notification("【模拟账户摘要】", full_content)
                    self.last_summary_time = now.timestamp()

                # 状态显示
                total_value = self.account.get_total_value()
                return_pct = (total_value - INITIAL_CAPITAL) / INITIAL_CAPITAL * 100
                print(f"\r[{now.strftime('%H:%M:%S')}] 模拟资产{total_value/10000:.2f}万 ({return_pct:+.2f}%) | ", end="")

                time.sleep(30)  # 30秒检查一次

            except KeyboardInterrupt:
                print("\n\n模拟交易系统已停止")
                break
            except Exception as e:
                print(f"\n异常: {e}")
                time.sleep(10)


if __name__ == "__main__":
    system = SimulatedTradingSystem()
    system.run()
