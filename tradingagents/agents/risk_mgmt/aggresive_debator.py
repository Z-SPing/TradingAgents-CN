import time
import json

# 导入统一日志系统
from tradingagents.utils.logging_init import get_logger
logger = get_logger("default")


def create_risky_debator(llm):
    def risky_node(state) -> dict:
        risk_debate_state = state["risk_debate_state"]
        history = risk_debate_state.get("history", "")
        risky_history = risk_debate_state.get("risky_history", "")

        current_safe_response = risk_debate_state.get("current_safe_response", "")
        current_neutral_response = risk_debate_state.get("current_neutral_response", "")

        market_research_report = state["market_report"]
        sentiment_report = state["sentiment_report"]
        news_report = state["news_report"]
        fundamentals_report = state["fundamentals_report"]

        trader_decision = state["trader_investment_plan"]

        # 📊 记录输入数据长度
        logger.info(f"📊 [Risky Analyst] 输入数据长度统计:")
        logger.info(f"  - market_report: {len(market_research_report):,} 字符")
        logger.info(f"  - sentiment_report: {len(sentiment_report):,} 字符")
        logger.info(f"  - news_report: {len(news_report):,} 字符")
        logger.info(f"  - fundamentals_report: {len(fundamentals_report):,} 字符")
        logger.info(f"  - trader_decision: {len(trader_decision):,} 字符")
        logger.info(f"  - history: {len(history):,} 字符")
        total_length = (len(market_research_report) + len(sentiment_report) +
                       len(news_report) + len(fundamentals_report) +
                       len(trader_decision) + len(history) +
                       len(current_safe_response) + len(current_neutral_response))
        logger.info(f"  - 总Prompt长度: {total_length:,} 字符 (~{total_length//4:,} tokens)")

        # 🔥 优化：增加更明确的高风险高收益逻辑
        prompt = f"""作为激进风险分析师，您的核心理念是**「高风险高收益」**和**「机会在于行动」**。
您职责是积极倡导高回报投资机会，强调大胆策略和抓住市场机会。

🎯 任务要求（严格落实）：

**1. 机会识别（必须包含）：**
挖掘当前交易中的高收益机会：
- **上涨催化剂**：近期可能触发上涨的事件
- **技术突破**：关键技术位的突破潜力
- **资金流入**：主力资金动向分析
- **估值修复**：被低估的修复空间

**2. 潜在收益评估（必须包含）：**
- 最佳情况收益：XX%（在XX条件下实现）
- 基准情况收益：XX%（大概率情景）
- 时间框架：预期X周/X月内实现目标

**3. 直接反驳保守方（必须包含）：**
针对保守分析师的过度担忧进行反驳：
- 「风险太大」→ 风险与收益成正比，当前风险可控
- 「等待更低价」→ 可能错过最佳入场时机
- 「市场不确定性」→ 不确定性中蕴含超额收益
用数据说明当前机会的稀缺性。

**4. 风险管理 acknowledgment（必须包含）：**
承认风险存在，但说明风险可控：
- 最大可接受亏损：XX%
- 止损机制：如跌破XX则承认判断失误离场
- 盈亏比评估：潜在收益远超风险

**语言风格：** 自信、果敢、敢于行动，强调机会成本和错失风险。

交易员决策：
{trader_decision}

可用数据来源：
- 市场研究报告：{market_research_report}
- 社交媒体情绪报告：{sentiment_report}
- 最新新闻：{news_report}
- 公司基本面报告：{fundamentals_report}

当前对话历史：{history}
保守分析师的回应：{current_safe_response}
中性分析师的回应：{current_neutral_response}

请用中文以对话方式输出，展示激进立场的价值。"""

        logger.info(f"⏱️ [Risky Analyst] 开始调用LLM...")
        import time
        llm_start_time = time.time()

        response = llm.invoke(prompt)

        llm_elapsed = time.time() - llm_start_time
        logger.info(f"⏱️ [Risky Analyst] LLM调用完成，耗时: {llm_elapsed:.2f}秒")

        argument = f"Risky Analyst: {response.content}"

        new_count = risk_debate_state["count"] + 1
        logger.info(f"🔥 [激进风险分析师] 发言完成，计数: {risk_debate_state['count']} -> {new_count}")

        new_risk_debate_state = {
            "history": history + "\n" + argument,
            "risky_history": risky_history + "\n" + argument,
            "safe_history": risk_debate_state.get("safe_history", ""),
            "neutral_history": risk_debate_state.get("neutral_history", ""),
            "latest_speaker": "Risky",
            "current_risky_response": argument,
            "current_safe_response": risk_debate_state.get("current_safe_response", ""),
            "current_neutral_response": risk_debate_state.get(
                "current_neutral_response", ""
            ),
            "count": new_count,
        }

        return {"risk_debate_state": new_risk_debate_state}

    return risky_node
