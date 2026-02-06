# 单元测试

> A股智能监控系统 - 测试文档

## 快速开始

```bash
# 运行所有测试
python -m unittest discover tests -v

# 运行集成测试
python tests/integration/run_integration_tests.py

# 运行特定测试
python -m unittest tests.test_t0_helper
```

## 测试文件

### 单元测试

| 测试文件 | 测试内容 | 用例数 |
|---------|---------|--------|
| test_config_loader.py | 配置加载、单例模式 | 9 |
| test_t0_helper.py | 做T信号10因子评分系统 | 22 |
| test_stock_event_monitor.py | 事件监控、信号分析 | 19 |
| test_stock_selector.py | 智能选股200分评分系统 | 24 |
| test_backtest_strategy.py | 策略回测引擎 | 7 |

### 集成测试

| 测试文件 | 测试内容 |
|---------|---------|
| integration/run_integration_tests.py | 语法检查、模块导入验证 |
| integration/test_integration.py | 模块导入、函数存在性检查 |
| integration/test_stock_selector_integration.py | 选股系统集成测试 |

## 测试覆盖详情

### test_config_loader.py

配置加载功能测试：
- Redis配置解析
- Server酱通知配置
- SQLite数据库配置
- 持仓股票配置 (Holding)
- 候选股票配置 (Candidates)
- 做T配置 (TTrading)
- 事件阈值配置 (Thresholds)
- 冷却时间配置 (Cooldowns)
- 时间配置 (Schedule)
- 单例模式验证

### test_t0_helper.py

做T信号V2测试 (10因子评分系统)：
- **技术指标计算**: RSI、MACD、KDJ、VWAP、MA、布林带
- **新增指标**: EMA、布林带位置、ATR、分钟动量、距离涨跌停
- **市场环境识别**: 趋势市/震荡市/中性
- **动态权重验证**: 不同市场环境下权重变化
- **评分系统**: 10因子综合评分
- **每日状态管理**: 持仓/空仓状态切换

### test_stock_event_monitor.py

事件监控测试：
- 涨停/跌停事件检测
- 快速涨跌事件 (3%/5分钟)
- 大资金流入/流出
- 事件优先级排序
- 做T信号分析
- 技术指标计算
- 每日状态管理

### test_stock_selector.py

智能选股测试 (200分评分系统)：
- **技术指标**: RSI、MACD、KDJ、ATR、OBV、布林带、MA
- **均线系统**: 多头排列、均线支撑
- **布林带**: 下轨支撑、收口突破
- **OBV能量潮**: 资金趋势确认
- **连续涨跌**: 连涨/连跌天数统计
- **相对强度RPS**: 强于大盘表现
- **综合评分**: 18个因子综合评分
- **板块统计**: 板块排名、龙头识别
- **强制包含**: 持仓股和候选股必选逻辑

### test_backtest_strategy.py

策略回测测试：
- 回测引擎初始化
- 方法存在性检查
- 收益计算
- 最大回撤计算
- 场景分析

## 编写新测试

### 测试模板

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单元测试: module.py
测试模块功能描述
"""

import sys
import os
import unittest

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class TestMyModule(unittest.TestCase):
    """测试模块"""

    def setUp(self):
        """测试前准备"""
        from mymodule import MyFunction
        self.func = MyFunction()

    def test_basic_case(self):
        """测试基本场景"""
        result = self.func(1, 2)
        self.assertEqual(result, 3)

if __name__ == '__main__':
    unittest.main()
```

### 命名规范

- 测试文件: `test_<module>.py`
- 测试类: `Test<ClassName>`
- 测试方法: `test_<scenario>`

## 测试规范

**修改业务代码后**:
1. 语法检查: `python -m py_compile <文件.py>`
2. 单元测试: `python -m unittest discover tests`
3. 集成测试: `python tests/integration/run_integration_tests.py`

**修改测试代码后**:
1. 运行被修改的测试文件
2. 运行完整测试套件
3. 确保不影响其他测试

**新增功能后**:
1. 在对应 `test_*.py` 中添加测试用例
2. 确保测试通过后再提交
