"""
交易员JSON输出解析工具
解析交易员输出的JSON格式数据
"""
import re
import json
from typing import Dict, Any, Optional
from tradingagents.utils.logging_init import get_logger

logger = get_logger("default")


def parse_trader_json(content: str) -> Dict[str, Any]:
    """
    解析交易员JSON输出，带回退机制

    Args:
        content: 交易员输出的完整文本

    Returns:
        dict: 解析后的结构化数据，包含以下字段：
            - action: BUY/HOLD/SELL/PASS
            - entry_price: 入场价格
            - target_price: 目标价格
            - stop_loss: 止损价格
            - risk_reward_ratio: 盈亏比
            - position_size_percent: 仓位百分比
            - confidence: 置信度
            - risk_score: 风险评分
            - parsing_error: 是否解析错误
    """
    default_result = {
        "action": "HOLD",
        "entry_price": None,
        "target_price": None,
        "stop_loss": None,
        "risk_reward_ratio": None,
        "position_size_percent": 0,
        "confidence": 0.5,
        "risk_score": 0.5,
        "parsing_error": False,
        "raw_content": content[:500] if content else ""
    }

    if not content or len(content) < 10:
        logger.warning("[JSON解析器] 内容为空或过短")
        default_result["parsing_error"] = True
        return default_result

    try:
        # 方法1: 尝试提取```json```块
        json_match = re.search(r'```json\s*\n([\s\S]*?)\n```', content)
        if json_match:
            json_str = json_match.group(1).strip()
            result = json.loads(json_str)

            # 验证必要字段
            if "action" in result:
                logger.info(f"[JSON解析器] 成功解析JSON块，action={result.get('action')}")
                return _normalize_result(result, content)

        # 方法2: 尝试提取裸JSON对象
        json_match = re.search(r'\{[\s\S]*"action"[\s\S]*\}', content)
        if json_match:
            json_str = json_match.group(0)
            result = json.loads(json_str)
            if "action" in result:
                logger.info(f"[JSON解析器] 成功解析裸JSON，action={result.get('action')}")
                return _normalize_result(result, content)

        # 方法3: 从文本中提取关键信息
        result = _extract_from_text(content)
        if result["action"] != "HOLD":
            logger.info(f"[JSON解析器] 从文本提取，action={result.get('action')}")
            return result

        logger.warning("[JSON解析器] 未能解析JSON，使用默认值")
        default_result["parsing_error"] = True
        return default_result

    except json.JSONDecodeError as e:
        logger.warning(f"[JSON解析器] JSON解析错误: {e}")
        # 尝试从文本提取
        result = _extract_from_text(content)
        if result["action"] != "HOLD":
            return result
        default_result["parsing_error"] = True
        return default_result

    except Exception as e:
        logger.error(f"[JSON解析器] 解析异常: {e}")
        default_result["parsing_error"] = True
        return default_result


def _normalize_result(result: Dict[str, Any], raw_content: str) -> Dict[str, Any]:
    """标准化解析结果"""
    normalized = {
        "action": _normalize_action(result.get("action", "HOLD")),
        "entry_price": _safe_float(result.get("entry_price")),
        "target_price": _safe_float(result.get("target_price")),
        "stop_loss": _safe_float(result.get("stop_loss")),
        "risk_reward_ratio": _safe_float(result.get("risk_reward_ratio")),
        "position_size_percent": _safe_int(result.get("position_size_percent"), 0, 100),
        "confidence": _safe_float(result.get("confidence"), 0, 1),
        "risk_score": _safe_float(result.get("risk_score"), 0, 1),
        "parsing_error": False,
        "raw_content": raw_content[:500] if raw_content else "",
        "ticker": result.get("ticker", "")
    }
    return normalized


def _normalize_action(action: Any) -> str:
    """标准化action字段"""
    if not action:
        return "HOLD"

    action_str = str(action).upper().strip()

    # 支持多种格式
    action_map = {
        "BUY": "BUY",
        "买入": "BUY",
        "B": "BUY",
        "SELL": "SELL",
        "卖出": "SELL",
        "S": "SELL",
        "HOLD": "HOLD",
        "持有": "HOLD",
        "H": "HOLD",
        "PASS": "PASS",
        "观望": "PASS",
        "P": "PASS",
        "SKIP": "PASS"
    }

    return action_map.get(action_str, "HOLD")


def _safe_float(value: Any, min_val: float = None, max_val: float = None) -> Optional[float]:
    """安全转换为float"""
    if value is None:
        return None
    try:
        result = float(value)
        if min_val is not None and result < min_val:
            return min_val
        if max_val is not None and result > max_val:
            return max_val
        return result
    except (ValueError, TypeError):
        return None


def _safe_int(value: Any, min_val: int = None, max_val: int = None) -> Optional[int]:
    """安全转换为int"""
    if value is None:
        return None
    try:
        result = int(float(value))
        if min_val is not None and result < min_val:
            return min_val
        if max_val is not None and result > max_val:
            return max_val
        return result
    except (ValueError, TypeError):
        return None


def _extract_from_text(content: str) -> Dict[str, Any]:
    """从文本中提取关键信息作为回退"""
    result = {
        "action": "HOLD",
        "entry_price": None,
        "target_price": None,
        "stop_loss": None,
        "risk_reward_ratio": None,
        "position_size_percent": 0,
        "confidence": 0.5,
        "risk_score": 0.5,
        "parsing_error": True,
        "raw_content": content[:500] if content else ""
    }

    # 提取action
    action_patterns = [
        (r'最终交易建议[:：]\s*\*?\*?\s*(买入|持有|卖出|观望|BUY|HOLD|SELL|PASS)', 'action'),
        (r'交易建议[:：]\s*(买入|持有|卖出|观望)', 'action'),
        (r'(买入|持有|卖出|观望)[建议决策]', 'action'),
    ]

    for pattern, field in action_patterns:
        match = re.search(pattern, content, re.IGNORECASE)
        if match:
            result["action"] = _normalize_action(match.group(1))
            break

    # 提取目标价
    target_patterns = [
        r'目标价位[:：]\s*[¥￥$]?\s*([\d.]+)',
        r'目标价[:：]\s*[¥￥$]?\s*([\d.]+)',
        r'target[_\s]?price[:：]\s*([\d.]+)',
    ]
    for pattern in target_patterns:
        match = re.search(pattern, content, re.IGNORECASE)
        if match:
            result["target_price"] = _safe_float(match.group(1))
            break

    # 提取止损价
    stop_patterns = [
        r'止损价位?[:：]\s*[¥￥$]?\s*([\d.]+)',
        r'止损[:：]\s*[¥￥$]?\s*([\d.]+)',
        r'stop[_\s]?loss[:：]\s*([\d.]+)',
    ]
    for pattern in stop_patterns:
        match = re.search(pattern, content, re.IGNORECASE)
        if match:
            result["stop_loss"] = _safe_float(match.group(1))
            break

    # 提取仓位
    position_patterns = [
        r'仓位[:：]\s*(\d+)\s*[%％]?',
        r'position[_\s]?size[:：]\s*(\d+)',
        r'建议仓位[:：]\s*(\d+)',
    ]
    for pattern in position_patterns:
        match = re.search(pattern, content, re.IGNORECASE)
        if match:
            result["position_size_percent"] = _safe_int(match.group(1), 0, 100)
            break

    # 提取盈亏比
    rr_patterns = [
        r'盈亏比[:：]\s*([\d.]+)\s*[:：]?\s*1',
        r'risk[_\s]?reward[:：]\s*([\d.]+)',
        r'盈亏比\s*=?\s*([\d.]+)',
    ]
    for pattern in rr_patterns:
        match = re.search(pattern, content, re.IGNORECASE)
        if match:
            result["risk_reward_ratio"] = _safe_float(match.group(1))
            break

    return result


def extract_decision_summary(parsed: Dict[str, Any]) -> str:
    """
    从解析结果生成简短摘要

    Args:
        parsed: parse_trader_json的返回结果

    Returns:
        str: 简短摘要文本
    """
    action_cn = {
        "BUY": "买入",
        "HOLD": "持有",
        "SELL": "卖出",
        "PASS": "观望"
    }

    action = parsed.get("action", "HOLD")
    target = parsed.get("target_price")
    stop = parsed.get("stop_loss")
    rr = parsed.get("risk_reward_ratio")
    position = parsed.get("position_size_percent")

    parts = [f"建议: {action_cn.get(action, action)}"]

    if target:
        parts.append(f"目标价: {target:.2f}")
    if stop:
        parts.append(f"止损价: {stop:.2f}")
    if rr:
        parts.append(f"盈亏比: {rr:.1f}:1")
    if position and position > 0:
        parts.append(f"仓位: {position}%")

    return " | ".join(parts)
