#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sqlite3

conn = sqlite3.connect('data/stock_data.db')
cursor = conn.cursor()

# 查看所有股票
cursor.execute('SELECT name, code, sector FROM stock_list ORDER BY sector, name')
stocks = cursor.fetchall()

print(f"数据库中共有 {len(stocks)} 只股票\n")

# 按板块分类统计
sectors = {}
for name, code, sector in stocks:
    if sector not in sectors:
        sectors[sector] = []
    sectors[sector].append((name, code))

print("=== 按板块分类 ===")
for sector, stocks_list in sorted(sectors.items()):
    print(f"\n{sector} ({len(stocks_list)}只):")
    for name, code in stocks_list[:5]:  # 每个板块只显示前5只
        print(f"  {name} ({code})")
    if len(stocks_list) > 5:
        print(f"  ... 还有{len(stocks_list)-5}只")

conn.close()
