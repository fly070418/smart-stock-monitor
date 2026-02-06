#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
市场筛选定时任务调度器 - 腾讯API版本
每日8:30自动执行筛选任务（使用腾讯免费API）
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import time
from datetime import datetime, timedelta
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from typing import Optional
from analysis.market_screening_tencent import TencentMarketScreening
from reports.screening_report import ScreeningReportGenerator
from utils.logger import get_logger
from utils.notification import send_notification

logger = get_logger("TencentScreeningScheduler")


class TencentScreeningScheduler:
    """筛选定时任务调度器 - 腾讯API版本"""

    def __init__(self):
        """初始化调度器"""
        self.screener = TencentMarketScreening()
        self.report_generator = ScreeningReportGenerator()
        self.scheduler = BlockingScheduler()

        # 配置参数
        self.screening_time = "08:30"
        self.top_count = 100
        self.max_retries = 3

        logger.info(f"TencentScreeningScheduler初始化完成")
        logger.info(f"数据源: 腾讯免费API")
        logger.info(f"筛选时间: {self.screening_time}, TOP数量: {self.top_count}")

    def run_screening_task(self):
        """执行筛选任务"""
        logger.info("=" * 60)
        logger.info("开始执行市场筛选任务（腾讯API）")
        logger.info("=" * 60)

        retry_count = 0
        success = False
        last_error = None

        while retry_count < self.max_retries and not success:
            try:
                retry_count += 1
                logger.info(f"尝试执行筛选 (第 {retry_count} 次)...")
                start_time = time.time()

                # 1. 执行筛选
                top_stocks = self.screener.screen_market(top_n=self.top_count)

                if not top_stocks:
                    raise Exception("筛选结果为空")

                elapsed = time.time() - start_time
                logger.info(f"筛选耗时: {elapsed:.1f}秒")

                # 2. 生成报告
                logger.info("生成筛选报告...")
                report = self.report_generator.generate_report(top_stocks)

                # 3. 发送微信通知
                logger.info("发送微信通知...")
                self._send_report_notification(top_stocks, report)

                # 4. 更新数据库
                logger.info("更新数据库...")
                self._update_database(top_stocks)

                success = True
                logger.info("✓ 筛选任务执行成功！")

                # 发送成功通知
                send_notification(
                    "✓ 市场筛选完成",
                    f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                    f"数据源: 腾讯免费API\n"
                    f"TOP{self.top_count}: {len(top_stocks)}只股票\n"
                    f"耗时: {elapsed:.1f}秒"
                )

            except Exception as e:
                last_error = e
                logger.error(f"筛选任务失败 (尝试 {retry_count}/{self.max_retries}): {e}")

                if retry_count < self.max_retries:
                    wait_time = 60 * retry_count  # 递增等待时间
                    logger.info(f"等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)

        if not success:
            # 发送失败通知
            self._send_failure_notification(str(last_error))

        logger.info("=" * 60)
        logger.info("筛选任务结束")
        logger.info("=" * 60)

    def _update_database(self, top_stocks: list):
        """更新数据库stock_list表"""
        try:
            import sqlite3
            db_file = "data/stock_data.db"

            with sqlite3.connect(db_file) as conn:
                # 清空旧数据
                conn.execute("DELETE FROM stock_list")

                # 插入新数据
                now = datetime.now().isoformat()
                for stock in top_stocks:
                    conn.execute("""
                        INSERT INTO stock_list (code, name, sector, updated_at)
                        VALUES (?, ?, ?, ?)
                    """, (
                        stock['code'],
                        stock['name'],
                        '筛选',  # 标记为筛选股票
                        now
                    ))

                conn.commit()
                logger.info(f"数据库更新完成，共 {len(top_stocks)} 只股票")

        except Exception as e:
            logger.error(f"数据库更新失败: {e}")
            raise

    def _send_report_notification(self, top_stocks: list, report: dict):
        """发送报告通知"""
        try:
            # 生成简洁报告
            lines = []
            lines.append("=" * 50)
            lines.append("市场筛选报告 (腾讯API)")
            lines.append("=" * 50)
            lines.append(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            lines.append(f"TOP{len(top_stocks)}优质股")
            lines.append("")

            lines.append("[TOP 10]")
            for i, stock in enumerate(top_stocks[:10], 1):
                buy_sig = " [低吸]" if stock.get('is_low_buy') else ""
                lines.append(f"{i}. {stock['name']} ({stock['code']}) - {stock['score']:.1f}分{buy_sig}")
                lines.append(f"   价格:{stock['price']:.2f}  涨跌:{stock['change_pct']:+.2f}%  位置:{stock['position_pct']:.0f}%")

            # 统计低吸机会
            low_buy_count = sum(1 for s in top_stocks if s.get('is_low_buy'))
            lines.append("")
            lines.append(f"低吸机会: {low_buy_count}只")

            lines.append("=" * 50)

            content = "\n".join(lines)

            # Server酱有长度限制
            if len(content) > 1900:
                content = content[:1900] + "\n...(已截断)"

            send_notification("📊 市场筛选报告", content)
            logger.info("报告通知已发送")

        except Exception as e:
            logger.error(f"发送报告通知失败: {e}")

    def _send_failure_notification(self, error_msg: str):
        """发送失败通知"""
        try:
            title = "❌ 市场筛选失败"
            content = f"""
时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
数据源: 腾讯免费API
错误: {error_msg}

请检查系统日志
"""

            send_notification(title, content)
            logger.info("失败通知已发送")

        except Exception as e:
            logger.error(f"发送失败通知失败: {e}")

    def start(self):
        """启动调度器"""
        # 解析时间
        hour, minute = map(int, self.screening_time.split(':'))

        # 添加定时任务
        trigger = CronTrigger(hour=hour, minute=minute, day_of_week='mon-fri')

        self.scheduler.add_job(
            func=self.run_screening_task,
            trigger=trigger,
            id='tencent_market_screening',
            name='市场筛选任务(腾讯API)',
            max_instances=1,
            replace_existing=True
        )

        logger.info(f"定时任务已设置: 工作日 {self.screening_time}")
        logger.info("调度器启动中...")

        try:
            self.scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            logger.info("调度器已停止")

    def run_once(self):
        """手动执行一次（用于测试）"""
        logger.info("手动执行筛选任务...")
        self.run_screening_task()


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description='市场筛选定时任务（腾讯API）')
    parser.add_argument('--once', action='store_true', help='执行一次后退出')
    args = parser.parse_args()

    scheduler = TencentScreeningScheduler()

    if args.once:
        # 手动执行一次
        scheduler.run_once()
    else:
        # 启动定时调度
        scheduler.start()


if __name__ == "__main__":
    main()
