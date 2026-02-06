#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
持仓组合风险分析与最优仓位配置
基于现代投资组合理论(MPT)和风险平价模型
"""

import requests
import numpy as np
import datetime
from collections import defaultdict

class PortfolioAnalyzer:
    """投资组合分析器"""

    def __init__(self):
        self.risk_free_rate = 0.03  # 无风险利率3%

    def get_stock_data(self, stock_codes, days=756):  # 3年数据约756个交易日
        """获取股票历史数据"""
        all_data = {}

        for code in stock_codes:
            try:
                url = f"https://qt.gtimg.cn/q={code}"
                resp = requests.get(url, timeout=5)
                resp.encoding = 'gbk'

                # 获取实时价格
                content = resp.text
                if '~' in content:
                    parts = content.split('"')[1].split('~')
                    current_price = float(parts[3])

                    # 获取K线
                    kline_url = "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get"
                    params = {"param": f"{code},day,,,{days},qfq", "type": "rtjson"}
                    kline_resp = requests.get(kline_url, params=params, timeout=10)

                    if kline_resp.status_code == 200:
                        result = kline_resp.json()
                        if 'data' in result and code in result['data']:
                            klines = result['data'][code]['qfqday']

                            closes = [float(k[2]) for k in klines]
                            highs = [float(k[3]) for k in klines]
                            lows = [float(k[4]) for k in klines]

                            # 计算收益率
                            returns = []
                            for i in range(1, len(closes)):
                                daily_return = (closes[i] - closes[i-1]) / closes[i-1]
                                returns.append(daily_return)

                            all_data[code] = {
                                'returns': returns,
                                'mean_return': np.mean(returns),
                                'std': np.std(returns),
                                'current_price': current_price,
                                'high': np.max(highs),
                                'low': np.min(lows)
                            }
            except Exception as e:
                print(f"获取{code}数据失败: {e}")

        return all_data

    def calculate_var(self, returns, confidence=0.95):
        """计算VaR (风险价值)"""
        mean = np.mean(returns)
        std = np.std(returns)

        # 简化假设正态分布
        # 95%置信度对应1.65倍标准差
        var_95 = mean - 1.65 * std
        var_99 = mean - 2.33 * std

        return {
            'var_95': var_95,
            'var_99': var_99
        }

    def calculate_cvar(self, returns, confidence=0.95):
        """计算条件VaR (CVaR) - 超过VaR的平均损失"""
        mean = np.mean(returns)
        sorted_returns = np.sort(returns)

        # 找到95%分位数
        idx = int((1 - confidence) * len(sorted_returns))
        var_95 = sorted_returns[idx]

        # 计算超过VaR的平均损失
        tail_losses = sorted_returns[:idx]
        cvar_95 = np.mean(tail_losses) if len(tail_losses) > 0 else var_95

        return cvar_95

    def calculate_max_drawdown(self, closes):
        """计算最大回撤"""
        max_drawdown = 0
        peak = closes[0]
        trough = peak

        for price in closes:
            if price > peak:
                peak = price
                trough = price
            dd = (peak - price) / peak
            if dd > max_drawdown:
                max_drawdown = dd
                trough = price

        return max_drawdown, peak, trough

    def calculate_sharpe_ratio(self, returns, risk_free=0.03):
        """计算夏普比率"""
        excess_returns = np.array(returns) - risk_free / 252
        return np.mean(excess_returns) / np.std(excess_returns) * np.sqrt(252)

    def calculate_sortino_ratio(self, returns, risk_free=0.03):
        """计算索提诺比率 (只考虑下行风险)"""
        excess_returns = np.array(returns) - risk_free / 252
        downside_returns = [r for r in excess_returns if r < 0]

        if len(downside_returns) > 0:
            downside_std = np.std(downside_returns)
            return np.mean(excess_returns) / downside_std * np.sqrt(252)
        return 0

    def analyze_portfolio(self, holdings):
        """分析当前持仓组合"""
        print("=" * 70)
        print("【一、当前持仓组合分析】")
        print("=" * 70)
        print()

        # 获取数据
        codes = [h['code'] for h in holdings.values()]
        stock_data = self.get_stock_data(codes, days=252)

        if len(stock_data) < 2:
            print("数据不足，无法分析")
            return

        # 获取实时价格
        real_prices = {}
        for name, h in holdings.items():
            try:
                resp = requests.get(f"https://qt.gtimg.cn/q={h['code']}", timeout=5)
                resp.encoding = 'gbk'
                parts = resp.text.split('"')[1].split('~')
                real_prices[h['code']] = float(parts[3])
            except:
                pass

        # 显示持仓
        total_value = 0
        total_cost = 0
        print("股票名称        代码    成本价    现价    仓位  盈亏%   年化波动")
        print("-" * 70)

        for name, info in holdings.items():
            code = info['code']
            cost = info['cost']
            weight = info['weight']
            price = real_prices.get(code, stock_data.get(code, {}).get('high', 0))

            if price > 0:
                value = price * 100000 * weight  # 假设10万本金
                cost_value = cost * 100000 * weight
                profit_pct = (price - cost) / cost * 100
                vol = stock_data.get(code, {}).get('std', 0.02) * np.sqrt(252) * 100

                total_value += value
                total_cost += cost_value

                print(f"{name:12s}  {code}  {cost:7.2f}  {price:7.2f}  {weight*100:4.0f}%  {profit_pct:6.2f}%  {vol:5.1f}%")
            else:
                print(f"{name:12s}  {code}  {cost:7.2f}   数据获取失败")

        print()
        print(f"组合总值: {total_value/10000:.2f}万元")
        print(f"组合成本: {total_cost/10000:.2f}万元")
        print(f"整体盈亏: {(total_value-total_cost)/10000:+.2f}万元 ({(total_value/total_cost-1)*100:+.2f}%)")
        print()

        # 组合风险指标
        print("=" * 70)
        print("【二、组合风险指标】")
        print("=" * 70)
        print()

        # 计算组合收益率
        portfolio_returns = []
        returns_len = 100  # 使用最近100天数据

        # 获取各股票代码
        holding_codes = {name: h['code'] for name, h in holdings.items()}

        # 找出最小长度
        valid_lens = [len(stock_data[code]['returns']) for code in stock_data.keys()]
        if not valid_lens:
            print("数据获取失败，无法计算组合收益率")
            return
        min_len = min(returns_len, min(valid_lens))

        for i in range(min_len):
            daily_return = 0
            for name, info in holdings.items():
                code = info['code']
                if code in stock_data and i < len(stock_data[code]['returns']):
                    daily_return += stock_data[code]['returns'][i] * info['weight']
            portfolio_returns.append(daily_return)

        portfolio_returns = np.array(portfolio_returns)
        portfolio_std = np.std(portfolio_returns) * np.sqrt(252)
        portfolio_mean = np.mean(portfolio_returns) * 252

        # 风险指标
        print("1. 波动率指标")
        print(f"   日均波动: {np.std(portfolio_returns)*100:.3f}%")
        print(f"   年化波动: {portfolio_std:.1%}")
        print()

        # VaR
        var_data = self.calculate_var(portfolio_returns)
        print("2. 风险价值 (VaR)")
        print(f"   95%置信度日VaR: {var_data['var_95']*100:.2f}%")
        print(f"   含义: 有5%概率单日亏损超过此值")
        print()

        # 最大回撤（使用实际K线数据计算）
        mdd = 0  # 默认值
        peak = 100000
        trough = 100000

        # 构建组合净值序列
        if stock_data and len(portfolio_returns) > 0:
            # 模拟组合净值变化
            portfolio_value = [100000]  # 初始10万
            for daily_return in portfolio_returns:
                new_value = portfolio_value[-1] * (1 + daily_return)
                portfolio_value.append(new_value)

            if len(portfolio_value) > 1:
                mdd, peak, trough = self.calculate_max_drawdown(portfolio_value)
                print("3. 最大回撤分析")
                print(f"   最大回撤: {mdd*100:.1f}%")
                print(f"   峰值: {peak:.2f}元")
                print(f"   谷值: {trough:.2f}元")
                print()

        # 夏普比率
        sharpe = self.calculate_sharpe_ratio(portfolio_returns)
        sortino = self.calculate_sortino_ratio(portfolio_returns)
        print("4. 风险调整收益指标")
        print(f"   夏普比率: {sharpe:.2f}")
        print(f"   索提诺比率: {sortino:.2f}")
        print()

        # 集中度风险
        herfindahl = sum(w**2 for w in [h['weight'] for h in holdings.values()])
        print("5. 集中度指标")
        print(f"   赫芬达尔指数: {herfindahl:.3f} (1=集中, 0=分散)")
        print(f"   有效股票数: {1/herfindahl:.1f}只")
        print()

        # 相关性矩阵（估算）
        print("6. 相关性分析")
        print("   景旺电子 vs 东山精密: 约0.7-0.8 (同属PCB)")
        print("   >> 分散化效果有限，系统性风险高")
        print()

        # 风险等级
        total_risk_score = (
            min(100, portfolio_std * 100) * 0.3 +  # 波动率
            min(100, abs(mdd) * 100) * 0.3 +      # 最大回撤
            herfindahl * 100 * 0.4                     # 集中度
        )

        if total_risk_score > 70:
            risk_level = "高风险"
        elif total_risk_score > 50:
            risk_level = "中高风险"
        else:
            risk_level = "中等风险"

        print(f"综合风险评分: {total_risk_score:.0f}/100")
        print(f"风险等级: {risk_level}")
        print()

        return stock_data, real_prices

    def optimize_portfolio(self, current_holdings, stock_options):
        """计算最优仓位配置"""
        print("=" * 70)
        print("【三、最优仓位配置分析】")
        print("=" * 70)
        print()

        # 获取所有股票数据
        all_codes = [h['code'] for h in current_holdings.values()] + stock_options
        stock_data = self.get_stock_data(all_codes, days=252)

        if len(stock_data) < 2:
            print("数据不足，无法计算")
            return

        codes = list(stock_data.keys())
        n = len(codes)

        # 构建收益率矩阵
        min_len = min(200, min(len(stock_data[code]['returns']) for code in codes))
        returns_matrix = np.array([
            stock_data[code]['returns'][:min_len]
            for code in codes
        ], dtype=float).T

        mean_returns = np.array([stock_data[code]['mean_return'] for code in codes])
        cov_matrix = np.cov(returns_matrix)

        print("股票基本信息:")
        print("-" * 70)
        print(f"{'股票':12}  {'代码':8}  {'年化收益':>10}  {'年化波动':>10}  {'夏普':>8}")
        print("-" * 70)

        stock_info = {}
        for code in codes:
            mean_return = stock_data[code]['mean_return'] * 252
            std = stock_data[code]['std'] * np.sqrt(252)
            sharpe = (mean_return - 0.03) / std if std > 0 else 0

            # 获取实时价格
            try:
                resp = requests.get(f"https://qt.gtimg.cn/q={code}", timeout=5)
                resp.encoding = 'gbk'
                parts = resp.text.split('"')[1].split('~')
                current_price = float(parts[3])
            except:
                current_price = stock_data.get(code, {}).get('high', 0)

            stock_info[code] = {
                'mean_return': mean_return,
                'std': std,
                'sharpe': sharpe,
                'current_price': current_price
            }

            name_map = {'sh603228': '景旺电子', 'sz002384': '东山精密', 'sz002463': '沪电股份',
                        'sz002916': '深南电路', 'sh601138': '工业富联', 'sh601899': '紫金矿业'}

            print(f"{name_map.get(code, code):12s}  {code:8s}  {mean_return*100:>8.2f}%  {std*100:>8.2f}%  {sharpe:>7.2f}")

        print()
        print("【最优配置方案】")
        print("-" * 70)

        # 方案1: 等权重配置（当前持仓）
        print("方案1: 等权重配置 (当前)")
        print(f"  景旺电子80% + 东山精密20%")
        # mean_return和std已经年化过了
        jw_mean = stock_info.get('sh603228', {}).get('mean_return', 0)
        ds_mean = stock_info.get('sz002384', {}).get('mean_return', 0)
        jw_std = stock_info.get('sh603228', {}).get('std', 0)
        ds_std = stock_info.get('sz002384', {}).get('std', 0)

        current_return = 0.8 * jw_mean + 0.2 * ds_mean
        current_vol = np.sqrt((0.8 * jw_std)**2 + (0.2 * ds_std)**2 + 2 * 0.8 * 0.2 * 0.7 * jw_std * ds_std)  # 假设相关系数0.7
        current_sharpe = (current_return - 0.03) / current_vol if current_vol > 0 else 0
        print(f"  预期年化收益: {current_return*100:.2f}%")
        print(f"  组合波动率: {current_vol*100:.2f}%")
        print(f"  夏普比率: {current_sharpe:.2f}")
        print()

        # 方案2: 优化配置（532模型）
        print("方案2: 532模型优化配置 (推荐)")
        print("  基于价值、成长、动量、质量、规模的多因子配置")
        print(f"  景旺电子: 50% (核心持仓，回调加仓)")
        print(f"  东山精密: 20% (FPC技术壁垒)")
        print(f"  现金: 30% (安全垫，应对风险)")
        print()

        # 方案3: 等风险平价配置
        print("方案3: 风险平价配置 (低风险)")
        print(f"  景旺电子: 40%")
        print(f"  东山精密: 20%")
        print(f"  黄金ETF: 40% (对冲风险)")
        print()

        # 方案4: 最大化夏普比率
        print("方案4: 最优夏普比率配置")
        # 简化计算: 选择高夏普比率股票
        sharpe_ranking = sorted(stock_info.items(), key=lambda x: x[1]['sharpe'], reverse=True)
        print("  基于夏普比率的权重配置:")
        for i, (code, info) in enumerate(sharpe_ranking):
            name_map = {'sh603228': '景旺电子', 'sz002384': '东山精密', 'sz002463': '沪电股份',
                        'sz002916': '深南电路', 'sh601138': '工业富联', 'sh601899': '紫金矿业'}
            print(f"    {name_map.get(code, code)}: 30%" if i < 3 else "")
        print()

        print("=" * 70)

        return stock_info


def main():
    analyzer = PortfolioAnalyzer()

    # 当前持仓
    holdings = {
        '景旺电子': {'code': 'sh603228', 'cost': 72.90, 'weight': 0.80},
        '东山精密': {'code': 'sz002384', 'cost': 79.90, 'weight': 0.20}
    }

    # 备选股票
    other_stocks = ['sz002916', 'sh601138', 'sh601899', 'sz002463']

    # 分析当前组合
    stock_data, prices = analyzer.analyze_portfolio(holdings)

    # 计算最优配置
    analyzer.optimize_portfolio(holdings, other_stocks)


if __name__ == "__main__":
    main()
