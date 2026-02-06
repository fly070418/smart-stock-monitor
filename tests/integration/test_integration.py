#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
集成测试 - 验证业务代码能否顺利运行
测试各模块脚本的导入和基本功能
"""

import sys
import os
import unittest
from unittest.mock import Mock, patch, MagicMock
import importlib.util
import tempfile
import shutil

# 添加项目根目录到路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)


class TestScriptSyntax(unittest.TestCase):
    """测试脚本语法正确性"""

    def test_all_python_files_have_valid_syntax(self):
        """测试所有Python文件语法正确"""
    import py_compile
    import glob

    python_files = []
    for pattern in ['core/*.py', 'reports/*.py', 'analysis/*.py', 'trading/*.py', 'tools/*.py', '*.py']:
        python_files.extend(glob.glob(os.path.join(PROJECT_ROOT, pattern)))

    for py_file in python_files:
        # 跳过__pycache__等
        if '__pycache__' in py_file or '.pyc' in py_file:
            continue
        try:
            py_compile.compile(py_file, doraise=True)
        except py_compile.PyCompileError as e:
            self.fail(f"Syntax error in {py_file}: {e}")


class TestModuleStructure(unittest.TestCase):
    """测试模块结构"""

    def test_core_modules_exist(self):
        """测试核心模块存在"""
        core_modules = [
            'core/stock_data_fetcher.py',
            'core/stock_event_monitor.py',
        ]
        for module in core_modules:
            path = os.path.join(PROJECT_ROOT, module)
            self.assertTrue(os.path.exists(path), f"{module} should exist")

    def test_report_modules_exist(self):
        """测试报告模块存在"""
        report_modules = [
            'reports/daily_summary.py',
            'reports/stock_10min_report.py',
        ]
        for module in report_modules:
            path = os.path.join(PROJECT_ROOT, module)
            self.assertTrue(os.path.exists(path), f"{module} should exist")

    def test_analysis_modules_exist(self):
        """测试分析模块存在"""
        analysis_modules = [
            'analysis/stock_selector.py',
            'analysis/backtest_strategy.py',
        ]
        for module in analysis_modules:
            path = os.path.join(PROJECT_ROOT, module)
            self.assertTrue(os.path.exists(path), f"{module} should exist")

    def test_trading_modules_exist(self):
        """测试做T模块存在"""
        trading_modules = [
            'trading/t0_helper.py',
            'trading/simulated_trading.py',
        ]
        for module in trading_modules:
            path = os.path.join(PROJECT_ROOT, module)
            self.assertTrue(os.path.exists(path), f"{module} should exist")


class TestScriptsWithMockConfig(unittest.TestCase):
    """使用Mock配置测试脚本"""

    def setUp(self):
        """设置测试环境"""
        # 创建临时配置文件
        self.test_config_content = """[Redis]
host = 127.0.0.1
port = 6379
db = 0

[Notification]
sendkey = test_key

[Database]
db_file = data/test.db

[Holding]
TestStock = sh600000|10.0|1000

[Candidates]
CandStock = sh600036|Bank

[TTrading]
TestStock = sh600000|500|11.0|12.0|9.5|10.5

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
        self.temp_config = tempfile.NamedTemporaryFile(
            mode='w',
            suffix='.ini',
            delete=False,
            dir=PROJECT_ROOT,
            encoding='utf-8'
        )
        self.temp_config.write(self.test_config_content)
        self.temp_config.close()

        # 备份原config.ini（如果存在）
        self.config_path = os.path.join(PROJECT_ROOT, 'config.ini')
        self.config_backup = None
        if os.path.exists(self.config_path):
            self.config_backup = self.config_path + '.backup'
            shutil.copy(self.config_path, self.config_backup)
            os.remove(self.config_path)

        # 使用临时配置
        shutil.copy(self.temp_config.name, self.config_path)

        # 重置已导入的模块
        for mod in list(sys.modules.keys()):
            if mod.startswith('core.') or mod.startswith('reports.') or \
               mod.startswith('analysis.') or mod.startswith('trading.') or \
               mod.startswith('tools.') or mod == 'config_loader':
                del sys.modules[mod]

    def tearDown(self):
        """清理测试环境"""
        # 删除临时配置
        if os.path.exists(self.temp_config.name):
            os.unlink(self.temp_config.name)

        # 恢复原config.ini
        if self.config_backup and os.path.exists(self.config_backup):
            if os.path.exists(self.config_path):
                os.unlink(self.config_path)
            shutil.move(self.config_backup, self.config_path)
        elif os.path.exists(self.config_path):
            os.unlink(self.config_path)

        # 重置模块缓存
        for mod in list(sys.modules.keys()):
            if mod.startswith('core.') or mod.startswith('reports.') or \
               mod.startswith('analysis.') or mod.startswith('trading.') or \
               mod.startswith('tools.') or mod == 'config_loader':
                del sys.modules[mod]

    def test_import_core_modules(self):
        """测试核心模块导入"""
        from core import stock_data_fetcher, stock_event_monitor
        self.assertTrue(hasattr(stock_data_fetcher, 'DataFetcher'))
        self.assertTrue(hasattr(stock_event_monitor, 'BigEventDetector'))

    def test_import_report_modules(self):
        """测试报告模块导入"""
        from reports import daily_summary, stock_10min_report
        self.assertTrue(hasattr(daily_summary, 'main'))
        self.assertTrue(hasattr(stock_10min_report, 'main'))

    def test_import_analysis_modules(self):
        """测试分析模块导入"""
        from analysis import stock_selector, backtest_strategy
        self.assertTrue(hasattr(stock_selector, 'StockSelector'))
        self.assertTrue(hasattr(backtest_strategy, 'BacktestEngine'))

    def test_import_trading_modules(self):
        """测试做T模块导入"""
        from trading import t0_helper, simulated_trading
        self.assertTrue(hasattr(t0_helper, 'TSignalAnalyzer'))
        self.assertTrue(hasattr(simulated_trading, 'SimulatedTradingSystem'))

    def test_import_tool_modules(self):
        """测试工具模块导入"""
        from tools import chart_generator, query_stock_data
        self.assertTrue(hasattr(chart_generator, 'StockChartGenerator'))


class TestBusinessLogic(unittest.TestCase):
    """测试业务逻辑"""

    def setUp(self):
        """设置测试环境"""
        # 同上
        self.test_config_content = """[Redis]
host = 127.0.0.1
port = 6379
db = 0

[Notification]
sendkey = test_key

[Database]
db_file = data/test.db
"""
        self.temp_config = tempfile.NamedTemporaryFile(
            mode='w', suffix='.ini', delete=False,
            dir=PROJECT_ROOT, encoding='utf-8'
        )
        self.temp_config.write(self.test_config_content)
        self.temp_config.close()

        self.config_path = os.path.join(PROJECT_ROOT, 'config.ini')
        self.config_backup = None
        if os.path.exists(self.config_path):
            self.config_backup = self.config_path + '.backup'
            shutil.copy(self.config_path, self.config_backup)
            os.remove(self.config_path)

        shutil.copy(self.temp_config.name, self.config_path)

        for mod in list(sys.modules.keys()):
            if mod.startswith('core.') or mod.startswith('reports.') or \
               mod.startswith('analysis.') or mod.startswith('trading.') or \
               mod.startswith('tools.') or mod == 'config_loader':
                del sys.modules[mod]

    def tearDown(self):
        """清理"""
        if os.path.exists(self.temp_config.name):
            os.unlink(self.temp_config.name)
        if self.config_backup and os.path.exists(self.config_backup):
            if os.path.exists(self.config_path):
                os.unlink(self.config_path)
            shutil.move(self.config_backup, self.config_path)
        elif os.path.exists(self.config_path):
            os.unlink(self.config_path)

        for mod in list(sys.modules.keys()):
            if mod.startswith('core.') or mod.startswith('reports.') or \
               mod.startswith('analysis.') or mod.startswith('trading.') or \
               mod.startswith('tools.') or mod == 'config_loader':
                del sys.modules[mod]

    def test_config_loader_works(self):
        """测试配置加载器工作正常"""
        from config_loader import get_config
        config = get_config()
        redis_config = config.get_redis_config()
        self.assertEqual(redis_config['host'], '127.0.0.1')
        self.assertEqual(redis_config['port'], 6379)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='运行集成测试')
    parser.add_argument('-q', '--quiet', action='store_true', help='静默模式')
    args = parser.parse_args()

    verbosity = 0 if args.quiet else 2

    loader = unittest.TestLoader()
    suite = loader.discover('.', pattern='test_integration.py')
    runner = unittest.TextTestRunner(verbosity=verbosity)
    result = runner.run(suite)

    sys.exit(0 if result.wasSuccessful() else 1)
