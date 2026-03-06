/**
 * 交易员输出解析工具
 * 解析交易员JSON输出的前端版本
 */

// 交易员决策类型
export interface TraderDecision {
  action: 'BUY' | 'HOLD' | 'SELL' | 'PASS'
  entry_price?: number | null
  target_price?: number | null
  stop_loss?: number | null
  risk_reward_ratio?: number | null
  position_size_percent?: number | null
  confidence?: number | null
  risk_score?: number | null
  parsing_error: boolean
  raw_content?: string
}

// 动作中文映射
export const ActionLabels: Record<string, string> = {
  BUY: '买入',
  HOLD: '持有',
  SELL: '卖出',
  PASS: '观望'
}

// 动作颜色映射
export const ActionColors: Record<string, string> = {
  BUY: 'success',
  HOLD: 'warning',
  SELL: 'danger',
  PASS: 'info'
}

/**
 * 解析交易员JSON输出
 */
export function parseTraderJson(content: string): TraderDecision {
  const defaultResult: TraderDecision = {
    action: 'HOLD',
    entry_price: null,
    target_price: null,
    stop_loss: null,
    risk_reward_ratio: null,
    position_size_percent: null,
    confidence: 0.5,
    risk_score: 0.5,
    parsing_error: false,
    raw_content: content?.substring(0, 500) || ''
  }

  if (!content || content.length < 10) {
    defaultResult.parsing_error = true
    return defaultResult
  }

  try {
    // 方法1: 提取```json```块
    const jsonMatch = content.match(/```json\s*\n([\s\S]*?)\n```/)
    if (jsonMatch) {
      const result = JSON.parse(jsonMatch[1].trim())
      if (result.action) {
        return normalizeResult(result, content)
      }
    }

    // 方法2: 提取裸JSON
    const bareJsonMatch = content.match(/\{[\s\S]*"action"[\s\S]*\}/)
    if (bareJsonMatch) {
      const result = JSON.parse(bareJsonMatch[0])
      if (result.action) {
        return normalizeResult(result, content)
      }
    }

    // 方法3: 从文本提取
    const textResult = extractFromText(content)
    if (textResult.action !== 'HOLD') {
      return textResult
    }

    defaultResult.parsing_error = true
    return defaultResult
  } catch (e) {
    // 尝试从文本提取
    const textResult = extractFromText(content)
    if (textResult.action !== 'HOLD') {
      return textResult
    }
    defaultResult.parsing_error = true
    return defaultResult
  }
}

/**
 * 标准化解析结果
 */
function normalizeResult(result: any, rawContent: string): TraderDecision {
  return {
    action: normalizeAction(result.action),
    entry_price: safeFloat(result.entry_price),
    target_price: safeFloat(result.target_price),
    stop_loss: safeFloat(result.stop_loss),
    risk_reward_ratio: safeFloat(result.risk_reward_ratio),
    position_size_percent: safeInt(result.position_size_percent, 0, 100),
    confidence: safeFloat(result.confidence, 0, 1),
    risk_score: safeFloat(result.risk_score, 0, 1),
    parsing_error: false,
    raw_content: rawContent.substring(0, 500)
  }
}

/**
 * 标准化动作
 */
function normalizeAction(action: any): 'BUY' | 'HOLD' | 'SELL' | 'PASS' {
  if (!action) return 'HOLD'
  const actionStr = String(action).toUpperCase().trim()
  const actionMap: Record<string, 'BUY' | 'HOLD' | 'SELL' | 'PASS'> = {
    BUY: 'BUY',
    '买入': 'BUY',
    B: 'BUY',
    SELL: 'SELL',
    '卖出': 'SELL',
    S: 'SELL',
    HOLD: 'HOLD',
    '持有': 'HOLD',
    H: 'HOLD',
    PASS: 'PASS',
    '观望': 'PASS',
    P: 'PASS',
    SKIP: 'PASS'
  }
  return actionMap[actionStr] || 'HOLD'
}

/**
 * 安全转换为浮点数
 */
function safeFloat(value: any, min?: number, max?: number): number | null {
  if (value === null || value === undefined) return null
  const num = parseFloat(value)
  if (isNaN(num)) return null
  if (min !== undefined && num < min) return min
  if (max !== undefined && num > max) return max
  return num
}

/**
 * 安全转换为整数
 */
function safeInt(value: any, min?: number, max?: number): number | null {
  if (value === null || value === undefined) return null
  const num = parseInt(String(value), 10)
  if (isNaN(num)) return null
  if (min !== undefined && num < min) return min
  if (max !== undefined && num > max) return max
  return num
}

/**
 * 从文本中提取关键信息
 */
function extractFromText(content: string): TraderDecision {
  const result: TraderDecision = {
    action: 'HOLD',
    entry_price: null,
    target_price: null,
    stop_loss: null,
    risk_reward_ratio: null,
    position_size_percent: null,
    confidence: 0.5,
    risk_score: 0.5,
    parsing_error: true,
    raw_content: content.substring(0, 500)
  }

  // 提取动作
  const actionPatterns = [
    /最终交易建议[:：]\s*\*?\*?\s*(买入|持有|卖出|观望|BUY|HOLD|SELL|PASS)/i,
    /交易建议[:：]\s*(买入|持有|卖出|观望)/i,
    /(买入|持有|卖出|观望)[建议决策]/i
  ]
  for (const pattern of actionPatterns) {
    const match = content.match(pattern)
    if (match) {
      result.action = normalizeAction(match[1])
      break
    }
  }

  // 提取目标价
  const targetPatterns = [
    /目标价位?[:：]\s*[¥￥$]?\s*([\d.]+)/i,
    /target[_\s]?price[:：]\s*([\d.]+)/i
  ]
  for (const pattern of targetPatterns) {
    const match = content.match(pattern)
    if (match) {
      result.target_price = safeFloat(match[1])
      break
    }
  }

  // 提取止损价
  const stopPatterns = [
    /止损价位?[:：]\s*[¥￥$]?\s*([\d.]+)/i,
    /stop[_\s]?loss[:：]\s*([\d.]+)/i
  ]
  for (const pattern of stopPatterns) {
    const match = content.match(pattern)
    if (match) {
      result.stop_loss = safeFloat(match[1])
      break
    }
  }

  // 提取仓位
  const positionPatterns = [
    /仓位[:：]\s*(\d+)\s*[%％]?/i,
    /position[_\s]?size[:：]\s*(\d+)/i
  ]
  for (const pattern of positionPatterns) {
    const match = content.match(pattern)
    if (match) {
      result.position_size_percent = safeInt(match[1], 0, 100)
      break
    }
  }

  return result
}

/**
 * 生成简短摘要
 */
export function extractDecisionSummary(parsed: TraderDecision): string {
  const parts: string[] = []

  parts.push(`建议: ${ActionLabels[parsed.action] || parsed.action}`)

  if (parsed.target_price) {
    parts.push(`目标价: ${parsed.target_price.toFixed(2)}`)
  }
  if (parsed.stop_loss) {
    parts.push(`止损价: ${parsed.stop_loss.toFixed(2)}`)
  }
  if (parsed.risk_reward_ratio) {
    parts.push(`盈亏比: ${parsed.risk_reward_ratio.toFixed(1)}:1`)
  }
  if (parsed.position_size_percent && parsed.position_size_percent > 0) {
    parts.push(`仓位: ${parsed.position_size_percent}%`)
  }

  return parts.join(' | ')
}
