#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
集成测试运行器
验证所有业务代码能够顺利导入和运行
"""

import sys
import os

# 添加项目根目录到路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)
# 同时添加当前目录以确保相对导入工作
if '.' not in sys.path:
    sys.path.insert(0, '.')


def test_syntax():
    """测试所有Python文件语法"""
    import py_compile
    import glob

    print("=" * 50)
    print("  测试Python文件语法  ".center(40))
    print("=" * 50)

    python_files = []
    for pattern in ['core/*.py', 'reports/*.py', 'analysis/*.py', 'trading/*.py', 'tools/*.py']:
        python_files.extend(glob.glob(os.path.join(PROJECT_ROOT, pattern)))

    errors = []
    for py_file in python_files:
        if '__pycache__' in py_file:
            continue
        try:
            py_compile.compile(py_file, doraise=True)
            print(f"  [OK] {os.path.relpath(py_file, PROJECT_ROOT)}")
        except py_compile.PyCompileError as e:
            errors.append((py_file, str(e)))
            print(f"  [FAIL] {os.path.relpath(py_file, PROJECT_ROOT)}: {str(e)[:50]}")

    if errors:
        print(f"\n语法错误: {len(errors)}个文件")
        return False
    print("\n所有文件语法检查通过!")
    return True


def test_imports():
    """测试所有模块能够导入"""
    print("\n" + "=" * 50)
    print("  测试模块导入  ".center(40))
    print("=" * 50)

    modules = [
        ('config_loader', 'config_loader'),
        ('core.stock_data_fetcher', 'core/stock_data_fetcher.py'),
        ('core.stock_event_monitor', 'core/stock_event_monitor.py'),
        ('reports.daily_summary', 'reports/daily_summary.py'),
        ('reports.stock_10min_report', 'reports/stock_10min_report.py'),
        ('analysis.stock_selector', 'analysis/stock_selector.py'),
        ('analysis.backtest_strategy', 'analysis/backtest_strategy.py'),
        ('trading.t0_helper', 'trading/t0_helper.py'),
        ('trading.simulated_trading', 'trading/simulated_trading.py'),
        ('tools.chart_generator', 'tools/chart_generator.py'),
        ('tools.query_stock_data', 'tools/query_stock_data.py'),
    ]

    errors = []
    for module_name, file_path in modules:
        try:
            __import__(module_name)
            print(f"  [OK] {module_name}")
        except Exception as e:
            errors.append((module_name, str(e)))
            print(f"  [FAIL] {module_name}: {str(e)[:50]}")

    if errors:
        print(f"\n导入错误: {len(errors)}个模块")
        return False
    print("\n所有模块导入成功!")
    return True


def test_classes():
    """测试关键类和函数存在"""
    print("\n" + "=" * 50)
    print("  测试关键类和函数  ".center(40))
    print("=" * 50)

    tests = [
        ('config_loader', 'Config', None),
        ('config_loader', 'get_config', None),
        ('core.stock_data_fetcher', 'DataFetcher', None),
        ('core.stock_event_monitor', 'BigEventDetector', None),
        ('core.stock_event_monitor', 'TSignalAnalyzer', None),
        ('reports.daily_summary', 'DailySummaryScheduler', None),
        ('analysis.stock_selector', 'SmartStockSelector', None),
        ('trading.t0_helper', 'TSignalAnalyzer', None),
        ('trading.simulated_trading', 'SimulatedTradingSystem', None),
        ('tools.chart_generator', 'StockChartGenerator', None),
    ]

    errors = []
    for module_name, attr_name, _ in tests:
        try:
            module = __import__(module_name, fromlist=[attr_name])
            obj = getattr(module, attr_name)
            print(f"  [OK] {module_name}.{attr_name}")
        except Exception as e:
            errors.append((module_name, attr_name, str(e)))
            print(f"  [FAIL] {module_name}.{attr_name}: {str(e)[:50]}")

    if errors:
        print(f"\n错误: {len(errors)}个")
        return False
    print("\n所有关键类和函数检查通过!")
    return True


def main():
    """运行所有集成测试"""
    print("\n" + "=" * 50)
    print("  集成测试  ".center(46))
    print("=" * 50 + "\n")

    results = []

    # 1. 语法测试
    results.append(("语法测试", test_syntax()))

    # 2. 导入测试
    results.append(("导入测试", test_imports()))

    # 3. 类/函数测试
    results.append(("关键类/函数", test_classes()))

    # 总结
    print("\n" + "=" * 50)
    print("  测试结果  ".center(44))
    print("=" * 50)

    for name, passed in results:
        status = "[PASS]" if passed else "[FAIL]"
        print(f"  {name}: {status}")

    all_passed = all(r[1] for r in results)

    if all_passed:
        print("\n所有测试通过!")
        return 0
    else:
        print("\n有测试失败，请检查错误信息")
        return 1


if __name__ == '__main__':
    sys.exit(main())
