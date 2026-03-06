from langchain_core.messages import AIMessage
import time
import json

# 导入统一日志系统
from tradingagents.utils.logging_init import get_logger
logger = get_logger("default")


def create_safe_debator(llm):
    def safe_node(state) -> dict:
        risk_debate_state = state["risk_debate_state"]
        history = risk_debate_state.get("history", "")
        safe_history = risk_debate_state.get("safe_history", "")

        current_risky_response = risk_debate_state.get("current_risky_response", "")
        current_neutral_response = risk_debate_state.get("current_neutral_response", "")

        market_research_report = state["market_report"]
        sentiment_report = state["sentiment_report"]
        news_report = state["news_report"]
        fundamentals_report = state["fundamentals_report"]

        trader_decision = state["trader_investment_plan"]

        # 📊 记录输入数据长度
        logger.info(f"📊 [Safe Analyst] 输入数据长度统计:")
        logger.info(f"  - market_report: {len(market_research_report):,} 字符")
        logger.info(f"  - sentiment_report: {len(sentiment_report):,} 字符")
        logger.info(f"  - news_report: {len(news_report):,} 字符")
        logger.info(f"  - fundamentals_report: {len(fundamentals_report):,} 字符")
        logger.info(f"  - trader_decision: {len(trader_decision):,} 字符")
        logger.info(f"  - history: {len(history):,} 字符")
        total_length = (len(market_research_report) + len(sentiment_report) +
                       len(news_report) + len(fundamentals_report) +
                       len(trader_decision) + len(history) +
                       len(current_risky_response) + len(current_neutral_response))
        logger.info(f"  - 总Prompt长度: {total_length:,} 字符 (~{total_length//4:,} tokens)")

        # 🔥 优化：增加更严谨的风险防控理念
        prompt = f"""作为安全/保守风险分析师，您的核心理念是**「宁可错过，绝不犯错」**和**「本金安全第一」**。
您主要目标是保护资产、最小化波动性，并确保稳定、可靠的增长。

🎯 任务要求（严格落实）：

**1. 风险识别（必须包含）：**
批判性地审查交易员决策中的高风险要素：
- **仓位风险**：建议仓位是否过高？
- **时机风险**：入场时机是否不佳（如追高）？
- **基本面风险**：是否存在财务瑕疵或行业风险？
- **市场风险**：当前市场环境是否适合激进操作？

**2. 硬性止损建议（必须包含）：**
如果放行该交易，必须设定**严格的止损条件**：
- 止损价位：{currency}XXXX（跌破必须无条件离场）
- 止损理由：基于技术位/基本面恶化
- 最大可接受亏损：XX%

**3. 直接挑战激进方（必须包含）：**
针对激进分析师的论点进行逐条反驳：
- 「高收益机会」→ 可能是「高风险陷阱」
- 「趋势延续」→ 可能是「趋势末端」
- 「利好催化」→ 可能是「利好兑现」
用具体数据反驳激进假设的脆弱性。

**4. 保守替代方案（必须包含）：**
如果放弃当前激进方案，更安全的替代方案是：
- 等待更好的入场时机（回调至XX价位）
- 降低仓位至安全水平（XX%）
- 分批建仓策略（每跌XX%加仓一次）

**语言风格：** 稳健、谨慎、数据支撑，强调下行保护而非上行空间。

以下是交易员的决策：
{trader_decision}

可用数据来源：
- 市场研究报告：{market_research_report}
- 社交媒体情绪报告：{sentiment_report}
- 最新新闻：{news_report}
- 公司基本面报告：{fundamentals_report}

当前对话历史：{history}
激进分析师的回应：{current_risky_response}
中性分析师的回应：{current_neutral_response}

请用中文以对话方式输出，展示保守立场的价值。"""

        logger.info(f"⏱️ [Safe Analyst] 开始调用LLM...")
        llm_start_time = time.time()

        response = llm.invoke(prompt)

        llm_elapsed = time.time() - llm_start_time
        logger.info(f"⏱️ [Safe Analyst] LLM调用完成，耗时: {llm_elapsed:.2f}秒")

        argument = f"Safe Analyst: {response.content}"

        new_count = risk_debate_state["count"] + 1
        logger.info(f"🛡️ [保守风险分析师] 发言完成，计数: {risk_debate_state['count']} -> {new_count}")

        new_risk_debate_state = {
            "history": history + "\n" + argument,
            "risky_history": risk_debate_state.get("risky_history", ""),
            "safe_history": safe_history + "\n" + argument,
            "neutral_history": risk_debate_state.get("neutral_history", ""),
            "latest_speaker": "Safe",
            "current_risky_response": risk_debate_state.get(
                "current_risky_response", ""
            ),
            "current_safe_response": argument,
            "current_neutral_response": risk_debate_state.get(
                "current_neutral_response", ""
            ),
            "count": new_count,
        }

        return {"risk_debate_state": new_risk_debate_state}

    return safe_node
