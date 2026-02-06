#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全市场筛选定时任务调度器
每日8:30自动执行筛选任务
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import time
from datetime import datetime, timedelta
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from typing import Optional
from analysis.market_screening import MarketScreening
from reports.screening_report import ScreeningReportGenerator
from utils.logger import get_logger
from config_loader import get_config

logger = get_logger("ScreeningScheduler")


class ScreeningScheduler:
    """筛选定时任务调度器"""

    def __init__(self):
        """初始化调度器"""
        self.config = get_config()
        self.screener = MarketScreening()
        self.report_generator = ScreeningReportGenerator()
        self.scheduler = BlockingScheduler()

        # 获取配置 - 直接从config对象读取
        import configparser
        config_parser = configparser.ConfigParser()
        config_parser.read('config.ini', encoding='utf-8')

        # 从Screening节读取配置
        if config_parser.has_section('Screening'):
            self.screening_time = config_parser.get('Screening', 'screening_time', fallback='08:30')
            self.top_count = config_parser.getint('Screening', 'top_count', fallback=100)
            self.max_retries = config_parser.getint('Screening', 'max_retries', fallback=3)
        else:
            # 使用默认值
            self.screening_time = '08:30'
            self.top_count = 100
            self.max_retries = 3

        logger.info(f"ScreeningScheduler初始化完成")
        logger.info(f"筛选时间: {self.screening_time}, TOP数量: {self.top_count}")

    def run_screening_task(self):
        """执行筛选任务"""
        logger.info("=" * 60)
        logger.info("开始执行全市场筛选任务")
        logger.info("=" * 60)

        retry_count = 0
        success = False

        while retry_count < self.max_retries and not success:
            try:
                retry_count += 1
                logger.info(f"尝试执行筛选 (第 {retry_count} 次)...")

                # 1. 执行筛选
                top_stocks = self.screener.screen_market(top_n=self.top_count)

                if not top_stocks:
                    raise Exception("筛选结果为空")

                # 2. 生成报告
                logger.info("生成筛选报告...")
                report = self.report_generator.generate_report(top_stocks)

                # 3. 发送微信通知
                logger.info("发送微信通知...")
                self.report_generator.send_report_notification(report)

                # 4. 更新数据库
                logger.info("更新数据库...")
                self._update_database(top_stocks)

                success = True
                logger.info("✓ 筛选任务执行成功！")

            except Exception as e:
                logger.error(f"筛选任务失败 (尝试 {retry_count}/{self.max_retries}): {e}")

                if retry_count < self.max_retries:
                    wait_time = 60 * retry_count  # 递增等待时间
                    logger.info(f"等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                else:
                    # 发送失败通知
                    self._send_failure_notification(str(e))

        logger.info("=" * 60)
        logger.info("筛选任务结束")
        logger.info("=" * 60)

    def _update_database(self, top_stocks: list):
        """更新数据库stock_list表"""
        try:
            import sqlite3
            db_file = self.config.get_db_file()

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

    def _send_failure_notification(self, error_msg: str):
        """发送失败通知"""
        try:
            from utils.notification import send_notification

            title = "❌ 全市场筛选失败"
            content = f"""
【全市场筛选任务执行失败】

时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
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
            id='market_screening',
            name='全市场筛选任务',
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

    parser = argparse.ArgumentParser(description='全市场筛选定时任务')
    parser.add_argument('--once', action='store_true', help='执行一次后退出')
    args = parser.parse_args()

    scheduler = ScreeningScheduler()

    if args.once:
        # 手动执行一次
        scheduler.run_once()
    else:
        # 启动定时调度
        scheduler.start()


if __name__ == "__main__":
    main()
