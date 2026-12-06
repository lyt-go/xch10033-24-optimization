<template>
  <section class="page" data-module="publish_docket">
    <header class="page-head">
      <div>
        <h2>发布归档联</h2>
        <p class="page-desc">
          经办人确认当期公开发布时凭联冻结报表快照与地块面积；同季度修订版另立版本，
          回执重试幂等，外部反馈按原发布记录受理，失败侧按原联逐项恢复。
        </p>
      </div>
    </header>

    <div class="stat-row">
      <article class="stat-card">
        <span class="stat-label">发布归档联总数</span>
        <strong class="stat-value">{{ dockets.length }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">回包中断待恢复</span>
        <strong class="stat-value" data-testid="stat-interrupted">{{ interruptedCount }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">双端已归档</span>
        <strong class="stat-value">{{ archivedCount }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">已受理外部反馈</span>
        <strong class="stat-value">{{ feedbackCount }}</strong>
      </article>
    </div>

    <form class="filter-bar" @submit.prevent="reload">
      <label class="filter-item">
        <span>所属季度</span>
        <input v-model="filters.quarter" data-testid="filter-quarter" placeholder="如 2026年Q3" />
      </label>
      <label class="filter-item">
        <span>所属地域</span>
        <input v-model="filters.region" data-testid="filter-region" placeholder="如 江城市全境" />
      </label>
      <label class="filter-item">
        <span>联状态</span>
        <select v-model="filters.status" data-testid="filter-status">
          <option value="">全部</option>
          <option v-for="s in statuses" :key="s" :value="s">{{ s }}</option>
        </select>
      </label>
      <button class="btn" data-testid="docket-query" type="submit">查询</button>
      <button class="btn ghost" type="button" @click="resetFilters">重置条件</button>
    </form>

    <p v-if="errorMessage" class="error-text" data-testid="docket-error">{{ errorMessage }}</p>

    <div class="table-scroll">
      <table class="data-table">
        <thead>
          <tr>
            <th v-for="column in columns" :key="column">{{ column }}</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in dockets" :key="String(row.id)" :data-status="row.联状态"
              :data-testid="`docket-row-${row.id}`">
            <td v-for="column in columns" :key="column">{{ row[column] || '—' }}</td>
            <td class="row-actions">
              <button class="link" type="button" :data-testid="`open-${row.id}`" @click="openDetail(row)">
                查联/快照
              </button>
              <button v-if="row.发布侧状态 === '回包中断'" class="link" type="button"
                      :data-testid="`retry-${row.id}`" @click="onRetry(row)">
                送达重试
              </button>
              <button v-if="row.发布侧状态 === '回包中断' || row.归档侧状态 === '待办理'"
                      class="link" type="button" @click="openRecover(row)">
                逐项恢复
              </button>
              <button class="link" type="button" @click="openFeedback(row)">受理反馈</button>
            </td>
          </tr>
          <tr v-if="!dockets.length">
            <td :colspan="columns.length + 1" class="empty-state">暂无发布归档联</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 联详情：冻结快照、送达记录、反馈、恢复记录 -->
    <div v-if="detail" class="modal-backdrop" data-testid="docket-detail">
      <div class="modal modal-wide">
        <h3>{{ detail.联编号 }}（{{ detail.所属季度 }} / {{ detail.所属地域 }} / {{ detail.版本号 }}）</h3>
        <p class="page-desc">
          发布侧：<strong>{{ detail.发布侧状态 }}</strong> ｜
          归档侧：<strong>{{ detail.归档侧状态 }}</strong> ｜
          联状态：<strong>{{ detail.联状态 }}</strong> ｜
          回执键：{{ detail.送达回执键 || '—' }}
        </p>
        <p>发布摘要：{{ detail.发布摘要 || '—' }}<br />下载范围：{{ detail.下载范围 || '—' }}</p>

        <h4>发布时冻结的报表快照（复查旧发布读不到新报表的新地块）</h4>
        <table class="data-table">
          <thead>
            <tr><th>地块编号</th><th>地块位置</th><th>地块类型</th><th>地块面积（发布时）</th></tr>
          </thead>
          <tbody>
            <tr v-for="plot in detail.报表快照.地块明细" :key="plot.地块编号">
              <td>{{ plot.地块编号 }}</td>
              <td>{{ plot.地块位置 }}</td>
              <td>{{ plot.地块类型 }}</td>
              <td data-testid="snapshot-area">{{ plot.地块面积 }}</td>
            </tr>
          </tbody>
        </table>
        <p class="page-desc">
          快照报表：#{{ detail.报表快照.报表编号 }}，详查地块 {{ detail.报表快照.详查地块 }}，
          超标地块 {{ detail.报表快照.超标地块 }}，指纹 {{ detail.快照指纹 }}
        </p>

        <h4>送达记录（重试不新开公开事项）</h4>
        <ul class="record-list">
          <li v-for="(item, idx) in detail.送达记录" :key="idx">
            {{ item.时间 }}｜{{ item.结果 }}｜{{ item.回执键 }}
            <span v-if="item.重试人">（重试人：{{ item.重试人 }}）</span>
          </li>
        </ul>

        <h4>外部反馈（按原发布记录与原面积受理）</h4>
        <ul class="record-list" v-if="detail.反馈记录.length">
          <li v-for="fb in detail.反馈记录" :key="fb.反馈编号" :data-testid="`fb-${fb.反馈编号}`">
            {{ fb.反馈编号 }}｜{{ fb.受理时间 }}｜{{ fb.来源 }}｜{{ fb.内容 }}
            <br /><small>绑定 {{ fb.绑定版本号 }}，PLOT-004 当时面积：
              {{ (fb.针对面积快照.find((p) => p.地块编号 === 'PLOT-004') || {}).地块面积 || '—' }}</small>
          </li>
        </ul>
        <p v-else class="page-desc">暂无反馈</p>

        <h4 v-if="detail.恢复记录 && detail.恢复记录.length">恢复记录</h4>
        <ul class="record-list" v-if="detail.恢复记录 && detail.恢复记录.length">
          <li v-for="(item, idx) in detail.恢复记录" :key="idx">
            {{ item.时间 }}｜{{ item.侧别 }}｜{{ item.操作人 }}｜确认 {{ item.确认材料.length }} 项材料
          </li>
        </ul>

        <div class="page-actions">
          <button class="btn" type="button" @click="detail = null">关闭</button>
        </div>
      </div>
    </div>

    <!-- 受理反馈 -->
    <div v-if="feedbackForm.open" class="modal-backdrop">
      <form class="modal" @submit.prevent="submitFeedback">
        <h3>受理外部反馈 · {{ feedbackForm.docket?.联编号 }}</h3>
        <p class="page-desc">反馈将绑定该联的原发布快照，发布/归档一侧未完成时不能改挂其他版本。</p>
        <label class="create-field"><span>反馈来源</span>
          <input v-model="feedbackForm.source" placeholder="如 市政府网站公众留言" /></label>
        <label class="create-field"><span>反馈内容</span>
          <input v-model="feedbackForm.content" data-testid="feedback-content" required /></label>
        <label class="create-field"><span>受理人</span>
          <input v-model="feedbackForm.handler" /></label>
        <div class="page-actions">
          <button class="btn" type="button" @click="feedbackForm.open = false">取消</button>
          <button class="btn primary" data-testid="feedback-submit" type="submit">确认受理</button>
        </div>
      </form>
    </div>

    <!-- 逐项恢复 -->
    <div v-if="recoverForm.open" class="modal-backdrop">
      <form class="modal" @submit.prevent="submitRecover">
        <h3>按原联逐项恢复 · {{ recoverForm.docket?.联编号 }}</h3>
        <p class="page-desc">勾选已实际对外发送的材料，系统逐项核对原联送达记录后才推进状态。</p>
        <label v-for="material in recoverForm.materials" :key="material" class="create-field check-field">
          <input type="checkbox" :value="material" v-model="recoverForm.confirmed" />
          <span>{{ material }}</span>
        </label>
        <label class="create-field"><span>恢复侧别</span>
          <select v-model="recoverForm.side" data-testid="recover-side">
            <option value="发布侧">发布侧</option>
            <option value="归档侧">归档侧</option>
          </select>
        </label>
        <label class="create-field"><span>操作人</span>
          <input v-model="recoverForm.operator" /></label>
        <div class="page-actions">
          <button class="btn" type="button" @click="recoverForm.open = false">取消</button>
          <button class="btn primary" data-testid="recover-submit" type="submit">逐项确认并恢复</button>
        </div>
      </form>
    </div>

    <footer class="page-foot">
      <span>共 {{ dockets.length }} 张发布归档联</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import {
  acceptFeedback,
  getDocket,
  listDockets,
  recoverSide,
  retryCallback,
  type PublishDocket,
} from '@/api/docket-service'
import { moduleMeta } from '@/data/modules'

const meta = moduleMeta('publish_docket')
const columns = meta.fields
const statuses = meta.statuses

const dockets = ref<PublishDocket[]>([])
const detail = ref<PublishDocket | null>(null)
const errorMessage = ref('')
const filters = reactive({ quarter: '', region: '', status: '' })

const interruptedCount = computed(
  () => dockets.value.filter((d) => d.联状态 === '回包中断').length,
)
const archivedCount = computed(
  () => dockets.value.filter((d) => d.联状态 === '双端已归档').length,
)
const feedbackCount = computed(
  () => dockets.value.reduce((sum, d) => sum + d.反馈记录.length, 0),
)

const feedbackForm = reactive({
  open: false,
  docket: null as PublishDocket | null,
  source: '',
  content: '',
  handler: '',
})

const recoverForm = reactive({
  open: false,
  docket: null as PublishDocket | null,
  side: '发布侧',
  materials: [] as string[],
  confirmed: [] as string[],
  operator: '',
})

function resetFilters() {
  filters.quarter = ''
  filters.region = ''
  filters.status = ''
  void reload()
}

async function reload() {
  errorMessage.value = ''
  try {
    const result = await listDockets({
      quarter: filters.quarter || undefined,
      region: filters.region || undefined,
      status: filters.status || undefined,
    })
    dockets.value = result.items
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '发布归档联读取失败'
  }
}

async function openDetail(row: PublishDocket) {
  try {
    detail.value = await getDocket(row.id)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '联详情读取失败'
  }
}

async function onRetry(row: PublishDocket) {
  errorMessage.value = ''
  try {
    const result = await retryCallback(row.送达回执键, '当前经办人')
    errorMessage.value = result.message
    await reload()
    if (detail.value?.id === row.id) detail.value = await getDocket(row.id)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '送达重试失败'
  }
}

function openFeedback(row: PublishDocket) {
  feedbackForm.open = true
  feedbackForm.docket = row
  feedbackForm.source = ''
  feedbackForm.content = ''
  feedbackForm.handler = ''
}

async function submitFeedback() {
  if (!feedbackForm.docket) return
  errorMessage.value = ''
  try {
    const result = await acceptFeedback({
      docket_id: feedbackForm.docket.id,
      source: feedbackForm.source,
      content: feedbackForm.content,
      handler: feedbackForm.handler,
    })
    errorMessage.value = result.message
    feedbackForm.open = false
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '反馈受理失败'
  }
}

function openRecover(row: PublishDocket) {
  const materials = row.送达记录.flatMap((item) => item.材料)
  recoverForm.open = true
  recoverForm.docket = row
  recoverForm.side = row.发布侧状态 === '回包中断' ? '发布侧' : '归档侧'
  recoverForm.materials = materials
  recoverForm.confirmed = []
  recoverForm.operator = ''
}

async function submitRecover() {
  if (!recoverForm.docket) return
  errorMessage.value = ''
  try {
    const result = await recoverSide({
      docket_id: recoverForm.docket.id,
      side: recoverForm.side,
      confirmed_materials: recoverForm.confirmed,
      operator: recoverForm.operator,
    })
    errorMessage.value = result.message
    recoverForm.open = false
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '恢复失败'
  }
}

onMounted(reload)
</script>

<style scoped>
.modal-wide { width: min(880px, 100%); }
.record-list { margin: 6px 0 12px; padding-left: 18px; font-size: 13px; line-height: 1.7; }
.check-field { display: flex; align-items: center; gap: 8px; }
.check-field input { width: auto; }
select { border: 1px solid var(--border); border-radius: 6px; padding: 8px; }
</style>
