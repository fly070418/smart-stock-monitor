#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单元测试: config_loader.py
测试配置加载功能
"""

import sys
import os
import unittest
import configparser
import tempfile
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config_loader import get_config, Config


class TestConfigLoader(unittest.TestCase):
    """测试配置加载器"""

    def setUp(self):
        """测试前准备"""
        self.test_config_content = """[Redis]
host = 127.0.0.1
port = 6379
db = 0

[Notification]
sendkey = test_send_key_123

[Database]
db_file = data/test_stock_data.db

[Holding]
TestStockA = sh600000|10.50|1000
TestStockB = sz000001|20.00|500

[Candidates]
CandStockA = sh600036|Bank
CandStockB = sz000002|Tech

[TTrading]
TestStockA = sh600000|500|11.0|12.0|9.5|10.5

[Thresholds]
surge_up = 2.0
surge_down = -2.0
volume_surge = 3.0
limit_up = 9.8
limit_down = -9.8

[Cooldowns]
limit_up = 1800
limit_down = 1800
surge_up = 600
surge_down = 600
t_sell = 300
t_buy = 300

[Schedule]
daily_report_time = 15:10
"""
        # 创建临时配置文件
        self.temp_config = tempfile.NamedTemporaryFile(mode='w', suffix='.ini', delete=False, encoding='utf-8')
        self.temp_config.write(self.test_config_content)
        self.temp_config.close()

    def tearDown(self):
        """测试后清理"""
        if os.path.exists(self.temp_config.name):
            os.unlink(self.temp_config.name)

    def test_redis_config(self):
        """测试Redis配置读取"""
        config = Config(self.temp_config.name)
        redis_config = config.get_redis_config()

        self.assertEqual(redis_config['host'], '127.0.0.1')
        self.assertEqual(redis_config['port'], 6379)
        self.assertEqual(redis_config['db'], 0)

    def test_notification_config(self):
        """测试通知配置读取"""
        config = Config(self.temp_config.name)
        sendkey = config.get_sendkey()

        self.assertEqual(sendkey, 'test_send_key_123')

    def test_database_config(self):
        """测试数据库配置读取"""
        config = Config(self.temp_config.name)
        db_file = config.get_db_file()

        self.assertEqual(db_file, 'data/test_stock_data.db')

    def test_holdings_config(self):
        """测试持仓配置读取"""
        config = Config(self.temp_config.name)
        holdings = config.get_holdings()

        self.assertIn('teststocka', holdings)
        self.assertEqual(holdings['teststocka']['code'], 'sh600000')
        self.assertEqual(holdings['teststocka']['cost'], 10.50)
        self.assertEqual(holdings['teststocka']['shares'], 1000)

        self.assertIn('teststockb', holdings)
        self.assertEqual(holdings['teststockb']['code'], 'sz000001')

    def test_candidates_config(self):
        """测试候选股票配置读取"""
        config = Config(self.temp_config.name)
        candidates = config.get_candidates()

        self.assertIn('candstocka', candidates)
        self.assertEqual(candidates['candstocka']['code'], 'sh600036')
        self.assertEqual(candidates['candstocka']['sector'], 'Bank')

    def test_t_trading_config(self):
        """测试做T配置读取"""
        config = Config(self.temp_config.name)
        t_config = config.get_t_config()

        self.assertIn('teststocka', t_config)
        self.assertEqual(t_config['teststocka']['code'], 'sh600000')
        self.assertEqual(t_config['teststocka']['t_shares'], 500)
        self.assertEqual(t_config['teststocka']['sell_range'], (11.0, 12.0))
        self.assertEqual(t_config['teststocka']['buy_back_range'], (9.5, 10.5))

    def test_thresholds_config(self):
        """测试阈值配置读取"""
        config = Config(self.temp_config.name)
        thresholds = config.get_thresholds()

        self.assertEqual(thresholds['surge_up'], 2.0)
        self.assertEqual(thresholds['surge_down'], -2.0)
        self.assertEqual(thresholds['volume_surge'], 3.0)
        self.assertEqual(thresholds['limit_up'], 9.8)
        self.assertEqual(thresholds['limit_down'], -9.8)

    def test_cooldowns_config(self):
        """测试冷却时间配置读取"""
        config = Config(self.temp_config.name)
        cooldowns = config.get_cooldowns()

        self.assertEqual(cooldowns['涨停'], 1800)
        self.assertEqual(cooldowns['跌停'], 1800)
        self.assertEqual(cooldowns['猛涨'], 600)
        self.assertEqual(cooldowns['猛跌'], 600)
        self.assertEqual(cooldowns['做T-卖出'], 300)
        self.assertEqual(cooldowns['做T-买回'], 300)

    def test_schedule_config(self):
        """测试时间配置读取"""
        config = Config(self.temp_config.name)
        schedule = config.get_schedule()

        self.assertEqual(schedule['daily_report_time'], '15:10')

    def test_empty_config_section(self):
        """测试空配置段"""
        empty_content = """[Redis]
host = 127.0.0.1
port = 6379
"""
        temp_config = tempfile.NamedTemporaryFile(mode='w', suffix='.ini', delete=False, encoding='utf-8')
        temp_config.write(empty_content)
        temp_config.close()

        try:
            config = Config(temp_config.name)
            holdings = config.get_holdings()
            self.assertEqual(holdings, {})
        finally:
            os.unlink(temp_config.name)

    def test_invalid_holding_format(self):
        """测试无效的持仓格式"""
        invalid_content = """[Redis]
host = 127.0.0.1

[Holding]
InvalidStock = sh600000|10.50
"""
        temp_config = tempfile.NamedTemporaryFile(mode='w', suffix='.ini', delete=False, encoding='utf-8')
        temp_config.write(invalid_content)
        temp_config.close()

        try:
            config = Config(temp_config.name)
            holdings = config.get_holdings()
            # 无效格式应该被跳过或返回默认值
            self.assertEqual(len(holdings), 0)
        finally:
            os.unlink(temp_config.name)


class TestConfigSingleton(unittest.TestCase):
    """测试配置单例模式"""

    def test_get_config_returns_singleton(self):
        """测试get_config返回单例"""
        config1 = get_config()
        config2 = get_config()
        self.assertIs(config1, config2)


if __name__ == '__main__':
    unittest.main()
