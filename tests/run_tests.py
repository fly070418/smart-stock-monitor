#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单元测试运行器
运行所有单元测试
"""

import sys
import os
import unittest

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def run_tests(verbosity=2):
    """运行所有测试"""

    # 发现所有测试
    loader = unittest.TestLoader()
    start_dir = os.path.dirname(os.path.abspath(__file__))
    suite = loader.discover(start_dir, pattern='test_*.py')

    # 运行测试
    runner = unittest.TextTestRunner(verbosity=verbosity)
    result = runner.run(suite)

    # 返回测试结果
    return result.wasSuccessful()


def run_specific_test(module_name):
    """运行特定模块的测试"""
    suite = unittest.TestLoader().loadTestsFromName(module_name)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return result.wasSuccessful()


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='运行单元测试')
    parser.add_argument('--module', '-m', help='运行特定模块的测试 (如: tests.test_config_loader)')
    parser.add_argument('--quiet', '-q', action='store_true', help='静默模式')

    args = parser.parse_args()

    verbosity = 0 if args.quiet else 2

    if args.module:
        success = run_specific_test(args.module)
    else:
        success = run_tests(verbosity)

    sys.exit(0 if success else 1)
