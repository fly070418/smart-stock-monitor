#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
筛选报告生成器
生成全市场筛选TOP100报告
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
from datetime import datetime
from typing import List, Dict
from collections import Counter
from utils.logger import get_logger
from config_loader import get_config

logger = get_logger("ScreeningReport")


class ScreeningReportGenerator:
    """筛选报告生成器"""

    def __init__(self):
        """初始化"""
        self.config = get_config()

    def generate_report(self, top_stocks: List[Dict]) -> Dict:
        """
        生成筛选报告

        Args:
            top_stocks: TOP股票列表

        Returns:
            报告字典
        """
        logger.info("生成筛选报告...")

        report_time = datetime.now()

        # 统计板块分布
        sector_distribution = self._analyze_sector_distribution(top_stocks)

        # 统计评分分布
        score_stats = self._analyze_score_distribution(top_stocks)

        # 生成TOP榜单
        ranking = self._generate_ranking(top_stocks)

        # 生成报告
        report = {
            'report_time': report_time.strftime('%Y-%m-%d %H:%M:%S'),
            'total_stocks': len(top_stocks),
            'sector_distribution': sector_distribution,
            'score_stats': score_stats,
            'ranking': ranking,
        }

        # 保存报告到文件
        self._save_report_to_file(report)

        logger.info(f"报告生成完成，TOP {len(top_stocks)} 股票")
        return report

    def _analyze_sector_distribution(self, top_stocks: List[Dict]) -> Dict:
        """分析板块分布"""
        # 简化处理：使用首字母作为板块分类
        # 实际应用中可以从配置或API获取真实板块信息
        sectors = []
        for stock in top_stocks:
            name = stock['name']
            # 简单分类逻辑
            if '银行' in name:
                sector = '金融'
            elif any(x in name for x in ['保险', '证券', '信托']):
                sector = '金融'
            elif any(x in name for x in ['科技', '软件', '信息', '网络', '数据']):
                sector = '科技'
            elif any(x in name for x in ['医药', '生物', '健康']):
                sector = '医药'
            elif any(x in name for x in ['能源', '电力', '煤炭', '石油']):
                sector = '能源'
            elif any(x in name for x in ['制造', '机械', '设备']):
                sector = '制造'
            elif any(x in name for x in ['消费', '食品', '饮料', '零售']):
                sector = '消费'
            else:
                sector = '其他'

            sectors.append(sector)

        # 统计
        counter = Counter(sectors)
        total = len(sectors)

        distribution = {}
        for sector, count in counter.most_common():
            distribution[sector] = {
                'count': count,
                'percentage': round(count / total * 100, 1)
            }

        return distribution

    def _analyze_score_distribution(self, top_stocks: List[Dict]) -> Dict:
        """分析评分分布"""
        # 兼容score和total_score两种字段名
        scores = []
        for s in top_stocks:
            if 'score' in s:
                scores.append(s['score'])
            elif 'total_score' in s:
                scores.append(s['total_score'])

        if not scores:
            return {}

        return {
            'max': round(max(scores), 2),
            'min': round(min(scores), 2),
            'avg': round(sum(scores) / len(scores), 2),
            'median': round(sorted(scores)[len(scores) // 2], 2),
        }

    def _generate_ranking(self, top_stocks: List[Dict]) -> List[Dict]:
        """生成榜单"""
        ranking = []

        for i, stock in enumerate(top_stocks, 1):
            # 兼容score和total_score两种字段名
            score_value = stock.get('score', stock.get('total_score', 0))

            item = {
                'rank': i,
                'code': stock.get('code', ''),
                'name': stock.get('name', ''),
                'score': score_value,
                'price': stock.get('price', 0),
                'change_pct': stock.get('change_pct', 0),
                'history': stock.get('score_details', {}).get('历史表现', 0),
                'technical': stock.get('score_details', {}).get('技术面', 0),
                'money': stock.get('score_details', {}).get('资金面', 0),
                'fundamental': stock.get('score_details', {}).get('基本面', 0),
            }
            ranking.append(item)

        return ranking

    def _save_report_to_file(self, report: Dict):
        """保存报告到文件"""
        try:
            reports_dir = "reports/screening"
            os.makedirs(reports_dir, exist_ok=True)

            today = datetime.now().strftime('%Y%m%d')
            report_file = f"{reports_dir}/screening_{today}.json"

            with open(report_file, 'w', encoding='utf-8') as f:
                json.dump(report, f, ensure_ascii=False, indent=2)

            logger.info(f"报告已保存: {report_file}")

        except Exception as e:
            logger.error(f"保存报告失败: {e}")

    def format_report_text(self, report: Dict) -> str:
        """格式化报告为文本"""
        lines = []
        lines.append("=" * 60)
        lines.append(f"【A股全市场筛选报告】")
        lines.append("=" * 60)
        lines.append(f"生成时间: {report['report_time']}")
        lines.append(f"筛选数量: TOP {report['total_stocks']}")
        lines.append("")

        # 评分统计
        stats = report['score_stats']
        lines.append("【评分统计】")
        lines.append(f"最高分: {stats.get('max', 0)}")
        lines.append(f"最低分: {stats.get('min', 0)}")
        lines.append(f"平均分: {stats.get('avg', 0)}")
        lines.append(f"中位数: {stats.get('median', 0)}")
        lines.append("")

        # 板块分布
        lines.append("【板块分布】")
        for sector, data in report['sector_distribution'].items():
            lines.append(f"{sector}: {data['count']}只 ({data['percentage']}%)")
        lines.append("")

        # TOP 20
        lines.append("【TOP 20 榜单】")
        lines.append("-" * 60)
        for item in report['ranking'][:20]:
            lines.append(
                f"{item['rank']:3d}. {item['name']:8s} {item['code']:10s} "
                f"{item['score']:6.1f}分 | "
                f"历:{item['history']:4.1f} "
                f"技:{item['technical']:5.1f} "
                f"资:{item['money']:4.1f} "
                f"基:{item['fundamental']:4.1f}"
            )
        lines.append("")

        # 详细评分因子（TOP 10）
        lines.append("【TOP 10 详细评分】")
        lines.append("-" * 60)
        for item in report['ranking'][:10]:
            lines.append(f"{item['rank']}. {item['name']} ({item['code']}) - {item['score']}分")
            lines.append(f"   价格: {item['price']:.2f}  涨跌幅: {item['change_pct']:.2f}%")
            lines.append(f"   历史表现: {item['history']:.1f}/40  "
                       f"技术面: {item['technical']:.1f}/80  "
                       f"资金面: {item['money']:.1f}/50  "
                       f"基本面: {item['fundamental']:.1f}/80")
            lines.append("")

        lines.append("=" * 60)

        return "\n".join(lines)

    def send_report_notification(self, report: Dict):
        """发送报告通知"""
        try:
            from utils.notification import send_notification

            title = f"📊 全市场筛选报告 TOP{report['total_stocks']}"
            content = self.format_report_text(report)

            # Server酱有长度限制，截取前面部分
            if len(content) > 1900:  # 留一些余量
                content = content[:1900] + "\n...(内容已截断，完整报告请查看文件)"

            send_notification(title, content)
            logger.info("报告通知已发送")

        except Exception as e:
            logger.error(f"发送报告通知失败: {e}")


if __name__ == "__main__":
    # 测试报告生成
    from analysis.market_screening import screen_top_stocks

    logger.info("获取TOP股票...")
    top_stocks = screen_top_stocks(top_n=100)

    logger.info("生成报告...")
    generator = ScreeningReportGenerator()
    report = generator.generate_report(top_stocks)

    print("\n" + generator.format_report_text(report))
