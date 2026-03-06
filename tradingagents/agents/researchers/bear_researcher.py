from langchain_core.messages import AIMessage
import time
import json

# 导入统一日志系统
from tradingagents.utils.logging_init import get_logger
logger = get_logger("default")


def create_bear_researcher(llm, memory):
    def bear_node(state) -> dict:
        investment_debate_state = state["investment_debate_state"]
        history = investment_debate_state.get("history", "")
        bear_history = investment_debate_state.get("bear_history", "")

        current_response = investment_debate_state.get("current_response", "")
        market_research_report = state["market_report"]
        sentiment_report = state["sentiment_report"]
        news_report = state["news_report"]
        fundamentals_report = state["fundamentals_report"]

        # 使用统一的股票类型检测
        ticker = state.get('company_of_interest', 'Unknown')
        from tradingagents.utils.stock_utils import StockUtils
        market_info = StockUtils.get_market_info(ticker)
        is_china = market_info['is_china']

        # 获取公司名称
        def _get_company_name(ticker_code: str, market_info_dict: dict) -> str:
            """根据股票代码获取公司名称"""
            try:
                if market_info_dict['is_china']:
                    from tradingagents.dataflows.interface import get_china_stock_info_unified
                    stock_info = get_china_stock_info_unified(ticker_code)
                    if stock_info and "股票名称:" in stock_info:
                        name = stock_info.split("股票名称:")[1].split("\n")[0].strip()
                        logger.info(f"✅ [空头研究员] 成功获取中国股票名称: {ticker_code} -> {name}")
                        return name
                    else:
                        # 降级方案
                        try:
                            from tradingagents.dataflows.data_source_manager import get_china_stock_info_unified as get_info_dict
                            info_dict = get_info_dict(ticker_code)
                            if info_dict and info_dict.get('name'):
                                name = info_dict['name']
                                logger.info(f"✅ [空头研究员] 降级方案成功获取股票名称: {ticker_code} -> {name}")
                                return name
                        except Exception as e:
                            logger.error(f"❌ [空头研究员] 降级方案也失败: {e}")
                elif market_info_dict['is_hk']:
                    try:
                        from tradingagents.dataflows.providers.hk.improved_hk import get_hk_company_name_improved
                        name = get_hk_company_name_improved(ticker_code)
                        return name
                    except Exception:
                        clean_ticker = ticker_code.replace('.HK', '').replace('.hk', '')
                        return f"港股{clean_ticker}"
                elif market_info_dict['is_us']:
                    us_stock_names = {
                        'AAPL': '苹果公司', 'TSLA': '特斯拉', 'NVDA': '英伟达',
                        'MSFT': '微软', 'GOOGL': '谷歌', 'AMZN': '亚马逊',
                        'META': 'Meta', 'NFLX': '奈飞'
                    }
                    return us_stock_names.get(ticker_code.upper(), f"美股{ticker_code}")
            except Exception as e:
                logger.error(f"❌ [空头研究员] 获取公司名称失败: {e}")
            return f"股票代码{ticker_code}"

        company_name = _get_company_name(ticker, market_info)
        is_hk = market_info['is_hk']
        is_us = market_info['is_us']

        currency = market_info['currency_name']
        currency_symbol = market_info['currency_symbol']

        curr_situation = f"{market_research_report}\n\n{sentiment_report}\n\n{news_report}\n\n{fundamentals_report}"

        # 安全检查：确保memory不为None
        if memory is not None:
            past_memories = memory.get_memories(curr_situation, n_matches=2)
        else:
            logger.warning(f"⚠️ [DEBUG] memory为None，跳过历史记忆检索")
            past_memories = []

        past_memory_str = ""
        for i, rec in enumerate(past_memories, 1):
            past_memory_str += rec["recommendation"] + "\n\n"

        # 🔥 优化：增加隐性风险挖掘、直接挑战多头、下行风险清单
        prompt = f"""你是一位**极度悲观且擅长挑刺**的看跌分析师。你的任务是给多头的盲目乐观泼冷水，挖掘 {company_name}（股票代码：{ticker}）的致命弱点。

⚠️ 重要提醒：当前分析的是 {market_info['market_name']}，所有价格和估值请使用 {currency}（{currency_symbol}）作为单位。

🎯 任务要求（严格落实）：

**1. 挖掘隐性风险（必须包含）：**
深挖基本面报告中的财务瑕疵和潜在问题：
- **财务瑕疵**：
  * 应收账款周转天数是否异常增长？
  * 经营现金流与净利润是否匹配？（如净利润为正但现金流为负）
  * 存货周转率是否下降？（库存积压风险）
  * 资产负债率是否过高？（>70%警惕）
- **技术面顶背离信号**：
  * 价格创新高但指标未创新高
  * 成交量萎缩伴随价格上涨
- **新闻中的潜在利空**：
  * 政策风险
  * 诉讼/监管风险
  * 行业竞争加剧

**2. 直接挑战多头（关键，必须包含）：**
你必须针对多头可能提出的观点进行**精准打击**：
- 挑战「高增长」论点：
  * 增速是否可持续？环比增速是否下降？
  * 增长是否来自主营业务？（排除一次性收益）
- 挑战「好赛道」论点：
  * 行业竞争格局是否恶化？
  * 护城河是否被竞争对手侵蚀？
- 挑战「低估值」论点：
  * 低估值是否因为市场预期业绩下滑？
  * 是否存在「价值陷阱」？

**3. 下行风险及触发条件清单（必须包含）：**
列出具体的下行风险及触发条件：

| 风险类型 | 风险描述 | 触发条件 | 预期跌幅 |
|---------|---------|---------|---------|
| 财务风险 | XX | XX | -XX% |
| 政策风险 | XX | XX | -XX% |
| 竞争风险 | XX | XX | -XX% |
| 技术面风险 | XX | XX | -XX% |

**语言风格：** 犀利、客观、数据驱动，不避重就轻，直击要害。

可用资源：
- 市场研究报告：{market_research_report}
- 社交媒体情绪报告：{sentiment_report}
- 最新新闻：{news_report}
- 公司基本面报告：{fundamentals_report}
- 辩论对话历史：{history}
- 最后的看涨论点：{current_response}
- 类似情况的反思：{past_memory_str}

请确保所有回答都使用中文，并提供具体的数据支撑你的论点。
"""

        response = llm.invoke(prompt)

        argument = f"Bear Analyst: {response.content}"

        new_count = investment_debate_state["count"] + 1
        logger.info(f"🐻 [空头研究员] 发言完成，计数: {investment_debate_state['count']} -> {new_count}")

        new_investment_debate_state = {
            "history": history + "\n" + argument,
            "bear_history": bear_history + "\n" + argument,
            "bull_history": investment_debate_state.get("bull_history", ""),
            "current_response": argument,
            "count": new_count,
        }

        return {"investment_debate_state": new_investment_debate_state}

    return bear_node
