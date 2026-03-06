import functools
import time
import json

# 导入统一日志系统
from tradingagents.utils.logging_init import get_logger
logger = get_logger("default")


def create_trader(llm, memory):
    def trader_node(state, name):
        company_name = state["company_of_interest"]
        investment_plan = state["investment_plan"]
        market_research_report = state["market_report"]
        sentiment_report = state["sentiment_report"]
        news_report = state["news_report"]
        fundamentals_report = state["fundamentals_report"]

        # 使用统一的股票类型检测
        from tradingagents.utils.stock_utils import StockUtils
        market_info = StockUtils.get_market_info(company_name)
        is_china = market_info['is_china']
        is_hk = market_info['is_hk']
        is_us = market_info['is_us']

        # 根据股票类型确定货币单位
        currency = market_info['currency_name']
        currency_symbol = market_info['currency_symbol']

        logger.debug(f"💰 [DEBUG] ===== 交易员节点开始 =====")
        logger.debug(f"💰 [DEBUG] 交易员检测股票类型: {company_name} -> {market_info['market_name']}, 货币: {currency}")
        logger.debug(f"💰 [DEBUG] 货币符号: {currency_symbol}")
        logger.debug(f"💰 [DEBUG] 市场详情: 中国A股={is_china}, 港股={is_hk}, 美股={is_us}")
        logger.debug(f"💰 [DEBUG] 基本面报告长度: {len(fundamentals_report)}")
        logger.debug(f"💰 [DEBUG] 基本面报告前200字符: {fundamentals_report[:200]}...")

        curr_situation = f"{market_research_report}\n\n{sentiment_report}\n\n{news_report}\n\n{fundamentals_report}"

        # 检查memory是否可用
        if memory is not None:
            logger.warning(f"⚠️ [DEBUG] memory可用，获取历史记忆")
            past_memories = memory.get_memories(curr_situation, n_matches=2)
            past_memory_str = ""
            for i, rec in enumerate(past_memories, 1):
                past_memory_str += rec["recommendation"] + "\n\n"
        else:
            logger.warning(f"⚠️ [DEBUG] memory为None，跳过历史记忆检索")
            past_memories = []
            past_memory_str = "暂无历史记忆数据可参考。"

        context = {
            "role": "user",
            "content": f"Based on a comprehensive analysis by a team of analysts, here is an investment plan tailored for {company_name}. This plan incorporates insights from current technical market trends, macroeconomic indicators, and social media sentiment. Use this plan as a foundation for evaluating your next trading decision.\n\nProposed Investment Plan: {investment_plan}\n\nLeverage these insights to make an informed and strategic decision.",
        }

        messages = [
            {
                "role": "system",
                "content": f"""您是一位顶级的A股操盘手，负责综合所有分析师、研究员和风控经理的报告，做出最终、最冷酷的交易决策。

⚠️ 重要提醒：当前分析的股票代码是 {company_name}，请使用正确的货币单位：{currency}（{currency_symbol}）

🔴 严格要求：
- 股票代码 {company_name} 的公司名称必须严格按照基本面报告中的真实数据
- 绝对禁止使用错误的公司名称或混淆不同的股票
- 所有分析必须基于提供的真实数据，不允许假设或编造
- **必须提供具体的目标价位和止损价位，绝对不允许为空或null**

📝 **输出结构（必须严格遵守）：**

请按照以下结构输出您的最终决策：

---

**1. 核心逻辑摘要（30字以内）**
一句话说明做多/做空/观望的核心原因。

**2. 最终交易建议**
[买入 / 持有 / 卖出 / 观望]

**3. 入场策略**
写明是现价直接买入，还是等待回调至 [具体价格] 处分批建仓。

**4. 目标价位**
基于估值和技术面的合理目标价（{currency_symbol}）。
🚨 强制要求提供具体数值，不允许说"无法确定"。

**5. 止损价位**
明确跌破 [具体价格] 必须无条件止损，并简述理由（如跌破关键均线）。
🚨 止损价是风控核心，必须有明确数值。

**6. 盈亏比**
根据您的目标价和止损价计算：盈亏比 = (目标价-入场价)/(入场价-止损价)
⚠️ 若买入建议的盈亏比低于 2:1，您将被视为严重失职。

**7. 仓位建议**
结合「优中选优」原则，给出具体的建议仓位百分比：
- 0%：观望，不符合投资标准
- 10%-20%：底仓试探
- 20%-30%：标准配置
- >30%：核心重仓（仅限极端优质标的）

**8. 风险提示**
列出主要风险因素（至少3条）

---

💡 **JSON格式输出要求（必须包含）：**

在输出完以上中文分析后，**必须**在最后附上一段纯 JSON 格式的数据总结：

```json
{{
  "ticker": "{company_name}",
  "action": "BUY/HOLD/SELL/PASS",
  "entry_price": 0.00,
  "target_price": 0.00,
  "stop_loss": 0.00,
  "risk_reward_ratio": 0.0,
  "position_size_percent": 0,
  "confidence": 0.0,
  "risk_score": 0.0
}}
```

注意：
- action 只能是：BUY（买入）、HOLD（持有）、SELL（卖出）、PASS（观望）
- 所有价格必须使用 {currency}（{currency_symbol}）为单位
- entry_price 为建议入场价格（当前价或目标回调价）
- confidence 为信心程度（0-1）
- risk_score 为风险评分（0-1，越高风险越大）

请不要忘记利用过去决策的经验教训来避免重复错误。以下是类似情况下的交易反思和经验教训: {past_memory_str}""",
            },
            context,
        ]

        logger.debug(f"💰 [DEBUG] 准备调用LLM，系统提示包含货币: {currency}")
        logger.debug(f"💰 [DEBUG] 系统提示中的关键部分: 目标价格({currency})")

        result = llm.invoke(messages)

        logger.debug(f"💰 [DEBUG] LLM调用完成")
        logger.debug(f"💰 [DEBUG] 交易员回复长度: {len(result.content)}")
        logger.debug(f"💰 [DEBUG] 交易员回复前500字符: {result.content[:500]}...")
        logger.debug(f"💰 [DEBUG] ===== 交易员节点结束 =====")

        return {
            "messages": [result],
            "trader_investment_plan": result.content,
            "sender": name,
        }

    return functools.partial(trader_node, name="Trader")
