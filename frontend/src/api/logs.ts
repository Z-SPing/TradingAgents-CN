/**
 * 日志管理 API
 */

import { ApiClient } from './request'

export interface LogFileInfo {
  name: string
  path: string
  size: number
  size_mb: number
  modified_at: string
  type: 'error' | 'webapi' | 'worker' | 'access' | 'other'
}

export interface LogContentResponse {
  filename: string
  lines: string[]
  stats: {
    total_lines: number
    filtered_lines: number
    error_count: number
    warning_count: number
    info_count: number
    debug_count: number
  }
}

export interface LogStatistics {
  total_files: number
  total_size_mb: number
  error_files: number
  recent_errors: string[]
  log_types: Record<string, number>
}

export interface LogReadRequest {
  filename: string
  lines?: number
  level?: 'ERROR' | 'WARNING' | 'INFO' | 'DEBUG'
  keyword?: string
  start_time?: string
  end_time?: string
}

export interface LogExportRequest {
  filenames?: string[]
  level?: 'ERROR' | 'WARNING' | 'INFO' | 'DEBUG'
  start_time?: string
  end_time?: string
  format?: 'zip' | 'txt'
}

export const LogsApi = {
  /**
   * 获取日志文件列表
   */
  async listLogFiles(): Promise<LogFileInfo[]> {
    const res = await ApiClient.get<LogFileInfo[]>('/api/system/system-logs/files')
    return res.data
  },

  /**
   * 读取日志文件内容
   */
  async readLogFile(request: LogReadRequest): Promise<LogContentResponse> {
    const res = await ApiClient.post<LogContentResponse>('/api/system/system-logs/read', request)
    return res.data
  },

  /**
   * 导出日志文件
   */
  async exportLogs(request: LogExportRequest): Promise<Blob> {
    // 使用 fetch 直接请求 blob
    const url = import.meta.env.VITE_API_BASE_URL || ''
    const token = localStorage.getItem('auth-token')

    const response = await fetch(`${url}/api/system/system-logs/export`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { 'Authorization': `Bearer ${token}` } : {})
      },
      body: JSON.stringify(request)
    })

    if (!response.ok) {
      throw new Error(`导出失败: ${response.statusText}`)
    }

    return response.blob()
  },

  /**
   * 获取日志统计信息
   */
  async getStatistics(days: number = 7): Promise<LogStatistics> {
    const res = await ApiClient.get<LogStatistics>('/api/system/system-logs/statistics', { params: { days } })
    return res.data
  },

  /**
   * 删除日志文件
   */
  async deleteLogFile(filename: string): Promise<{ success: boolean; message: string }> {
    const res = await ApiClient.delete<{ success: boolean; message: string }>(`/api/system/system-logs/files/${filename}`)
    return res.data
  }
}

