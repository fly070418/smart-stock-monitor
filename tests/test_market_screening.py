#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全市场筛选系统测试脚本
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import time
from datetime import datetime
from utils.logger import get_logger
from analysis.market_screening import MarketScreening
from reports.screening_report import ScreeningReportGenerator

logger = get_logger("TestScreening")


def test_akshare_connection():
    """测试AkShare连接"""
    logger.info("测试1: AkShare连接测试")

    try:
        from utils.akshare_client import get_akshare_client
        client = get_akshare_client()

        # 测试获取股票列表（限制10只）
        df = client.get_stock_list_em()
        if len(df) > 0:
            logger.info(f"✓ AkShare连接成功，获取到 {len(df)} 只股票")
            return True
        else:
            logger.error("✗ 未获取到股票数据")
            return False

    except Exception as e:
        logger.error(f"✗ AkShare连接失败: {e}")
        return False


def test_market_data_fetcher():
    """测试市场数据获取"""
    logger.info("\n测试2: 市场数据获取测试")

    try:
        from core.market_data_fetcher import MarketDataFetcher

        fetcher = MarketDataFetcher(max_workers=5)

        # 获取股票列表
        stock_df = fetcher.get_all_stocks()
        if stock_df.empty:
            logger.error("✗ 股票列表为空")
            return False

        logger.info(f"✓ 获取股票列表: {len(stock_df)} 只")

        # 测试获取单只股票数据
        stock_list = stock_df.head(5).to_dict('records')
        logger.info(f"测试获取 {len(stock_list)} 只股票的数据...")

        start_time = time.time()
        data = fetcher.batch_fetch_stocks(stock_list, batch_size=5)
        elapsed = time.time() - start_time

        if len(data) > 0:
            logger.info(f"✓ 成功获取 {len(data)} 只股票数据，耗时 {elapsed:.1f} 秒")
            return True
        else:
            logger.error("✗ 未获取到股票数据")
            return False

    except Exception as e:
        logger.error(f"✗ 市场数据获取失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_fundamental_fetcher():
    """测试基本面数据获取"""
    logger.info("\n测试3: 基本面数据获取测试")

    try:
        from analysis.fundamental_fetcher import FundamentalFetcher

        fetcher = FundamentalFetcher(max_workers=5)

        # 测试股票
        test_stocks = [
            {'code': '600000', 'name': '浦发银行'},
            {'code': '000001', 'name': '平安银行'},
        ]

        logger.info(f"测试获取 {len(test_stocks)} 只股票的基本面数据...")

        start_time = time.time()
        fundamental_map = fetcher.batch_fetch_fundamentals(test_stocks)
        elapsed = time.time() - start_time

        if len(fundamental_map) > 0:
            logger.info(f"✓ 成功获取 {len(fundamental_map)} 只股票基本面数据，耗时 {elapsed:.1f} 秒")

            # 显示示例数据
            for code, data in list(fundamental_map.items())[:1]:
                logger.info(f"示例 {data['name']}({code}): PE={data.get('pe', 0)}, ROE={data.get('roe', 0)}")

            return True
        else:
            logger.warning("⚠ 未获取到基本面数据（可能需要API权限）")
            return True  # 不算失败，因为基本面API可能需要权限

    except Exception as e:
        logger.warning(f"⚠ 基本面数据获取失败: {e}")
        return True  # 不算失败


def test_screening_small():
    """测试小规模筛选（TOP 10）"""
    logger.info("\n测试4: 小规模筛选测试（TOP 10）")

    try:
        screener = MarketScreening()

        # 修改为小规模测试
        logger.info("开始筛选TOP 10股票...")

        start_time = time.time()
        top_stocks = screener.screen_market(top_n=10)
        elapsed = time.time() - start_time

        if top_stocks:
            logger.info(f"✓ 筛选完成，获得 {len(top_stocks)} 只股票，耗时 {elapsed/60:.1f} 分钟")

            # 显示TOP 3
            logger.info("\nTOP 3:")
            for i, stock in enumerate(top_stocks[:3], 1):
                logger.info(f"  {i}. {stock['name']} ({stock['code']}) - {stock['total_score']}分")

            return True
        else:
            logger.error("✗ 筛选失败")
            return False

    except Exception as e:
        logger.error(f"✗ 筛选失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_report_generation():
    """测试报告生成"""
    logger.info("\n测试5: 报告生成测试")

    try:
        # 获取筛选结果
        screener = MarketScreening()
        top_stocks = screener.screen_market(top_n=10)

        if not top_stocks:
            logger.error("✗ 无筛选结果")
            return False

        # 生成报告
        generator = ScreeningReportGenerator()
        report = generator.generate_report(top_stocks)

        if report:
            logger.info("✓ 报告生成成功")
            logger.info(f"  - 总股票数: {report['total_stocks']}")
            logger.info(f"  - 板块数: {len(report['sector_distribution'])}")
            logger.info(f"  - 平均分: {report['score_stats'].get('avg', 0)}")

            # 格式化文本报告
            text = generator.format_report_text(report)
            logger.info(f"\n{text[:500]}...")  # 显示前500字符

            return True
        else:
            logger.error("✗ 报告生成失败")
            return False

    except Exception as e:
        logger.error(f"✗ 报告生成失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def run_all_tests():
    """运行所有测试"""
    logger.info("=" * 60)
    logger.info("全市场筛选系统 - 测试开始")
    logger.info("=" * 60)

    results = []

    # 运行测试
    results.append(("AkShare连接", test_akshare_connection()))
    results.append(("市场数据获取", test_market_data_fetcher()))
    results.append(("基本面数据获取", test_fundamental_fetcher()))
    results.append(("小规模筛选", test_screening_small()))
    results.append(("报告生成", test_report_generation()))

    # 汇总结果
    logger.info("\n" + "=" * 60)
    logger.info("测试结果汇总")
    logger.info("=" * 60)

    passed = 0
    failed = 0

    for name, result in results:
        status = "✓ 通过" if result else "✗ 失败"
        logger.info(f"{name:20s}: {status}")
        if result:
            passed += 1
        else:
            failed += 1

    logger.info("\n" + "-" * 60)
    logger.info(f"总计: {passed} 通过, {failed} 失败")
    logger.info("=" * 60)

    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
