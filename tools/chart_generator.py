#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股价波形图生成器
生成股价、MACD、KDJ、RSI、成交量图表
"""

import matplotlib
matplotlib.use('Agg')  # 无GUI后端
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime
import os

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

# 图表保存目录
CHART_DIR = os.path.join(os.path.dirname(__file__), 'charts')
os.makedirs(CHART_DIR, exist_ok=True)


class StockChartGenerator:
    """股票图表生成器"""

    @staticmethod
    def generate_full_chart(name, code, kline_data, current_price=None):
        """
        生成完整股票图表
        包含：股价走势、成交量、MACD、KDJ、RSI
        """
        if not kline_data or not kline_data.get('closes'):
            return None

        fig = plt.figure(figsize=(12, 10))
        fig.suptitle(f'{name}({code}) 技术分析图表', fontsize=16, fontweight='bold')

        # 转换日期
        dates = [datetime.strptime(d, '%Y-%m-%d') for d in kline_data['dates']]
        closes = kline_data['closes']
        highs = kline_data['highs']
        lows = kline_data['lows']
        volumes = kline_data['volumes']

        # 子图1: 股价 + 成交量
        ax1 = plt.subplot(4, 1, 1)
        ax1.plot(dates, closes, 'b-', linewidth=1.5, label='收盘价')
        ax1.fill_between(dates, lows, highs, alpha=0.2, color='gray', label='日内波动')
        if current_price:
            ax1.axhline(y=current_price, color='r', linestyle='--', linewidth=2, label=f'当前价: {current_price:.2f}')
        ax1.set_ylabel('价格(元)', fontsize=10)
        ax1.legend(loc='upper left', fontsize=8)
        ax1.grid(True, alpha=0.3)
        ax1.set_title('价格走势', fontsize=12)

        # 成交量（右侧Y轴）
        ax1_vol = ax1.twinx()
        colors = ['g' if closes[i] >= closes[i-1] else 'r' for i in range(1, len(closes))]
        colors.insert(0, 'gray')
        ax1_vol.bar(dates, volumes, color=colors, alpha=0.3, width=0.8)
        ax1_vol.set_ylabel('成交量(万手)', fontsize=10)

        # 子图2: MACD
        ax2 = plt.subplot(4, 1, 2)
        from stock_monitor_pro import TechnicalIndicators
        dif, dea, macd_bar, trend = TechnicalIndicators.macd(closes)
        if dif is not None:
            # 计算MACD历史数据
            macd_lines = TechnicalIndicators._calc_macd_history(closes)
            if macd_lines:
                # MACD数据比原始数据少，需要对齐日期
                macd_dates = dates[-len(macd_lines):]
                ax2.plot(macd_dates, [m['dif'] for m in macd_lines], 'r-', linewidth=1, label='DIF')
                ax2.plot(macd_dates, [m['dea'] for m in macd_lines], 'b-', linewidth=1, label='DEA')
                # 柱状图
                bars = [m['macd'] for m in macd_lines]
                bar_colors = ['r' if b >= 0 else 'g' for b in bars]
                ax2.bar(macd_dates, bars, color=bar_colors, alpha=0.3, width=0.8)
        ax2.set_ylabel('MACD', fontsize=10)
        ax2.legend(loc='upper left', fontsize=8)
        ax2.grid(True, alpha=0.3)
        ax2.axhline(y=0, color='black', linestyle='-', linewidth=0.5)

        # 子图3: KDJ
        ax3 = plt.subplot(4, 1, 3)
        kdj_data = TechnicalIndicators._calc_kdj_history(highs, lows, closes)
        if kdj_data:
            k_values = [k['k'] for k in kdj_data]
            d_values = [k['d'] for k in kdj_data]
            j_values = [k['j'] for k in kdj_data]
            ax3.plot(dates, k_values, 'r-', linewidth=1, label='K')
            ax3.plot(dates, d_values, 'b-', linewidth=1, label='D')
            ax3.plot(dates, j_values, 'g-', linewidth=1, label='J')
        ax3.set_ylabel('KDJ', fontsize=10)
        ax3.set_ylim(0, 100)
        ax3.axhline(y=80, color='r', linestyle='--', alpha=0.5, label='超买线')
        ax3.axhline(y=20, color='g', linestyle='--', alpha=0.5, label='超卖线')
        ax3.legend(loc='upper left', fontsize=8)
        ax3.grid(True, alpha=0.3)

        # 子图4: RSI
        ax4 = plt.subplot(4, 1, 4)
        rsi_data = TechnicalIndicators._calc_rsi_history(closes)
        if rsi_data:
            # RSI数据前面有period个无效值(50)，需要对齐日期
            rsi_dates = dates[-len(rsi_data):]
            ax4.plot(rsi_dates, rsi_data, 'purple', linewidth=1.5, label='RSI')
        ax4.set_ylabel('RSI', fontsize=10)
        ax4.set_ylim(0, 100)
        ax4.axhline(y=70, color='r', linestyle='--', alpha=0.5, label='超买线')
        ax4.axhline(y=30, color='g', linestyle='--', alpha=0.5, label='超卖线')
        ax4.legend(loc='upper left', fontsize=8)
        ax4.grid(True, alpha=0.3)

        # 格式化X轴日期
        for ax in [ax1, ax2, ax3, ax4]:
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
            plt.setp(ax.xaxis.get_majorticklabels(), rotation=45)

        plt.tight_layout()

        # 保存图表
        filename = f'{code}_{datetime.now().strftime("%Y%m%d_%H%M")}.png'
        filepath = os.path.join(CHART_DIR, filename)
        plt.savefig(filepath, dpi=100, bbox_inches='tight')
        plt.close(fig)

        return filepath

    @staticmethod
    def generate_mini_chart(name, code, kline_data, current_price=None):
        """
        生成迷你图表（用于微信通知）
        单张图包含主要信息
        """
        if not kline_data or not kline_data.get('closes'):
            return None

        fig, axes = plt.subplots(2, 2, figsize=(10, 6))
        fig.suptitle(f'{name}({code})', fontsize=14, fontweight='bold')

        dates = [datetime.strptime(d, '%Y-%m-%d') for d in kline_data['dates']]
        closes = kline_data['closes']
        highs = kline_data['highs']
        lows = kline_data['lows']
        volumes = kline_data['volumes']

        # 1. 价格走势
        ax1 = axes[0, 0]
        ax1.plot(dates, closes, 'b-', linewidth=1.5)
        ax1.fill_between(dates, lows, highs, alpha=0.2)
        if current_price:
            ax1.axhline(y=current_price, color='r', linestyle='--', linewidth=2)
        ax1.set_title('价格走势', fontsize=10)
        ax1.grid(True, alpha=0.3)
        ax1.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
        plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45)

        # 2. MACD
        ax2 = axes[0, 1]
        from stock_monitor_pro import TechnicalIndicators
        macd_lines = TechnicalIndicators._calc_macd_history(closes)
        if macd_lines:
            # MACD数据比原始数据少，需要对齐日期
            macd_dates = dates[-len(macd_lines):]
            ax2.plot(macd_dates, [m['dif'] for m in macd_lines], 'r-', linewidth=1, label='DIF')
            ax2.plot(macd_dates, [m['dea'] for m in macd_lines], 'b-', linewidth=1, label='DEA')
        ax2.set_title('MACD', fontsize=10)
        ax2.grid(True, alpha=0.3)
        ax2.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
        ax2.legend(fontsize=8)
        ax2.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
        plt.setp(ax2.xaxis.get_majorticklabels(), rotation=45)

        # 3. KDJ
        ax3 = axes[1, 0]
        kdj_data = TechnicalIndicators._calc_kdj_history(highs, lows, closes)
        if kdj_data:
            ax3.plot(dates, [k['k'] for k in kdj_data], 'r-', linewidth=1, label='K')
            ax3.plot(dates, [k['d'] for k in kdj_data], 'b-', linewidth=1, label='D')
        ax3.set_title('KDJ', fontsize=10)
        ax3.set_ylim(0, 100)
        ax3.axhline(y=80, color='r', linestyle='--', alpha=0.5)
        ax3.axhline(y=20, color='g', linestyle='--', alpha=0.5)
        ax3.grid(True, alpha=0.3)
        ax3.legend(fontsize=8)
        ax3.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
        plt.setp(ax3.xaxis.get_majorticklabels(), rotation=45)

        # 4. RSI
        ax4 = axes[1, 1]
        rsi_data = TechnicalIndicators._calc_rsi_history(closes)
        if rsi_data:
            # RSI数据前面有period个无效值(50)，需要对齐日期
            rsi_dates = dates[-len(rsi_data):]
            ax4.plot(rsi_dates, rsi_data, 'purple', linewidth=1.5)
        ax4.set_title('RSI', fontsize=10)
        ax4.set_ylim(0, 100)
        ax4.axhline(y=70, color='r', linestyle='--', alpha=0.5)
        ax4.axhline(y=30, color='g', linestyle='--', alpha=0.5)
        ax4.grid(True, alpha=0.3)
        ax4.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
        plt.setp(ax4.xaxis.get_majorticklabels(), rotation=45)

        plt.tight_layout()

        # 保存图表
        filename = f'{code}_mini_{datetime.now().strftime("%Y%m%d_%H%M")}.png'
        filepath = os.path.join(CHART_DIR, filename)
        plt.savefig(filepath, dpi=100, bbox_inches='tight')
        plt.close(fig)

        return filepath


# 添加辅助方法到TechnicalIndicators类
def _calc_macd_history(prices, fast=12, slow=26, signal=9):
    """计算MACD历史数据"""
    result = []
    ema_fast_list = []
    ema_slow_list = []

    for i, price in enumerate(prices):
        if i == 0:
            ema_fast = price
            ema_slow = price
        else:
            multiplier_fast = 2 / (fast + 1)
            multiplier_slow = 2 / (slow + 1)
            ema_fast = (price * multiplier_fast) + (ema_fast_list[-1] * (1 - multiplier_fast))
            ema_slow = (price * multiplier_slow) + (ema_slow_list[-1] * (1 - multiplier_slow))

        ema_fast_list.append(ema_fast)
        ema_slow_list.append(ema_slow)

        if len(ema_fast_list) >= slow:
            dif = ema_fast - ema_slow
            if len(result) == 0:
                dea = dif
            else:
                dea = (dif * 0.2) + (result[-1]['dea'] * 0.8)
            macd = (dif - dea) * 2
            result.append({'dif': dif, 'dea': dea, 'macd': macd})

    return result


def _calc_kdj_history(highs, lows, closes, n=9):
    """计算KDJ历史数据"""
    result = []
    k = 50
    d = 50

    for i in range(len(closes)):
        if i < n - 1:
            result.append({'k': 50, 'd': 50, 'j': 50})
            continue

        recent_high = max(highs[i-n+1:i+1])
        recent_low = min(lows[i-n+1:i+1])
        current_close = closes[i]

        if recent_high == recent_low:
            rsv = 50
        else:
            rsv = (current_close - recent_low) / (recent_high - recent_low) * 100

        k = (2/3) * k + (1/3) * rsv
        d = (2/3) * d + (1/3) * k
        j = 3 * k - 2 * d

        result.append({'k': k, 'd': d, 'j': j})

    return result


def _calc_rsi_history(prices, period=14):
    """计算RSI历史数据"""
    result = []

    for i in range(len(prices)):
        if i < period:
            result.append(50)
            continue

        gains = []
        losses = []
        for j in range(i - period + 1, i + 1):
            change = prices[j] - prices[j-1]
            gains.append(max(0, change))
            losses.append(max(0, -change))

        avg_gain = sum(gains) / period
        avg_loss = sum(losses) / period

        if avg_loss == 0:
            rsi = 100
        else:
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))

        result.append(rsi)

    return result
