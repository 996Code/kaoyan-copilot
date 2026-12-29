<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { NButton, NInput, NSelect, NSpin, NModal } from 'naive-ui'
import { api } from '../api'
import { renderRich } from '../markdown'
import { subjectLabel, subjectsForTrack } from '../track.js'
import { watchTrack } from '../composables/useTrack'

// 考点掌握：列出全部考点 + 正确率 + 待巩固错题；点考点跳错题本深链筛选
const props = defineProps({ embedded: { type: Boolean, default: false } })

const subjects = ref([]) // 当前考试类别下的科目
const subject = ref('')
const stats = ref([])
const loading = ref(true)
const loadingMore = ref(false)
const loadError = ref('')

/* 列表规模控制（公考行测有 12057 个考点，全量渲染 = 8 万个 DOM 节点）：
   后端分页取一页（默认 30 条），前端「加载更多」续页；
   「只看练过的」默认开着 —— 学生关心的是自己练过/错了的考点，不是全库目录。 */
const PAGE = 30
const mode = ref('active')      // active=练过的 / all=全部
const moduleFilter = ref('')    // 模块过滤（行测 7 个模块 / 高项 24 章）
const keyword = ref('')
const total = ref(0)
const activeTotal = ref(0)
const allTotal = ref(0)
// 科目级计数（后端另算，不受模块/搜索影响）：
// 开关上的「练过的 N / 全部 M」用这两个 —— 否则一切换模块，数字就跟着变，
// 用户会以为「练过的」被清空了。
const subjectActiveTotal = ref(0)
const subjectAllTotal = ref(0)
// 全范围汇总（后端算，不能按当前页 30 条算 —— 分页后「总正确率」会失真）
const agg = ref({ attempted: 0, correct: 0, accuracy: null, wrong_open: 0 })
const modules = ref([])
const hasMore = computed(() => stats.value.length < total.value)

const subjectName = (c) => subjectLabel(c)
// 考点内容弹层：点考点先看讲解（LLM 离线预生成），再决定去错题
const kpView = ref(null)
function openKp(k) {
  kpView.value = k
}
// 考点路径「A>B」展示成「A › B」，长名靠 title 看全
const prettyKp = (name) => String(name || '').replace(/>/g, ' › ')

// 有作答的考点按正确率升序（薄弱在前），未作答的排后面灰显
const ordered = computed(() => {
  const studied = stats.value.filter((k) => k.attempted > 0)
  const fresh = stats.value.filter((k) => !k.attempted)
  studied.sort((a, b) => (a.accuracy ?? 1) - (b.accuracy ?? 1))
  return [...studied, ...fresh]
})
const summary = computed(() => ({
  attempted: agg.value.attempted,
  accuracy: agg.value.accuracy == null ? null : Math.round(agg.value.accuracy * 100),
  wrongOpen: agg.value.wrong_open,
}))

// 汇总「已练 N / M」的口径 = 当前筛选范围（不是科目级），
// 所以要标清楚范围：切了模块还写「考点已练」，用户会以为数字被清空了。
const scopeLabel = computed(() => {
  if (moduleFilter.value) {
    const m = modules.value.find((x) => x.code === moduleFilter.value)
    return m ? `${m.name}已练` : '本模块已练'
  }
  if (keyword.value.trim()) return '本筛选已练'
  return '考点已练'
})

const pct = (k) => (k.accuracy == null ? null : Math.round(k.accuracy * 100))
const barClass = (k) => (k.accuracy == null ? '' : k.accuracy < 0.5 ? 'bad' : k.accuracy < 0.8 ? 'mid' : 'ok')

/** 模块切换项：全部 + 该科目下有考点的模块（行测 7 个、高项 24 个章）。
 *  模块多于 6 个时不在行内铺开，改用下拉 —— 否则移动端要占三四行。 */
const moduleOptions = computed(() => {
  const opts = [{ label: `全部模块（${subjectAllTotal.value}）`, value: '' }]
  for (const m of modules.value) opts.push({ label: `${m.name}（${m.count}）`, value: m.code })
  return opts
})
const manyModules = computed(() => modules.value.length > 6)
/** 请求版本号：旧响应后到时丢弃（切科目/模块很快时会出现） */
let loadVersion = 0

async function load(reset = true) {
  if (!subject.value) return
  if (reset) {
    loading.value = true
    stats.value = []
  } else {
    loadingMore.value = true
  }
  loadError.value = ''
  // 请求版本号：快速切科目/模块时旧响应可能后到 → 覆盖新列表
  const myVersion = ++loadVersion
  try {
    const qp = new URLSearchParams({
      subject: subject.value,
      mode: mode.value,
      limit: String(PAGE),
      offset: String(reset ? 0 : stats.value.length),
    })
    if (moduleFilter.value) qp.set('module', moduleFilter.value)
    if (keyword.value.trim()) qp.set('q', keyword.value.trim())
    const data = await api(`/api/kp/stats?${qp}`)
    if (myVersion !== loadVersion) return // 已有更新的请求 → 丢弃这次响应
    const items = data.items || []
    stats.value = reset ? items : [...stats.value, ...items]
    total.value = data.total ?? items.length
    activeTotal.value = data.active_total ?? 0
    allTotal.value = data.all_total ?? items.length
    // 科目级计数优先用后端给的；老接口没这两个字段时退回当前范围的计数
    subjectActiveTotal.value = data.subject_active_total ?? activeTotal.value
    subjectAllTotal.value = data.subject_all_total ?? allTotal.value
    agg.value = {
      attempted: data.attempted ?? 0,
      correct: data.correct ?? 0,
      accuracy: data.accuracy ?? null,
      wrong_open: data.wrong_open ?? 0,
    }
    modules.value = data.modules || []
  } catch (e) {
    if (e.status !== 401) {
      loadError.value = e.message
      if (reset) stats.value = []
    }
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

async function init() {
  subjects.value = subjectsForTrack(await api('/api/subjects'))
  if (!subject.value || !subjects.value.some((s) => s.code === subject.value)) {
    subject.value = subjects.value[0]?.code || ''
  } else {
    load()
  }
}
async function loadMore() {
  if (loadingMore.value || !hasMore.value) return
  await load(false)
}

// 切换筛选条件 → 重置到第一页
watch([subject, mode, moduleFilter], () => {
  load()
})
// 搜索：输入停顿后再查（12057 条全表模糊匹配，不能每敲一个字就跑一次）
let searchTimer = null
watch(keyword, () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => load(), 350)
})
// 组件卸载：清掉未触发的防抖定时器（否则离开页面后还会打一次请求并写已卸载组件的 ref）
onUnmounted(() => {
  if (searchTimer) clearTimeout(searchTimer)
})
onMounted(init)
// 切换考试体系 → 考点科目与统计重载
watchTrack(() => {
  mode.value = 'active'
  moduleFilter.value = ''
  keyword.value = ''
  init()
})
</script>

<template>
  <div :class="embedded ? '' : 'page'">
    <div v-if="subjects.length > 1" class="subj-bar" role="group" aria-label="考点科目">
      <n-button v-for="c in subjects" :key="c.code" size="small"
        :aria-pressed="subject === c.code" :type="subject === c.code ? 'primary' : 'default'" @click="subject = c.code">
        {{ subjectName(c.code) }}
      </n-button>
    </div>

    <!-- 筛选：只看练过的 / 全部 · 模块（多个时下拉） · 搜索 -->
    <div class="kp-filters">
      <div class="seg" role="group" aria-label="考点范围">
        <n-button size="small" :aria-pressed="mode === 'active'" :type="mode === 'active' ? 'primary' : 'default'"
          @click="mode = 'active'">练过的 {{ subjectActiveTotal }}</n-button>
        <n-button size="small" :aria-pressed="mode === 'all'" :type="mode === 'all' ? 'primary' : 'default'"
          @click="mode = 'all'">全部 {{ subjectAllTotal }}</n-button>
      </div>
      <n-select v-if="manyModules" v-model:value="moduleFilter" class="mod-select"
        aria-label="考点模块" :input-props="{ 'aria-label': '考点模块' }" :options="moduleOptions" />
      <n-input v-model:value="keyword" class="kp-search" size="small" clearable
        aria-label="搜索考点" placeholder="搜考点名" />
    </div>

    <!-- 汇总 -->
    <div class="kp-sum panel" v-if="!loading && (total || stats.length)">
      <div class="sum-item">
        <b>{{ activeTotal }}<span class="muted sum-of"> / {{ allTotal }}</span></b>
        <span class="muted">{{ scopeLabel }}</span>
      </div>
      <div class="sum-item"><b :class="summary.accuracy != null && summary.accuracy < 60 ? 'bad' : ''">{{ summary.accuracy == null ? '—' : summary.accuracy + '%' }}</b><span class="muted">总正确率</span></div>
      <div class="sum-item"><b :class="summary.wrongOpen ? 'bad' : ''">{{ summary.wrongOpen }}</b><span class="muted">待巩固错题</span></div>
    </div>

    <div v-if="loading" style="display:flex;justify-content:center;padding:60px 0"><n-spin size="large" /></div>
    <div v-else-if="loadError" class="error-state" role="alert">{{ loadError }} <n-button @click="load()">重试加载</n-button></div>

    <div v-else-if="ordered.length" class="kp-list">
      <button v-for="k in ordered" :key="k.name" type="button" class="kp-item panel"
        :class="{ fresh: !k.attempted }"
        :aria-label="`${k.name}，${k.attempted ? `正确率 ${pct(k)}%` : '未作答'}，点击查看考点讲解`"
        @click="openKp(k)">
        <span class="ki-name" :title="k.name">{{ prettyKp(k.name) }}</span>
        <span class="ki-bar"><span class="ki-fill" :class="barClass(k)" :style="{ width: k.attempted ? Math.max(4, pct(k)) + '%' : '0%' }"></span></span>
        <span class="ki-val" :class="{ bad: k.accuracy != null && k.accuracy < 0.5 }">
          {{ k.attempted ? pct(k) + '%' : '未作答' }}
        </span>
        <span class="ki-meta muted">{{ k.attempted }} 题<template v-if="k.wrong_open"> · 待巩固 {{ k.wrong_open }}</template></span>
        <span v-if="k.wrong_open" class="ki-go">错题 ›</span>
        <span v-else class="ki-go muted" style="visibility:hidden" aria-hidden="true">错题 ›</span>
      </button>
    </div>

    <p v-else class="muted" style="text-align:center; padding:48px 0">
      {{ mode === 'active' ? '这个范围里还没有作答过的考点——先做几题，这里就有数据了' : '没有匹配的考点' }}
    </p>

    <!-- 分页续载（考点多的科目不能一次全渲染） -->
    <div v-if="hasMore" class="kp-more">
      <n-button size="small" :loading="loadingMore" @click="loadMore">
        加载更多（已显示 {{ stats.length }} / {{ total }}）
      </n-button>
    </div>

    <p class="muted kp-hint" style="font-size:12px; text-align:center; margin:10px 0 0">
      正确率来自 AI 模拟卷与专项练习的作答 · 点考点看讲解与该考点的待巩固错题
    </p>

    <!-- 考点讲解弹层 -->
    <n-modal :show="!!kpView" preset="card" class="modal-w-lg modal-scroll"
      :title="kpView ? prettyKp(kpView.name) : ''" @update:show="(v) => { if (!v) kpView = null }">
      <div v-if="kpView" class="kp-view">
        <div v-if="kpView.desc" class="rich" v-html="renderRich(kpView.desc)"></div>
        <div v-else class="muted" style="padding:8px 0">
          考点内容生成中，稍后回来看——先去刷这个考点的错题吧。
        </div>
      </div>
      <template #footer>
        <div class="modal-actions">
          <n-button size="small" @click="kpView = null">关闭</n-button>
          <n-button size="small" type="primary" @click="$router.push({ path: '/wrongbook', query: { subject, kp: kpView.name } }); kpView = null">
            错题{{ kpView && kpView.wrong_open ? `（${kpView.wrong_open}）` : '' }} ›
          </n-button>
        </div>
      </template>
    </n-modal>
  </div>
</template>

<style scoped>
/* 科目切换条：flex 自适应，科目数随考试域而变（软考 5 / 会计 5 / 考研 2），
   固定两列会在末行留一个孤零零的按钮，看上去像少了一科。 */
.subj-bar { display: flex; flex-wrap: wrap; gap: 4px; padding: 4px; border-radius: 8px; background: var(--line-soft); margin: 12px 0; max-width: 460px; }
.subj-bar .n-button { min-height: 36px; flex: 0 1 auto; }
/* 筛选行：范围切换 + 模块 + 搜索，一行流式 */
.kp-filters { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 0 0 10px; }
.seg { display: flex; gap: 4px; padding: 3px; border-radius: 8px; background: var(--line-soft); flex: none; }
.seg .n-button { min-height: 32px; font-size: 12.5px; padding: 0 10px; }
.mod-select { width: 168px; flex: none; }
.mod-select :deep(.n-base-selection) { min-height: 32px; }
.kp-search { width: 140px; flex: none; }
.kp-search :deep(.n-input) { min-height: 32px; }
.kp-sum { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; padding: 12px; border-radius: var(--r-card); margin-bottom: 10px; text-align: center; }
.sum-item b { display: block; font-size: 20px; font-variant-numeric: tabular-nums; }
.sum-item span { font-size: 12px; }
.sum-of { font-size: 13px; font-weight: 400; }
.kp-list { display: grid; gap: 8px; }
.kp-item { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(60px, 1fr) minmax(52px, auto) minmax(96px, auto) auto; gap: 10px; align-items: center; padding: 10px 12px; border-radius: 8px; cursor: pointer; text-align: left; font-size: 13px; min-height: 44px; }
.kp-item:hover { border-color: var(--blue); }
.kp-item.fresh { opacity: .55; }
/* grid 里 flex 无效，但 min-width 会硬撑列宽——之前写死 200px 会把列顶出
   容器、压到右边「N 题 · 待巩固 M」上。改为 0，交给 fr 列分配。 */
.ki-name { font-weight: 600; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ki-bar { height: 8px; border-radius: 99px; background: var(--line-soft); overflow: hidden; }
.ki-fill { display: block; height: 100%; border-radius: 99px; }
.ki-fill.bad { background: var(--bad); } .ki-fill.mid { background: var(--warn-ink); } .ki-fill.ok { background: var(--ok); }
.ki-val { text-align: right; font-variant-numeric: tabular-nums; }
.ki-val.bad { color: var(--bad); font-weight: 700; }
.ki-meta { font-size: 12px; text-align: right; white-space: nowrap; }
.ki-go { color: var(--blue); font-size: 13px; white-space: nowrap; }
.kp-more { display: flex; justify-content: center; margin-top: 12px; }
.kp-more .n-button { min-height: 40px; }
.error-state { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin: 14px 0; }
@media (max-width: 768px) {
  .subj-bar { max-width: none; margin-top: 0; }
  /* 手机端两行：上 = 考点名（左，截断）+ 正确率（右），下 = 进度条 + 题数/待巩固。
     之前 meta 独占 52px 窄列，文字比列宽长，直接压到右边的正确率上。 */
  .kp-item { grid-template-columns: minmax(0, 1fr) auto; row-gap: 8px; }
  .ki-name { grid-column: 1; grid-row: 1; }
  .ki-val { grid-column: 2; grid-row: 1; padding-left: 10px; }
  .ki-bar { grid-column: 1; grid-row: 2; align-self: center; }
  .ki-meta { grid-column: 2; grid-row: 2; align-self: center; }
  .ki-go { display: none; }
  /* 筛选行在手机上分两行：范围切换一行，模块 + 搜索一行 */
  .kp-filters { gap: 6px; }
  .seg { flex: 1; }
  .seg .n-button { flex: 1 1 0; min-width: 0; }
  .mod-select { width: 132px; }
  .kp-search { flex: 1; width: auto; min-width: 100px; }
}
</style>
