<template>
  <section class="page dashboard-page">
    <header class="page-head">
      <div>
        <h2>跨模块数据链路仪表板</h2>
        <p class="page-desc">土壤污染详查五条业务链路的实时数据关联与进度追踪。</p>
      </div>
    </header>

    <p v-if="state === 'error'" role="alert">仪表板数据暂时无法读取。<button class="btn" @click="reload">重试</button></p>
    <p v-else-if="state === 'loading'" role="status">正在加载仪表板数据…</p>

    <template v-if="state === 'ready'">
      <!-- 全局概览卡片 -->
      <div class="stat-row">
        <article class="stat-card stat-accent">
          <span class="stat-label">详查地块</span>
          <strong class="stat-value">{{ dashboard.overall?.plot_count ?? 0 }}</strong>
        </article>
        <article class="stat-card stat-danger">
          <span class="stat-label">高风险地块</span>
          <strong class="stat-value">{{ dashboard.overall?.high_risk_total ?? 0 }}</strong>
        </article>
        <article class="stat-card stat-warn">
          <span class="stat-label">修复中工程</span>
          <strong class="stat-value">{{ dashboard.overall?.in_progress_total ?? 0 }}</strong>
        </article>
        <article class="stat-card stat-danger">
          <span class="stat-label">检测超标</span>
          <strong class="stat-value">{{ dashboard.overall?.abnormal_total ?? 0 }}</strong>
        </article>
        <article class="stat-card stat-info">
          <span class="stat-label">监测井位</span>
          <strong class="stat-value">{{ dashboard.overall?.wells_total ?? 0 }}</strong>
        </article>
        <article class="stat-card stat-warn">
          <span class="stat-label">地下水超标</span>
          <strong class="stat-value">{{ dashboard.overall?.gw_exceed_total ?? 0 }}</strong>
        </article>
      </div>

      <!-- 各业务链路 -->
      <div class="chain-grid">
        <!-- 详查链路 -->
        <section class="chain-card">
          <h3 class="chain-title survey">详查链路</h3>
          <p class="chain-desc">地块登记 → 采样布点 → 样品流转 → 检测结果 → 风险分级</p>
          <div class="chain-stats">
            <div class="chain-stat">
              <span class="chain-label">登记地块</span>
              <strong>{{ chain('survey_chain').total_plots }}</strong>
            </div>
            <div class="chain-stat">
              <span class="chain-label">布设点位</span>
              <strong>{{ chain('survey_chain').total_points }}</strong>
            </div>
            <div class="chain-stat">
              <span class="chain-label">流转样品</span>
              <strong>{{ chain('survey_chain').total_dispatches }}</strong>
            </div>
            <div class="chain-stat">
              <span class="chain-label">检测记录</span>
              <strong>{{ chain('survey_chain').total_detects }}</strong>
            </div>
            <div class="chain-stat danger">
              <span class="chain-label">超标检出</span>
              <strong>{{ chain('survey_chain').abnormal_detects }}</strong>
            </div>
            <div class="chain-stat danger">
              <span class="chain-label">高风险地块</span>
              <strong>{{ chain('survey_chain').high_risk_plots }}</strong>
            </div>
          </div>
        </section>

        <!-- 修复链路 -->
        <section class="chain-card">
          <h3 class="chain-title remedy">修复链路</h3>
          <p class="chain-desc">风险分级 → 修复方案 → 修复进展 → 效果评估</p>
          <div class="chain-stats">
            <div class="chain-stat">
              <span class="chain-label">修复方案</span>
              <strong>{{ chain('remedy_chain').total_plans }}</strong>
            </div>
            <div class="chain-stat warn">
              <span class="chain-label">实施中</span>
              <strong>{{ chain('remedy_chain').in_progress_plans }}</strong>
            </div>
            <div class="chain-stat">
              <span class="chain-label">工程进度</span>
              <strong>{{ chain('remedy_chain').total_progress }}</strong>
            </div>
            <div class="chain-stat">
              <span class="chain-label">评估记录</span>
              <strong>{{ chain('remedy_chain').total_assess }}</strong>
            </div>
            <div class="chain-stat success">
              <span class="chain-label">已达标</span>
              <strong>{{ chain('remedy_chain').compliant_assess }}</strong>
            </div>
            <div class="chain-stat danger">
              <span class="chain-label">未达标</span>
              <strong>{{ chain('remedy_chain').non_compliant_assess }}</strong>
            </div>
          </div>
        </section>

        <!-- 管控链路 -->
        <section class="chain-card">
          <h3 class="chain-title control">管控链路</h3>
          <p class="chain-desc">风险分级 → 管控措施 → 监测井 → 地下水检测</p>
          <div class="chain-stats">
            <div class="chain-stat">
              <span class="chain-label">管控措施</span>
              <strong>{{ chain('control_chain').total_controls }}</strong>
            </div>
            <div class="chain-stat warn">
              <span class="chain-label">管控中</span>
              <strong>{{ chain('control_chain').active_controls }}</strong>
            </div>
            <div class="chain-stat">
              <span class="chain-label">监测井数</span>
              <strong>{{ chain('control_chain').total_wells }}</strong>
            </div>
            <div class="chain-stat info">
              <span class="chain-label">运行中</span>
              <strong>{{ chain('control_chain').active_wells }}</strong>
            </div>
            <div class="chain-stat">
              <span class="chain-label">水样检测</span>
              <strong>{{ chain('control_chain').total_gw_tests }}</strong>
            </div>
            <div class="chain-stat danger">
              <span class="chain-label">超标井位</span>
              <strong>{{ chain('control_chain').exceed_gw_tests }}</strong>
            </div>
          </div>
        </section>

        <!-- 农用地链路 -->
        <section class="chain-card">
          <h3 class="chain-title agriculture">农用地安全链路</h3>
          <p class="chain-desc">农用地安全 → 检测结果 → 风险分级</p>
          <div class="chain-stats">
            <div class="chain-stat">
              <span class="chain-label">农用记录</span>
              <strong>{{ chain('agriculture_chain').total_agri_records }}</strong>
            </div>
            <div class="chain-stat warn">
              <span class="chain-label">安全利用中</span>
              <strong>{{ chain('agriculture_chain').safe_use_count }}</strong>
            </div>
            <div class="chain-stat success">
              <span class="chain-label">已调整</span>
              <strong>{{ chain('agriculture_chain').adjusted_count }}</strong>
            </div>
            <div class="chain-stat info">
              <span class="chain-label">关联地块</span>
              <strong>{{ chain('agriculture_chain').related_plots }}</strong>
            </div>
          </div>
        </section>

        <!-- 管理链路 -->
        <section class="chain-card chain-card-full">
          <h3 class="chain-title management">管理链路</h3>
          <p class="chain-desc">技术评审 | 企业监管 | 信息公开 | 数据汇总 | 发布归档联 | 质量控制 | 技术培训</p>
          <div class="chain-stats chain-stats-wide">
            <div class="chain-stat">
              <span class="chain-label">评审总数</span>
              <strong>{{ chain('management_chain').total_reviews }}</strong>
              <small>已通过 {{ chain('management_chain').approved_reviews }}</small>
            </div>
            <div class="chain-stat">
              <span class="chain-label">监督检查</span>
              <strong>{{ chain('management_chain').total_supervisions }}</strong>
              <small class="danger-text">违规 {{ chain('management_chain').violations }}</small>
            </div>
            <div class="chain-stat">
              <span class="chain-label">信息公开</span>
              <strong>{{ chain('management_chain').total_discloses }}</strong>
              <small>已公开 {{ chain('management_chain').published_discloses }}</small>
            </div>
            <div class="chain-stat">
              <span class="chain-label">数据报表</span>
              <strong>{{ chain('management_chain').total_summaries }}</strong>
            </div>
            <div class="chain-stat">
              <span class="chain-label">发布归档联</span>
              <strong>{{ chain('management_chain').total_dockets ?? 0 }}</strong>
              <small class="danger-text">回包中断 {{ chain('management_chain').interrupted_dockets ?? 0 }}</small>
            </div>
            <div class="chain-stat">
              <span class="chain-label">联上反馈</span>
              <strong>{{ chain('management_chain').docket_feedback_total ?? 0 }}</strong>
            </div>
            <div class="chain-stat">
              <span class="chain-label">质控记录</span>
              <strong>{{ chain('management_chain').total_qcs }}</strong>
              <small class="danger-text">不合格 {{ chain('management_chain').failed_qcs }}</small>
            </div>
            <div class="chain-stat">
              <span class="chain-label">培训记录</span>
              <strong>{{ chain('management_chain').total_trainings }}</strong>
              <small>通过 {{ chain('management_chain').passed_trainings }}</small>
            </div>
          </div>
        </section>
      </div>

      <!-- 跨模块地块链路查询 -->
      <section class="cross-query-section">
        <h3>跨模块链路查询</h3>
        <div class="query-form">
          <label class="query-label" for="plot-query">地块编号查询：</label>
          <input
            id="plot-query"
            v-model="queryPlotNumber"
            class="query-input"
            placeholder="输入地块编号，如 PLOT-001"
            @keyup.enter="queryPlot"
          />
          <button class="btn" @click="queryPlot" :disabled="querying">
            {{ querying ? '查询中…' : '查询详查链路' }}
          </button>
        </div>
        <div v-if="queryResult" class="query-result">
          <h4>地块「{{ queryResult.plot_number }}」详查链路</h4>
          <div v-if="queryResult.summary" class="result-summary">
            <span>登记地块: {{ queryResult.summary.total_plot }}</span>
            <span>采样点位: {{ queryResult.summary.total_samples }}</span>
            <span>检测记录: {{ queryResult.summary.total_detects }}</span>
            <span class="danger-text">高风险: {{ queryResult.summary.high_risk }}</span>
            <span>修复方案: {{ queryResult.summary.total_plans }}</span>
            <span>监测井: {{ queryResult.summary.total_wells }}</span>
          </div>
          <div class="result-chains">
            <details v-for="(items, chainName) in queryResult.chains" :key="chainName" :open="items && (items as any[]).length > 0">
              <summary>{{ chainNameMap[chainName as string] || chainName }}（{{ (items as any[]).length }}条）</summary>
              <ul v-if="(items as any[]).length">
                <li v-for="(item, idx) in (items as any[]).slice(0, 5)" :key="idx">
                  <pre class="item-json">{{ JSON.stringify(item, null, 2) }}</pre>
                </li>
              </ul>
              <p v-else class="empty-hint">该模块无关联数据</p>
            </details>
          </div>
        </div>
        <div v-if="queryError" class="query-error">{{ queryError }}</div>
      </section>
    </template>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref, computed } from 'vue'
import { fetchJson } from '@/api/client'

interface DashboardData {
  chains: Record<string, ChainData>
  overall: Record<string, number>
}

interface ChainData {
  name: string
  [key: string]: string | number
}

interface PlotQueryResult {
  plot_number: string
  chains: Record<string, Record<string, unknown>[]>
  summary: Record<string, number>
}

const chainNameMap: Record<string, string> = {
  plot_register: '地块登记',
  sample_point: '采样布点',
  sample_dispatch: '样品流转',
  detect_result: '检测结果',
  risk_grade: '风险分级',
  remedy_plan: '修复方案',
  remedy_progress: '修复进展',
  effect_assess: '效果评估',
  control_measure: '管控措施',
  monitor_well: '监测井管理',
  groundwater_test: '地下水检测',
  agriculture_safe: '农用地安全',
  tech_review: '技术评审',
  enterprise_super: '企业监管',
  public_disclose: '信息公开',
}

const state = ref<'loading' | 'ready' | 'error'>('loading')
const dashboard = ref<DashboardData>({ chains: {}, overall: {} })
const queryPlotNumber = ref('')
const querying = ref(false)
const queryResult = ref<PlotQueryResult | null>(null)
const queryError = ref('')

function chain(key: string): ChainData {
  return dashboard.value.chains[key] || ({} as ChainData)
}

async function reload() {
  state.value = 'loading'
  try {
    dashboard.value = await fetchJson<DashboardData>('/api/cross-link/dashboard')
    state.value = 'ready'
  } catch {
    state.value = 'error'
  }
}

async function queryPlot() {
  const val = queryPlotNumber.value.trim()
  if (!val) return
  querying.value = true
  queryError.value = ''
  queryResult.value = null
  try {
    queryResult.value = await fetchJson<PlotQueryResult>(`/api/cross-link/by-plot-number?plot_number=${encodeURIComponent(val)}`)
  } catch (e: unknown) {
    queryError.value = e instanceof Error ? e.message : '查询失败'
  } finally {
    querying.value = false
  }
}

onMounted(reload)
</script>

<style scoped>
.dashboard-page {
  max-width: 1280px;
  margin: 0 auto;
}

.stat-row {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 24px;
}

.stat-card {
  flex: 1;
  min-width: 140px;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 14px 16px;
  text-align: center;
}

.stat-card.stat-accent { border-left: 4px solid #6366f1; }
.stat-card.stat-danger { border-left: 4px solid #ef4444; }
.stat-card.stat-warn { border-left: 4px solid #f59e0b; }
.stat-card.stat-info { border-left: 4px solid #3b82f6; }

.stat-label { font-size: 13px; color: #6b7280; display: block; }
.stat-value { font-size: 28px; font-weight: 700; color: #111827; display: block; margin-top: 4px; }

.chain-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 20px;
  margin-bottom: 24px;
}

.chain-card {
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 10px;
  padding: 18px 20px;
}

.chain-card-full {
  grid-column: 1 / -1;
}

.chain-title {
  font-size: 16px;
  font-weight: 700;
  margin: 0 0 4px 0;
  padding-bottom: 8px;
  border-bottom: 2px solid #e5e7eb;
}

.chain-title.survey { border-color: #6366f1; color: #4338ca; }
.chain-title.remedy { border-color: #10b981; color: #059669; }
.chain-title.control { border-color: #f59e0b; color: #d97706; }
.chain-title.agriculture { border-color: #8b5cf6; color: #7c3aed; }
.chain-title.management { border-color: #06b6d4; color: #0891b2; }

.chain-desc {
  font-size: 12px;
  color: #9ca3af;
  margin: 0 0 12px 0;
}

.chain-stats {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.chain-stats-wide {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}

.chain-stat {
  flex: 1 1 calc(33.33% - 10px);
  min-width: 90px;
  text-align: center;
  padding: 8px 6px;
  background: #f9fafb;
  border-radius: 6px;
}

.chain-stat.danger { background: #fef2f2; }
.chain-stat.danger strong { color: #dc2626; }
.chain-stat.warn { background: #fffbeb; }
.chain-stat.warn strong { color: #d97706; }
.chain-stat.success { background: #f0fdf4; }
.chain-stat.success strong { color: #16a34a; }
.chain-stat.info { background: #eff6ff; }
.chain-stat.info strong { color: #2563eb; }

.chain-label {
  font-size: 12px;
  color: #6b7280;
  display: block;
  margin-bottom: 2px;
}

.chain-stat strong {
  font-size: 20px;
  font-weight: 700;
  color: #111827;
}

.chain-stat small {
  display: block;
  font-size: 11px;
  color: #9ca3af;
  margin-top: 2px;
}

.danger-text { color: #dc2626 !important; }

.cross-query-section {
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 10px;
  padding: 20px;
  margin-bottom: 24px;
}

.cross-query-section h3 {
  margin: 0 0 12px 0;
  font-size: 15px;
}

.query-form {
  display: flex;
  gap: 10px;
  align-items: center;
  margin-bottom: 16px;
}

.query-label { font-size: 14px; color: #374151; white-space: nowrap; }

.query-input {
  flex: 1;
  padding: 8px 12px;
  border: 1px solid #d1d5db;
  border-radius: 6px;
  font-size: 14px;
  max-width: 320px;
}

.btn {
  padding: 8px 16px;
  background: #6366f1;
  color: #fff;
  border: none;
  border-radius: 6px;
  font-size: 14px;
  cursor: pointer;
}
.btn:hover { background: #4f46e5; }
.btn:disabled { opacity: .6; cursor: not-allowed; }

.query-result {
  background: #f9fafb;
  border-radius: 8px;
  padding: 16px;
}

.query-result h4 { margin: 0 0 10px 0; font-size: 14px; }

.result-summary {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
  padding: 10px;
  background: #fff;
  border-radius: 6px;
  font-size: 13px;
  margin-bottom: 12px;
}

.result-chains details {
  margin-bottom: 8px;
  background: #fff;
  border-radius: 6px;
  padding: 8px 12px;
}

.result-chains summary {
  cursor: pointer;
  font-size: 13px;
  font-weight: 600;
  color: #374151;
}

.result-chains ul {
  list-style: none;
  padding: 0;
  margin: 8px 0 0 0;
}

.result-chains li {
  margin-bottom: 4px;
}

.item-json {
  font-size: 11px;
  background: #1f2937;
  color: #e5e7eb;
  padding: 8px;
  border-radius: 4px;
  overflow-x: auto;
  margin: 0;
}

.empty-hint { font-size: 13px; color: #9ca3af; margin: 4px 0 0 0; }
.query-error { color: #dc2626; font-size: 13px; margin-top: 8px; }
</style>