/** 发布归档联接口：发布、回包重试、归档、外部反馈、失败恢复、报表修订。 */
import { request } from './client'

export type DocketPlot = {
  地块编号: string
  地块位置: string
  地块类型: string
  地块面积: string
}

export type DocketFeedback = {
  反馈编号: string
  来源: string
  内容: string
  受理人: string
  受理时间: string
  绑定联ID: number
  绑定版本号: string
  绑定快照指纹: string
  针对面积快照: DocketPlot[]
  改挂记录?: { 时间: string; 由联: number; 改挂至联: number; 操作人: string }[]
}

export type PublishDocket = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  [field: string]: unknown
  联编号: string
  所属季度: string
  所属地域: string
  版本号: string
  公开档案ID: number | null
  公开事项: string
  汇总报表ID: number
  发布摘要: string
  下载范围: string
  报表快照: {
    报表编号: number
    汇总范围: string
    时间周期: string
    详查地块: string
    超标地块: string
    修复进度: string
    版本号: string
    快照时间: string
    地块明细: DocketPlot[]
  }
  快照指纹: string
  发布侧状态: string
  归档侧状态: string
  联状态: string
  送达回执键: string
  送达记录: { 回执键: string; 时间: string; 结果: string; 材料: string[]; 重试人?: string }[]
  反馈记录: DocketFeedback[]
  恢复记录?: { 侧别: string; 时间: string; 操作人: string; 确认材料: string[] }[]
  发布人: string
  发布日期: string
  归档日期: string
  备注说明: string
}

export type DocketListResult = { items: PublishDocket[]; total: number }

async function post<T>(path: string, body: Record<string, unknown>): Promise<T> {
  const response = await request(path, { method: 'POST', body: JSON.stringify(body) })
  if (!response.ok) {
    const detail = (await response.json().catch(() => ({}))) as { detail?: string }
    throw new Error(detail.detail ?? `接口返回 ${response.status}`)
  }
  return (await response.json()) as T
}

export async function listDockets(filters: {
  quarter?: string
  region?: string
  status?: string
} = {}): Promise<DocketListResult> {
  const query = new URLSearchParams()
  if (filters.quarter) query.set('quarter', filters.quarter)
  if (filters.region) query.set('region', filters.region)
  if (filters.status) query.set('status', filters.status)
  const suffix = query.toString()
  const response = await request(`/api/publish-docket${suffix ? `?${suffix}` : ''}`)
  if (!response.ok) throw new Error('发布归档联读取失败')
  return (await response.json()) as DocketListResult
}

export async function getDocket(id: number): Promise<PublishDocket> {
  const response = await request(`/api/publish-docket/${id}`)
  if (!response.ok) throw new Error('发布归档联读取失败')
  return (await response.json()) as PublishDocket
}

export type DocketActionResult = { ok: boolean; message: string; entry: PublishDocket }

export function publishDocket(body: {
  disclose_id?: number | null
  report_id: number
  quarter: string
  region: string
  summary_text?: string
  download_scope?: string
  receipt_key: string
  operator?: string
  simulate_lost_callback?: boolean
}): Promise<DocketActionResult> {
  return post('/api/publish-docket/publish', body)
}

export function retryCallback(receipt_key: string, operator = ''): Promise<DocketActionResult> {
  return post('/api/publish-docket/callback', { receipt_key, operator })
}

export function archiveDocket(body: {
  report_id: number
  quarter: string
  region: string
  version: string
  operator?: string
}): Promise<DocketActionResult> {
  return post('/api/publish-docket/archive', body)
}

export function acceptFeedback(body: {
  docket_id: number
  source?: string
  content: string
  handler?: string
}): Promise<DocketActionResult> {
  return post('/api/publish-docket/feedback', body)
}

export function reattachFeedback(body: {
  feedback_code: string
  target_docket_id: number
  handler?: string
}): Promise<DocketActionResult> {
  return post('/api/publish-docket/feedback/reattach', body)
}

export function recoverSide(body: {
  docket_id: number
  side: string
  confirmed_materials: string[]
  operator?: string
}): Promise<DocketActionResult> {
  return post('/api/publish-docket/recover', body)
}

export function reviseReport(body: {
  source_report_id: number
  changes: Record<string, string>
  editor?: string
}): Promise<DocketActionResult> {
  return post('/api/publish-docket/revise-report', body)
}
