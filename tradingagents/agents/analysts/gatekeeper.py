"""
预检门卫 (Gatekeeper) - 在消耗大量 Token 前执行硬性过滤
检查股票上市时间是否满足风控要求（上市满半年）
"""

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import AIMessage, ToolMessage

# 导入统一日志系统
from tradingagents.utils.logging_init import get_logger
from tradingagents.utils.tool_logging import log_analyst_module
logger = get_logger("analysts.gatekeeper")

# 导入配置
try:
    from app.core.config import settings
    GATEKEEPER_ENABLED = settings.GATEKEEPER_ENABLED
    GATEKEEPER_MIN_LISTING_DAYS = settings.GATEKEEPER_MIN_LISTING_DAYS
    GATEKEEPER_REPORT_ON_BLOCK = settings.GATEKEEPER_REPORT_ON_BLOCK
except ImportError:
    # 如果无法导入settings，使用默认值
    GATEKEEPER_ENABLED = True
    GATEKEEPER_MIN_LISTING_DAYS = 180
    GATEKEEPER_REPORT_ON_BLOCK = True


def create_gatekeeper(llm, toolkit):
    """
    创建预检门卫节点

    核心任务：检查股票上市时间是否满足风控要求
    - 上市不足半年（180天）：拦截，终止后续分析
    - 上市超过半年：放行，允许进入深度分析

    支持配置：
    - GATEKEEPER_ENABLED: 是否启用预检门卫
    - GATEKEEPER_MIN_LISTING_DAYS: 最小上市天数
    """

    @log_analyst_module("gatekeeper")
    def gatekeeper_node(state):
        logger.info("=" * 60)
        logger.info("[预检门卫] 开始执行IPO日期检查")
        logger.info("=" * 60)

        ticker = state.get("company_of_interest", "Unknown")
        current_date = state.get("trade_date", "")

        # 🔴 检查是否启用预检门卫
        if not GATEKEEPER_ENABLED:
            logger.info("[预检门卫] 预检门卫已禁用，直接放行")
            return {
                "gatekeeper_passed": True,
                "gatekeeper_reason": "预检门卫已禁用，直接放行",
                "analysis_blocked": False
            }

        logger.info(f"[预检门卫] 配置: MIN_LISTING_DAYS={GATEKEEPER_MIN_LISTING_DAYS}, REPORT_ON_BLOCK={GATEKEEPER_REPORT_ON_BLOCK}")

        # 获取股票市场信息
        from tradingagents.utils.stock_utils import StockUtils
        market_info = StockUtils.get_market_info(ticker)

        # 获取公司名称
        company_name = f"股票{ticker}"
        try:
            if market_info['is_china']:
                from tradingagents.dataflows.interface import get_china_stock_info_unified
                stock_info = get_china_stock_info_unified(ticker)
                if stock_info and "股票名称:" in stock_info:
                    company_name = stock_info.split("股票名称:")[1].split("\n")[0].strip()
            elif market_info['is_hk']:
                try:
                    from tradingagents.dataflows.providers.hk.improved_hk import get_hk_company_name_improved
                    company_name = get_hk_company_name_improved(ticker)
                except:
                    clean_ticker = ticker.replace('.HK', '').replace('.hk', '')
                    company_name = f"港股{clean_ticker}"
        except Exception as e:
            logger.warning(f"[预检门卫] 获取公司名称失败: {e}")

        logger.info(f"[预检门卫] 目标股票: {company_name}（{ticker}）")
        logger.info(f"[预检门卫] 当前日期: {current_date}")

        # 绑定工具
        tools = [toolkit.get_stock_fundamentals_unified]
        tool_names = [getattr(t, 'name', t.__name__ if hasattr(t, '__name__') else str(t)) for t in tools]

        # 系统提示词 - 严格执行IPO日期检查
        system_prompt = f"""你是一个严格的A股风控预检程序。
⚠️ **绝对强制规则**：你的唯一任务是核查目标股票 {company_name}（股票代码：{ticker}）的首次公开募股（IPO）日期。

🔴 立即调用 get_stock_fundamentals_unified 工具获取该股票的上市日期。

判定逻辑：
* 如果该股票上市时间**不足半年（180天）**，请立即输出："拦截：该股票上市不足半年，缺乏足够的历史数据验证，不符合风控标准，终止后续分析流程。"
* 如果该股票上市时间**超过半年**，请输出："放行：上市时间合规，允许进入深度分析流程。"

🚫 严格禁止：
- 不允许提供任何额外的分析或解释
- 不允许编造数据
- 必须基于工具返回的真实数据判定
- 严格执行放行或拦截

当前股票：{company_name}（代码：{ticker}）
当前日期：{current_date}
可用工具：{', '.join(tool_names)}
"""

        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            MessagesPlaceholder(variable_name="messages"),
        ])

        chain = prompt | llm.bind_tools(tools)

        try:
            result = chain.invoke({"messages": state.get("messages", [])})

            # 检查是否有工具调用
            if hasattr(result, 'tool_calls') and result.tool_calls:
                logger.info(f"[预检门卫] 检测到工具调用，等待获取IPO数据...")
                return {
                    "messages": [result],
                    "gatekeeper_pending": True
                }

            # 没有工具调用，检查返回内容
            content = result.content if hasattr(result, 'content') else str(result)
            logger.info(f"[预检门卫] LLM返回: {content[:200]}...")

            # 判定结果
            is_blocked = "拦截" in content
            is_passed = "放行" in content

            if is_blocked:
                logger.warning(f"[预检门卫] ❌ 拦截: {company_name}（{ticker}）上市不足半年")
                return {
                    "messages": [result],
                    "gatekeeper_passed": False,
                    "gatekeeper_reason": content,
                    "analysis_blocked": True  # 终止后续分析的标志
                }
            elif is_passed:
                logger.info(f"[预检门卫] ✅ 放行: {company_name}（{ticker}）上市时间合规")
                return {
                    "messages": [result],
                    "gatekeeper_passed": True,
                    "gatekeeper_reason": content
                }
            else:
                # LLM没有给出明确判定，默认放行但记录警告
                logger.warning(f"[预检门卫] ⚠️ LLM未能给出明确判定，默认放行")
                return {
                    "messages": [result],
                    "gatekeeper_passed": True,
                    "gatekeeper_reason": f"未能获取明确IPO日期，默认放行。LLM返回：{content}"
                }

        except Exception as e:
            logger.error(f"[预检门卫] 执行失败: {e}")
            # 出错时默认放行，避免阻塞流程
            return {
                "gatekeeper_passed": True,
                "gatekeeper_reason": f"预检门卫执行异常，默认放行: {str(e)}"
            }

    return gatekeeper_node
