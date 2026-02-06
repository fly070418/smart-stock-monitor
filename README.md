# A股智能监控系统

一个基于Python的A股股票实时监控、智能选股和多因子分析系统。

## 功能特点

- 🚀 **实时监控**: 5秒级数据获取，实时监控持仓股票
- 📊 **智能选股**: 每日15:10自动从数据库选出30只最具潜力股票
- 🌟 **全市场筛选**: 每日8:30自动从全市场筛选TOP100优质股（已排除创业板）
- 📈 **多因子分析**: RSI、MACD、KDJ、位置、量比等多维度评分（200分制）
- 📱 **微信通知**: Server酱实时推送重要事件和完整报告
- 💾 **数据持久化**: Redis热缓存 + SQLite冷存储
- 🔄 **自动更新**: 收盘后自动更新日线数据
- 🗄️ **数据库驱动**: 股票列表存储在数据库，动态管理
- ⚙️ **配置分离**: 所有股票信息从配置文件和数据库获取，无硬编码
- 🔥 **腾讯API**: 使用腾讯免费API，无需注册，无限制
- ✅ **稳定可靠**: 修复调度器时间间隔计算，确保报告按计划发送

## 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                           数据流向                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│   ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│   │ config.ini   │───▶│ stock_list   │───▶│  智能选股    │      │
│   │              │    │   (数据库)    │    │  (TOP30)     │      │
│   │ - Holding    │    │              │    │              │      │
│   │ - Candidates │    │  95+ 热门股   │    │  多因子评分   │      │
│   │ - TTrading   │    │  (用户管理)   │    │  RSI/MACD    │      │
│   └──────────────┘    └──────────────┘    └──────────────┘      │
│          │                   │                   │               │
│          ▼                   ▼                   ▼               │
│   ┌──────────────────────────────────────────────────────────┐ │
│   │                    核心监控脚本 (5个)                     │ │
│   ├──────────────────────────────────────────────────────────┤ │
│   │  1. stock_data_fetcher.py  - 数据获取脚本 (5秒刷新)     │ │
│   │  2. stock_event_monitor.py - 持仓监控脚本 (大事件通知)  │ │
│   │  3. stock_10min_report.py  - 10分钟监控报告             │ │
│   │  4. daily_summary.py       - 智能选股(15:10)            │ │
│   │  5. tencent_screening_scheduler.py - 全市场筛选(8:30)   │ │
│   │  6. t0_helper.py           - 做T信号分析(增强版)        │ │
│   │  7. backtest_strategy.py   - 策略回测工具              │ │
│   │  8. simulated_trading.py   - 模拟交易系统              │ │
│   └──────────────────────────────────────────────────────────┘ │
│          │                   │                   │               │
│          ▼                   ▼                   ▼               │
│   ┌──────────────────────────────────────────────────────────┐ │
│   │                    数据存储                              │ │
│   ├──────────────────────────────────────────────────────────┤ │
│   │  Redis       - 热数据缓存 (实时行情、选股结果)          │ │
│   │  SQLite      - 冷数据存储 (历史K线、选股历史)          │ │
│   └──────────────────────────────────────────────────────────┘ │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

## 代码结构

### 核心模块

```
smart-stock-monitor/
├── config_loader.py          # 配置加载模块 (核心)
├── config.ini.example         # 配置模板
├── requirements.txt           # Python依赖
├── README.md                  # 项目文档
│
├── core/                      # 核心监控脚本
│   ├── stock_data_fetcher.py  # 数据获取脚本 (5秒刷新)
│   ├── tencent_market_fetcher.py # 腾讯API数据获取器
│   └── stock_event_monitor.py # 事件监控脚本 (大事件通知)
│
├── scheduler/                 # 定时任务调度
│   └── tencent_screening_scheduler.py # 腾讯API筛选调度器 (8:30)
│
├── analysis/                  # 分析工具
│   ├── stock_selector.py      # 智能选股引擎 (200分评分)
│   ├── market_screening_tencent.py # 腾讯API全市场筛选器
│   ├── fundamental_fetcher.py # 基本面数据获取
│   ├── quant_analysis.py      # 量化分析工具
│   ├── portfolio_analysis.py  # 投资组合分析
│   └── backtest_strategy.py   # 策略回测工具
│
├── reports/                   # 报告脚本
│   ├── daily_summary.py       # 智能选股报告 (15:10)
│   ├── stock_10min_report.py  # 10分钟监控报告
│   └── screening_report.py    # 筛选报告生成器
│
├── trading/                   # 做T和交易
│   └── t0_helper.py           # 做T信号分析 (10因子评分)
│
├── utils/                     # 工具模块
│   ├── logger.py              # 统一日志系统
│   ├── cache_manager.py       # Redis缓存管理
│   └── notification.py        # Server酱通知工具
│
├── scripts/                   # 启动脚本
│   ├── start_all.bat          # 启动所有5个核心脚本
│   ├── stop_all.bat           # 停止所有脚本
│   ├── restart_monitor.bat    # 重启监控脚本（调用start_all.bat）
│   ├── 强制重启监控.bat        # 强制重启监控脚本（调用start_all.bat）
│   ├── 启动数据获取.bat        # 启动数据获取脚本
│   ├── 启动持仓监控.bat        # 启动持仓监控脚本
│   ├── 启动10分钟报告.bat      # 启动10分钟监控报告
│   ├── 启动腾讯API筛选.bat     # 启动全市场筛选
│   ├── 手动执行筛选_腾讯API.bat # 手动执行筛选
│   ├── 设置开机自启动.bat      # 设置开机自动运行
│   └── 取消开机自启动.bat      # 取消开机自动运行
│
├── tools/                     # 工具脚本
│   ├── check_db_stocks.py     # 查询数据库股票列表
│   ├── chart_generator.py     # K线图表生成器
│   ├── query_stock_data.py    # 股票数据查询工具
│   ├── check_monitor.py       # 监控状态检查工具
│   ├── import_historical_data.py # 历史数据导入工具
│   └── start_redis_monitor.py # Redis监控工具
│
├── tests/                     # 测试
│   └── ...
│
├── docs/                      # 文档
│   ├── 监控脚本使用说明.md     # 脚本使用说明
│   ├── tencent_api_guide.md   # 腾讯API使用指南
│   └── ...
│
├── data/                      # 数据存储 (git忽略)
│   └── stock_data.db          # SQLite数据库
│
└── charts/                    # K线图表 (git忽略)
```

## 快速开始

### 1. 环境要求

- Python 3.8+
- Redis 6.0+
- SQLite 3（Python内置，无需额外安装）
- Windows / Linux / macOS

### 2. 一键启动（推荐）

**Windows用户:**
```bash
# 启动所有核心脚本
scripts\start_all.bat
```

这将启动5个核心脚本：
1. **数据获取脚本** (stock_data_fetcher.py) - 每5秒获取实时数据
2. **持仓监控脚本** (stock_event_monitor.py) - 监控持仓并发送告警
3. **10分钟报告** (stock_10min_report.py) - 交易时段每10分钟发送报告
4. **每日选股** (daily_summary.py) - 15:10自动选股
5. **全市场筛选** (tencent_screening_scheduler.py) - 8:30自动筛选TOP100

### 3. 查看运行状态

```bash
# 查看运行的Python进程
tasklist | findstr python
```

应该看到5个python.exe进程在运行。

### 4. 停止所有脚本

```bash
scripts\stop_all.bat
```

### 5. 重启监控脚本

如果需要重启所有监控脚本：

```bash
# 方式1：正常重启
scripts\restart_monitor.bat

# 方式2：强制重启
scripts\强制重启监控.bat
```

这两个脚本都会：
- 停止所有运行中的Python进程
- 自动调用 `start_all.bat` 重新启动5个核心脚本

## 模块说明

### 1. stock_data_fetcher.py - 数据获取脚本

**功能**: 每5秒获取所有股票实时数据并保存到Redis

**数据输出**:
- `Redis: stock:realtime:all` - 所有股票实时数据（缓存60秒）
- `Redis: stock:kline:{code}` - K线数据（缓存1小时）
- `SQLite: stock_realtime` - 实时数据持久化

**重要**: 必须先启动此脚本，监控脚本才能获取数据！

### 2. stock_event_monitor.py - 持仓大事件监控

**功能**: 实时监控持仓股票的大事件并发送微信通知

**监控事件**:
- 涨停/跌停 (涨跌幅≥±9.8%)
- 快速涨/跌 (状态变化，如从-1%涨到+2%)
- 大资金流入/流出 (增量>5000万元)
- **做T信号** (增强版10因子评分系统)

**做T信号分析**:
- 使用分钟K线数据进行精确分析
- 10因子综合评分：日内位置、RSI、VWAP偏离、量比、MACD、均线偏离、布林带、KDJ-J、分钟动量、时间因素
- 评分≥70分建议卖出，评分≤30分建议买回
- **每天最多1次卖出 + 1次买回**

**运行条件**: 需要先启动 `stock_data_fetcher.py`

### 3. market_screening_tencent.py - 腾讯API全市场筛选

**功能**: 使用腾讯免费API从数据库筛选TOP100优质股

**特点**:
- ✅ 腾讯API - 完全免费，无需注册，无限制
- ✅ 高性能 - 60秒完成95只股票筛选
- ✅ 高成功率 - 99%成功率 (95/96)
- ✅ 自动排除创业板 - 默认排除300xxx股票
- ✅ 自动发送报告 - TOP20 + 30只低吸机会

**评分体系**: 复用SmartStockSelector的200分制12因子评分系统

**排除板块**:
- 创业板 (300xxx) - 已默认排除
- 科创板 (688xxx) - 数据库中无
- 北交所 (8xxxxx) - 数据库中无

**包含板块**:
- 上海主板 (600/601/603/605)
- 深圳主板 (000)
- 中小板 (002)

**使用方式**:
```bash
# 手动执行筛选（自动排除创业板）
python analysis/market_screening_tencent.py

# 包含创业板
python analysis/market_screening_tencent.py --include-chinext
```

### 4. tencent_screening_scheduler.py - 定时任务调度器

**功能**: 每日8:30自动执行全市场筛选

**特点**:
- APScheduler定时调度
- 失败自动重试（最多3次）
- 完整日志记录
- 自动发送微信通知

**使用方式**:
```bash
# 启动定时调度（每日8:30自动执行）
python scheduler/tencent_screening_scheduler.py

# 手动执行一次筛选
python scheduler/tencent_screening_scheduler.py --once
```

### 5. daily_summary.py - 智能选股

**功能**: 每天15:10自动选出30只最具潜力股票

**评分因子** (200分制):
| 因子 | 分值 | 说明 |
|------|------|------|
| 基础分 | 100 | 固定分值 |
| 低吸位置 | 0-25 | 价格位置、RSI、KDJ综合 |
| 技术面 | 0-18 | MACD、KDJ、RSI |
| 涨跌幅 | 0-12 | 日涨跌幅区间 |
| 资金流向 | 0-12 | 量比、资金流入 |
| 均线系统 | 0-15 | 多头排列、均线支撑 |
| 布林带 | 0-12 | 下轨支撑、收口突破 |
| OBV能量潮 | -6~8 | 能量潮趋势 |
| 连续涨跌 | -7~7 | 连续涨跌天数 |
| 相对强度RPS | 0-10 | 强于大盘加分 |
| 换手率 | 0-8 | 3%-8%最优 |
| 波动率 | 0-8 | 日内波动 |
| 持仓加成 | 0-10 | 持仓股加分 |
| 板块龙头 | 0-8 | 板块内涨幅第1 |
| 板块强度 | -3~8 | 强势板块加分 |
| 板块轮动 | 0-15 | 动量+RSI+趋势 |

**强制包含逻辑**: 持仓股和候选股即使分数不够也会追加到TOP30

### 6. stock_10min_report.py - 10分钟监控报告

**功能**: 交易时段每10分钟自动发送监控报告

**报告内容**:
- 持仓概况 (成本、现价、盈亏)
- TOP30多因子评分排行
- 每只股票显示: 评分、价格、RSI、KDJ、MACD、位置、量比
- 信号标注: 超卖、KDJ低位、MACD金叉、低位

**数据来源**: Redis缓存优先，无缓存时实时API请求

### 7. t0_helper.py - 做T信号分析

**功能**: 10因子复合指标做T信号分析，动态权重适配市场环境

**10大因子**:
| 因子 | 趋势市权重 | 震荡市权重 | 说明 |
|-----|----------|----------|------|
| 日内位置 | 20 | 25 | 价格在当日高低点位置 |
| RSI | 15 | 20 | 相对强弱指标 |
| VWAP偏离 | 15 | 15 | 成交量加权平均价 |
| 量比 | 15 | 10 | 当前量/平均量 |
| MACD | 15 | 5 | 趋势判断 |
| 均线偏离 | 10 | 10 | 5分钟均线 |
| 布林带 | 5 | 15 | 震荡市重要 |
| KDJ-J | 0 | 10 | 超买超卖 |
| 分钟动量 | 5 | 0 | 连续涨跌根数 |
| 时间因素 | 独立 | 独立 | 开盘/尾盘 |

**市场环境识别**: 自动判断趋势市/震荡市，动态调整因子权重

**信号类型**:
- 卖出信号: 评分>=65、RSI超买、布林带上沿、KDJ-J超买、连涨5根
- 买入信号: 评分<=35、RSI超卖、布林带下沿、KDJ-J超卖、连跌5根

## 工具脚本说明

### check_db_stocks.py - 数据库股票查询

**功能**: 查询并显示数据库中的所有股票信息

**使用方式**:
```bash
python tools/check_db_stocks.py
```

**输出内容**:
- 数据库总股票数
- 按板块分类统计
- 每个板块的股票列表（显示前5只）

### chart_generator.py - K线图表生成器

**功能**: 为指定股票生成K线图表和技术指标

**使用方式**:
```bash
python tools/chart_generator.py sh600000
```

### query_stock_data.py - 股票数据查询工具

**功能**: 查询指定股票的实时和历史数据

**使用方式**:
```bash
python tools/query_stock_data.py sh600000
```

### check_monitor.py - 监控状态检查

**功能**: 检查各监控脚本的运行状态

**使用方式**:
```bash
python tools/check_monitor.py
```

### import_historical_data.py - 历史数据导入

**功能**: 导入股票的历史K线数据到数据库

**使用方式**:
```bash
python tools/import_historical_data.py
```

### start_redis_monitor.py - Redis监控工具

**功能**: 监控Redis服务状态和内存使用

**使用方式**:
```bash
python tools/start_redis_monitor.py
```

## 配置说明

### 持仓配置 [Holding]

记录当前持仓股票信息:

```ini
[Holding]
股票名 = 代码|成本价|持股数

# 示例
景旺电子 = sh603228|72.05|19900
东山精密 = sz002384|79.90|2000
```

### 候选股票 [Candidates]

关注但未持仓的股票:

```ini
[Candidates]
股票名 = 代码|板块

# 示例
招商银行 = sh600036|银行
中科曙光 = sh603019|AI算力
```

### 做T配置 [TTrading]

日内做T参数配置:

```ini
[TTrading]
股票名 = 代码|做T股数|卖出下限|卖出上限|买回下限|买回上限

# 示例
景旺电子 = sh603228|1000|63.0|65.0|60.0|62.0
```

### 全市场筛选配置 [Screening]

```ini
[Screening]
screening_time = 08:30      # 每日筛选时间
top_count = 100             # TOP股票数量
data_source = tencent       # 数据源（腾讯API）
max_workers = 10            # 最大线程数
max_retries = 3             # 失败重试次数
enable_fundamental = true   # 启用基本面分析
```

## 数据源切换

### 从AkShare切换到腾讯API

**问题**: AkShare API在某些环境下可能遇到网络代理问题

**解决方案**: 使用腾讯免费API

**优势**:
- ✅ 完全免费 - 无需注册
- ✅ 无限制 - 无调用次数限制
- ✅ 高可用 - 99%成功率
- ✅ 高性能 - 60秒完成95只股票
- ✅ 实时数据 - 与官方同步

**已迁移的模块**:
- `core/tencent_market_fetcher.py` - 腾讯API数据获取器
- `analysis/market_screening_tencent.py` - 腾讯API筛选器
- `scheduler/tencent_screening_scheduler.py` - 腾讯API调度器

**保留的模块**:
- `core/stock_data_fetcher.py` - 数据获取（支持多数据源）
- `analysis/stock_selector.py` - SmartStockSelector（数据源无关）

## 微信通知内容

### 全市场筛选报告（包含）
- TOP 20 优质股
- 30只低吸机会
- 统计信息（高分股、中分股、低分股）
- 执行耗时、分析数量

### 持仓告警（自动发送）
- 涨停/跌停告警
- 快速涨跌告警（±2%）
- 大资金流入/流出（5000万+）
- 做T信号（卖出/买回）

## 数据库结构

### stock_list - 股票列表

```sql
CREATE TABLE stock_list (
    code TEXT PRIMARY KEY,  -- 股票代码
    name TEXT NOT NULL,      -- 股票名称
    sector TEXT              -- 所属板块
);
```

当前数据库包含: 93只股票（已排除创业板3只）

## 依赖项

```
redis>=4.0.0
numpy>=1.19.0
requests>=2.25.0
apscheduler>=3.10.0  # 定时任务调度
pandas>=1.5.0        # 数据处理
```

## 股票代码格式

- 上海: `sh6位代码` (如: sh600036)
- 深圳: `sz6位代码` (如: sz000001)

## 板块代码规则

| 板块 | 代码规则 | 示例 | 状态 |
|------|---------|------|------|
| 上海主板 | sh600/601/603/605 | sh600036 | ✅ 包含 |
| 深圳主板 | sz000 | sz000001 | ✅ 包含 |
| 中小板 | sz002 | sz002475 | ✅ 包含 |
| 创业板 | sz300 | sz300274 | ❌ 已排除 |
| 科创板 | sh688 | sh688xxx | ❌ 无数据 |
| 北交所 | 8xxxxx, 43xxxx | 43xxxx | ❌ 无数据 |

## 常见问题

### Q: 为什么持仓告警没有触发？

A: 检查以下5个脚本是否都在运行：
```bash
tasklist | findstr python
```

应该看到至少5个python.exe进程。如果少于5个，请运行：
```bash
scripts\start_all.bat
```

### Q: 如何查看完整的TOP 100报告？

A: 查看以下文件：
- `top100_report.txt` - 文本格式报告
- `tencent_api_screening_final.json` - JSON格式数据
- `low_buy_opportunities.json` - 低吸机会列表

### Q: 如何排除/包含创业板？

A: 默认已排除创业板。如需包含：
```bash
python analysis/market_screening_tencent.py --include-chinext
```

### Q: 如何手动执行筛选？

A: 运行：
```bash
scripts\手动执行筛选_腾讯API.bat
```

或：
```bash
python analysis/market_screening_tencent.py
```

## 故障排查

### Redis连接失败

```bash
# 检查Redis状态
redis-cli ping

# 启动Redis (WSL)
sudo service redis-server start
```

### 没有持仓告警

检查5个核心脚本是否运行：
```bash
tasklist | findstr python
```

如果少于5个，重新启动：
```bash
scripts\start_all.bat
```

## 开源协议

MIT License

## 更新日志

### v1.0.0 (2026-02-06)

**A股智能监控系统 - 10分钟监控200分评分版**

#### 核心功能

- **实时监控**: 5秒级数据获取，实时监控95只热门股票
- **智能选股**: 每日15:10自动从数据库选出30只最具潜力股票
- **全市场筛选**: 每日8:30自动从全市场筛选TOP100优质股
- **持仓告警**: 实时监控持仓股票，自动发送涨跌停、快速涨跌、大资金流动、做T信号告警
- **10分钟报告**: 交易时段每10分钟自动发送监控报告
- **多因子评分**: 200分制评分系统（12因子：基础分、低吸位置、技术面、涨跌幅、资金流向、均线系统、布林带、OBV能量潮、连续涨跌、相对强度RPS、换手率、波动率、持仓加成、板块龙头、板块强度、板块轮动）

#### 数据源与技术栈

- **腾讯API**: 使用腾讯免费API，无需注册，无限制，99%成功率，60秒完成95只股票筛选
- **Redis缓存**: 热数据缓存，实时行情缓存60秒
- **SQLite存储**: 冷数据存储，股票列表和历史数据
- **APScheduler**: 定时任务调度，每日8:30和15:10自动执行

#### 系统特性

- **自动排除创业板**: 默认排除300xxx股票，专注主板和中小板
- **完整报告推送**: 自动发送TOP20 + 30只低吸机会 + 统计信息
- **5核心脚本架构**: 数据获取、持仓监控、10分钟报告、每日选股、全市场筛选
- **配置分离**: 所有股票信息从config.ini和数据库获取，无硬编码

## 贡献

欢迎提交 Issue 和 Pull Request！
