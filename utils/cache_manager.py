#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
缓存管理器
提供Redis缓存管理功能
"""

import json
import redis
from typing import Optional, Any, Dict, List
from config_loader import get_config
from utils.logger import get_logger

logger = get_logger("CacheManager")


class CacheManager:
    """Redis缓存管理器"""

    def __init__(self):
        """初始化缓存管理器"""
        try:
            redis_config = get_config().get_redis_config()
            self.redis = redis.Redis(
                host=redis_config['host'],
                port=redis_config['port'],
                db=redis_config['db'],
                decode_responses=False
            )
            self.redis.ping()
            self.enabled = True
            logger.info(f"Redis连接成功: {redis_config['host']}:{redis_config['port']}")
        except Exception as e:
            logger.error(f"Redis连接失败: {e}")
            self.enabled = False
            self.redis = None

    def is_enabled(self) -> bool:
        """检查缓存是否可用"""
        return self.enabled

    def set(self, key: str, value: Any, ttl: int = 3600) -> bool:
        """
        设置缓存

        Args:
            key: 键名
            value: 值
            ttl: 过期时间(秒)

        Returns:
            是否成功
        """
        if not self.enabled:
            return False

        try:
            if isinstance(value, (dict, list)):
                value = json.dumps(value, ensure_ascii=False)

            self.redis.setex(key, ttl, value)
            return True
        except Exception as e:
            logger.warning(f"缓存设置失败 {key}: {e}")
            return False

    def get(self, key: str) -> Optional[Any]:
        """
        获取缓存

        Args:
            key: 键名

        Returns:
            缓存值
        """
        if not self.enabled:
            return None

        try:
            data = self.redis.get(key)
            if data:
                # 尝试解析JSON
                try:
                    return json.loads(data)
                except:
                    return data.decode('utf-8') if isinstance(data, bytes) else data
        except Exception as e:
            logger.warning(f"缓存获取失败 {key}: {e}")

        return None

    def delete(self, key: str) -> bool:
        """
        删除缓存

        Args:
            key: 键名

        Returns:
            是否成功
        """
        if not self.enabled:
            return False

        try:
            self.redis.delete(key)
            return True
        except Exception as e:
            logger.warning(f"缓存删除失败 {key}: {e}")
            return False

    def exists(self, key: str) -> bool:
        """
        检查缓存是否存在

        Args:
            key: 键名

        Returns:
            是否存在
        """
        if not self.enabled:
            return False

        try:
            return self.redis.exists(key) > 0
        except Exception as e:
            logger.warning(f"缓存检查失败 {key}: {e}")
            return False

    def hset(self, name: str, key: str, value: Any, ttl: int = 3600) -> bool:
        """
        设置哈希缓存

        Args:
            name: 哈希表名
            key: 字段名
            value: 值
            ttl: 过期时间(秒)

        Returns:
            是否成功
        """
        if not self.enabled:
            return False

        try:
            if isinstance(value, (dict, list)):
                value = json.dumps(value, ensure_ascii=False)

            self.redis.hset(name, key, value)
            if ttl > 0:
                self.redis.expire(name, ttl)
            return True
        except Exception as e:
            logger.warning(f"哈希缓存设置失败 {name}.{key}: {e}")
            return False

    def hget(self, name: str, key: str) -> Optional[Any]:
        """
        获取哈希缓存

        Args:
            name: 哈希表名
            key: 字段名

        Returns:
            缓存值
        """
        if not self.enabled:
            return None

        try:
            data = self.redis.hget(name, key)
            if data:
                try:
                    return json.loads(data)
                except:
                    return data.decode('utf-8') if isinstance(data, bytes) else data
        except Exception as e:
            logger.warning(f"哈希缓存获取失败 {name}.{key}: {e}")

        return None

    def hgetall(self, name: str) -> Dict[str, Any]:
        """
        获取整个哈希表

        Args:
            name: 哈希表名

        Returns:
            哈希表数据
        """
        if not self.enabled:
            return {}

        try:
            data = self.redis.hgetall(name)
            result = {}
            for key, value in data.items():
                key_str = key.decode('utf-8') if isinstance(key, bytes) else key
                try:
                    result[key_str] = json.loads(value)
                except:
                    result[key_str] = value.decode('utf-8') if isinstance(value, bytes) else value
            return result
        except Exception as e:
            logger.warning(f"哈希表获取失败 {name}: {e}")

        return {}

    def save_stock_list(self, stocks: List[Dict], ttl: int = 86400) -> bool:
        """
        保存股票列表到缓存

        Args:
            stocks: 股票列表
            ttl: 过期时间(秒)，默认24小时

        Returns:
            是否成功
        """
        return self.set("market:stock_list", stocks, ttl)

    def get_stock_list(self) -> Optional[List[Dict]]:
        """获取缓存的股票列表"""
        return self.get("market:stock_list")

    def save_stock_data(self, code: str, data: Dict, ttl: int = 3600) -> bool:
        """
        保存单个股票数据

        Args:
            code: 股票代码
            data: 股票数据
            ttl: 过期时间(秒)

        Returns:
            是否成功
        """
        return self.set(f"stock:data:{code}", data, ttl)

    def get_stock_data(self, code: str) -> Optional[Dict]:
        """获取单个股票数据"""
        return self.get(f"stock:data:{code}")

    def save_top_stocks(self, top_n: int, stocks: List[Dict], ttl: int = 86400) -> bool:
        """
        保存TOP股票列表

        Args:
            top_n: TOP数量
            stocks: 股票列表
            ttl: 过期时间(秒)

        Returns:
            是否成功
        """
        return self.set(f"market:top{top_n}", stocks, ttl)

    def get_top_stocks(self, top_n: int) -> Optional[List[Dict]]:
        """获取TOP股票列表"""
        return self.get(f"market:top{top_n}")

    def save_screening_result(self, result: Dict, ttl: int = 86400) -> bool:
        """
        保存筛选结果

        Args:
            result: 筛选结果
            ttl: 过期时间(秒)

        Returns:
            是否成功
        """
        return self.set("market:screening:result", result, ttl)

    def get_screening_result(self) -> Optional[Dict]:
        """获取筛选结果"""
        return self.get("market:screening:result")

    def clear_pattern(self, pattern: str) -> int:
        """
        批量删除匹配模式的缓存

        Args:
            pattern: 键名模式 (如 "stock:data:*")

        Returns:
            删除的数量
        """
        if not self.enabled:
            return 0

        try:
            keys = self.redis.keys(pattern)
            if keys:
                return self.redis.delete(*keys)
        except Exception as e:
            logger.warning(f"批量删除缓存失败 {pattern}: {e}")

        return 0


# 全局单例
_cache_manager = None


def get_cache_manager() -> CacheManager:
    """获取缓存管理器单例"""
    global _cache_manager
    if _cache_manager is None:
        _cache_manager = CacheManager()
    return _cache_manager
