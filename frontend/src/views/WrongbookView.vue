<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  NButton, NCard, NEmpty, NSelect, NSpin, NTag, useMessage,
} from 'naive-ui'
import { api } from '../api'
import { recall, remember } from '../memory'
import { subjectsForTrack } from '../track.js'
import { watchTrack } from '../composables/useTrack'
import { renderRich } from '../markdown'
import QuestionItem from '../components/QuestionItem.vue'
import GroupMaterial from '../components/GroupMaterial.vue'
import AiPanel from '../components/AiPanel.vue'
import { isMatFlowGroup, isChoiceReadingGroup } from '../matflow'
import { useRoute } from 'vue-router'

const message = useMessage()
const route = useRoute()

// 科目清单按当前考试类别动态取（loadSubjects 拉取）； saved 默认值域校验在载入后做
const subjects = []
// 恢复上次的筛选与浏览位置
const saved = recall('wb_state', {}) || {}
const subject = ref(saved.subject || '')
const showMastered = ref(saved.showMastered || false)
const moduleFilter = ref(saved.module ?? null)
const idx = ref(saved.idx || 0)
// 考点掌握页深链：/wrongbook?subject=gz199&kp=等差数列 直接筛该考点错题
// （deepKp/deepSubject 在下方 kp 声明后应用，避免 TDZ）
const deepKp = typeof route.query.kp === 'string' ? route.query.kp : ''
const deepSubject = typeof route.query.subject === 'string' ? route.query.subject : ''
// 深链科目合法性等科目清单到位后在 loadSubjects 里校验

const subjectDetails = ref([])
// 模块 chips 只列有错题的（待巩固或已消灭）：错题本是刷错题的地方，空模块没有意义
// （考研 4-5 个模块全列无妨；高项 27 个教程章全列会淹掉真正有错题的）
const modules = computed(() => {
  const all = subjectDetails.value.find(s => s.code === subject.value)?.modules || []
  return all.filter((m) => modCount(m.code) > 0)
})
const items = ref([])
const loading = ref(false)
const loadError = ref('')

/* 模块切换：数量少（≤4）平铺成 chips，一眼扫过；多（行测 6 个、高项 24 章）
   改用下拉 —— 平铺会把手机端撑成三四行，真正的题只露一两屏。 */
const MANY_MODULES = 4
const manyModules = computed(() => modules.value.length > MANY_MODULES)
const moduleOptions = computed(() => [
  { label: `全部模块（${totalCount(false) || totalCount(true)}）`, value: null },
  ...modules.value.map((m) => ({
    label: `${m.name} · ${modCount(m.code)}`,
    value: m.code,
  })),
])

/* ---------- 收藏题：与练习页共享一份名单 ---------- */
const favSet = ref(new Set())
async function loadFavorites() {
  try { favSet.value = new Set(await api('/api/favorites')) } catch { /* 静默 */ }
}
async function toggleFav() {
  const q = item.value?.question
  if (!q) return
  try {
    const r = await api(`/api/favorites/${q.id}`, { method: 'POST' })
    const next = new Set(favSet.value)
    if (r.favorited) next.add(q.id); else next.delete(q.id)
    favSet.value = next
    message.success(r.favorited ? '已收藏' : '已取消收藏')
  } catch (e) {
    if (e.status !== 401) message.error(e.message)
  }
}
const subjectsError = ref('')
const mastering = ref(false)
let loadVersion = 0
let advanceTimer = null
const showNav = ref(false) // 答题卡面板
const collapseAnalysis = ref({}) // qid -> bool（默认展开解析）

const item = computed(() => items.value[idx.value] || null)
const activeStats = ref({})

/* ---------- 考点筛选（入口在「知识 → 考点掌握」，此处仅承接深链与提示条） ---------- */
const kpFilter = ref(null) // 当前按考点筛选的考点名
if (deepKp) kpFilter.value = deepKp // 深链预置（声明后应用）
function pickKp(name) {
  kpFilter.value = kpFilter.value === name ? null : name
  load()
}
watch(subject, () => { kpFilter.value = null })

// 模块 chips 计数：待巩固视图显 active，已消灭视图显 mastered
function modCount(code) {
  const st = activeStats.value[code]
  if (!st) return 0
  return showMastered.value ? st.mastered : st.active
}
function totalCount(mastered) {
  return Object.values(activeStats.value).reduce(
    (s, st) => s + (mastered ? st.mastered : st.active), 0)
}

async function load() {
  const version = ++loadVersion
  clearTimeout(advanceTimer)
  loading.value = true
  loadError.value = ''
  try {
    const params = new URLSearchParams({ subject: subject.value, mastered: String(showMastered.value) })
    if (moduleFilter.value) params.set('module', moduleFilter.value)
    if (kpFilter.value) params.set('kp', kpFilter.value)
    const [data, stats] = await Promise.all([
      api(`/api/wrongbook?${params}`),
      api(`/api/wrongbook/stats?subject=${subject.value}`),
    ])
    if (version !== loadVersion) return
    items.value = data
    activeStats.value = stats
    idx.value = Math.min(idx.value, Math.max(0, items.value.length - 1))
  } catch (e) {
    if (version !== loadVersion || e.status === 401) return
    loadError.value = e.message
    message.error(e.message)
  } finally {
    if (version === loadVersion) loading.value = false
  }
}

function persist() {
  remember('wb_state', {
    subject: subject.value,
    showMastered: showMastered.value,
    module: moduleFilter.value,
    idx: idx.value,
  })
}

watch(subject, () => {
  moduleFilter.value = null
}, { flush: 'sync' })
watch([subject, showMastered, moduleFilter], () => {
  idx.value = 0
  showNav.value = false
  persist()
  load()
})
watch(idx, persist)
onBeforeUnmount(persist)

function goto(i) {
  if (loading.value || mastering.value || i < 0 || i >= items.value.length) return
  clearTimeout(advanceTimer)
  idx.value = i
  showNav.value = false
  window.scrollTo({ top: 0 })
  // 阅读双区：换题后题目区回顶，材料区位置不动
  nextTick(() => document.querySelector('.reading-flow .rf-q')?.scrollTo({ top: 0 }))
}

async function toggleMastered(it) {
  if (mastering.value || loading.value) return
  mastering.value = true
  const version = loadVersion
  const q = it.question
  try {
    await api(`/api/wrongbook/${q.id}/master`, {
      method: 'POST',
      body: { mastered: !it.mastered },
    })
    if (version !== loadVersion) return
    it.mastered = !it.mastered
    message.success(it.mastered ? '已标记消灭，即将跳到下一题' : '已放回待巩固')
    if (it.mastered) {
      advanceTimer = setTimeout(() => {
        if (version !== loadVersion || item.value?.question.id !== q.id) return
        const nextIdx = items.value.findIndex((x) => !x.mastered)
        if (nextIdx >= 0) goto(nextIdx)
        else load()
      }, 1400)
    }
  } catch (e) {
    if (e.status === 401) return
    message.error(e.message)
  } finally {
    mastering.value = false
  }
}

function groupOf(it) {
  const q = it.question
  if (!q.group_material && !q.group_options && !q.group_image && !q.group_title) return null
  return {
    gtype: q.group_gtype || (q.group_options ? 'matching' : /\{\{\d+\}\}/.test(q.group_material || '') ? 'cloze' : 'reading'),
    title: q.group_title,
    material: q.group_material,
    options: q.group_options,
    material_image: q.group_image,
  }
}

function explainEndpoint(it) {
  const sa = it.last_answer != null ? `?student_answer=${encodeURIComponent(it.last_answer)}` : ''
  return `/api/ai/explain/${it.question.id}${sa}`
}

function onKey(e) {
  const tag = (e.target.tagName || '').toLowerCase()
  if (['textarea', 'input', 'button', 'select'].includes(tag) || e.target.isContentEditable || e.repeat) return
  if (e.key === 'ArrowRight' || e.key === 'k') { goto(idx.value + 1); e.preventDefault() }
  if (e.key === 'ArrowLeft' || e.key === 'j') { goto(idx.value - 1); e.preventDefault() }
}

async function loadSubjects() {
  subjectsError.value = ''
  try {
    subjectDetails.value = subjectsForTrack(await api('/api/subjects'))
    // 上次停的科目不属于当前类别（如切了考研/高项）→ 回到本类别第一个
    if (!subjectDetails.value.some((x) => x.code === subject.value)) {
      subject.value = subjectDetails.value[0]?.code || ''
    }
    // 深链指定科目：合法则覆盖默认（考点掌握页「练相关错题」入口）
    if (deepSubject && subjectDetails.value.some((x) => x.code === deepSubject)) {
      subject.value = deepSubject
    }
    if (moduleFilter.value && !modules.value.some(m => m.code === moduleFilter.value)) moduleFilter.value = null
  } catch (e) {
    if (e.status === 401) return
    subjectsError.value = e.message
    message.error(e.message)
  }
}
onMounted(async () => {
  window.addEventListener('keydown', onKey)
  await loadSubjects()
  load()
  loadFavorites()
})
onBeforeUnmount(() => {
  loadVersion += 1
  clearTimeout(advanceTimer)
  window.removeEventListener('keydown', onKey)
})
// 切换考试体系 → 错题按新体系重载（科目/模块筛选/浏览位置都属于当前体系）
watchTrack(async () => {
  moduleFilter.value = null
  kpFilter.value = null
  idx.value = 0
  await loadSubjects()
  load()
})
</script>

<template>
  <div class="page">
    <!-- 筛选条：科目下拉 / 模块 chips（带计数） / 待巩固-已消灭，一行流式 -->
    <n-card :bordered="false" style="border-radius: var(--r-card); margin-bottom: 12px">
      <div class="wb-filters">
        <n-select class="subject-select" v-model:value="subject" aria-label="错题科目"
          :disabled="mastering" :options="subjectDetails.map((s) => ({ label: s.name, value: s.code }))" />
        <!-- 模块：数量少时用 chips（一眼扫过），多时用下拉（行测 6 个 / 高项 24 章
             平铺会把手机端撑成三四行，题都看不到几题） -->
        <div v-if="!manyModules" class="mod-chips" role="group" aria-label="模块筛选">
          <n-button size="small" :disabled="mastering" :aria-pressed="!moduleFilter"
            :type="!moduleFilter ? 'primary' : 'default'" @click="moduleFilter = null">全部</n-button>
          <n-button v-for="m in modules" :key="m.code" size="small" :disabled="mastering"
            :aria-pressed="moduleFilter === m.code"
            :type="moduleFilter === m.code ? 'primary' : 'default'" @click="moduleFilter = m.code">
            {{ m.name }}<template v-if="modCount(m.code)"> · {{ modCount(m.code) }}</template>
          </n-button>
        </div>
        <n-select v-else v-model:value="moduleFilter" class="module-select" aria-label="错题模块"
          :input-props="{ 'aria-label': '错题模块' }" :disabled="mastering" :options="moduleOptions"
          placeholder="全部模块" />
        <div class="mastered-seg" role="group" aria-label="错题状态">
          <n-button size="small" :disabled="mastering" :aria-pressed="!showMastered"
            :type="!showMastered ? 'primary' : 'default'" @click="showMastered = false">
            待巩固<template v-if="totalCount(false)"> · {{ totalCount(false) }}</template>
          </n-button>
          <n-button size="small" :disabled="mastering" :aria-pressed="showMastered"
            :type="showMastered ? 'primary' : 'default'" @click="showMastered = true">
            已消灭<template v-if="totalCount(true)"> · {{ totalCount(true) }}</template>
          </n-button>
        </div>
      </div>
      <div v-if="subjectsError" class="error-state" role="alert">{{ subjectsError }} <n-button @click="loadSubjects">重试科目加载</n-button></div>
    </n-card>

    <div v-if="loading" style="display:flex;justify-content:center;padding:80px 0"><n-spin size="large" /></div>
    <div v-else-if="loadError" class="error-state" role="alert">{{ loadError }} <n-button @click="load">重试错题加载</n-button></div>
    <n-empty v-else-if="!items.length" description="这个视图下没有错题——要么你很强，要么还没开始做题"
      style="margin:60px 0">
      <template #extra>
        <!-- 带筛选时落在空态（如上次停在没有错题的模块/已消灭）给一个直接出口 -->
        <n-button v-if="moduleFilter || kpFilter || showMastered" size="small" @click="showMastered = false; moduleFilter = null; kpFilter = null">查看全部待巩固错题</n-button>
      </template>
    </n-empty>

    <template v-else-if="item">
      <!-- 答题卡面板（多题时呼出） -->
      <div v-if="items.length > 1" class="nav-grid panel" :class="{ open: showNav }">
        <div class="anscard">
          <button v-for="(it, i) in items" :key="it.question.id" type="button" class="cell"
            :class="{ answered: it.mastered, current: i === idx }"
            :title="`${it.question.year ? it.question.year + ' 年 · ' : ''}${it.question.number ? '真题第 ' + it.question.number + ' 题' : '真题'}`"
            :aria-label="`第 ${i + 1} 项，${it.question.year ? it.question.year + ' 年' : ''}真题${it.question.number ? '第 ' + it.question.number + ' 题' : ''}`"
            :aria-current="i === idx ? 'step' : undefined" :disabled="mastering"
            @click="goto(i)">
            {{ i + 1 }}
          </button>
        </div>
        <div class="muted" style="font-size:12px; margin-top:8px">
          橙框＝当前 · 深色＝已消灭 · ←→ 切题
        </div>
      </div>

      <!-- 当前错题：头部两行 = 标签+标记按钮 / 元信息+翻页 -->
      <div class="wb-card panel">
        <div class="wb-meta">
          <n-tag type="error" size="small">错 {{ item.wrong_count }} 次</n-tag>
          <n-tag v-for="kp in item.question.kps || []" :key="kp" size="small" :bordered="false" class="wb-kp-tag"
            role="button" :aria-pressed="kpFilter === kp" :title="`点击筛选该考点的错题：${kp}`"
            @click="pickKp(kp)">{{ kp }}</n-tag>
          <n-tag v-if="item.question.disputed" type="warning" size="small">答案存在版本争议</n-tag>
          <n-tag v-if="item.mastered" type="success" size="small">已消灭</n-tag>
          <n-button class="master-action" size="tiny" round :loading="mastering"
            :type="item.mastered ? 'success' : 'default'" ghost
            @click="toggleMastered(item)">
            {{ item.mastered ? '已消灭 · 撤销' : '标记已消灭' }}
          </n-button>
        </div>
        <div class="wb-sub">
          <span class="muted meta-text">
            {{ item.question.year ? item.question.year + ' 年 · ' : '' }}{{ item.module.name }}{{ item.question.number ? ' · 第 ' + item.question.number + ' 题' : '' }}
            · 最近做错 {{ (item.last_wrong_at || '').replace('T', ' ').slice(0, 16) }}
          </span>
          <div v-if="items.length > 1" class="nav-strip">
            <n-button class="nav-prev" quaternary size="tiny" :disabled="idx === 0 || mastering" @click="goto(idx - 1)">‹</n-button>
            <span class="nav-pos">第 {{ idx + 1 }} / {{ items.length }} 题</span>
            <n-button class="nav-toggle" quaternary size="tiny" :aria-expanded="showNav" @click="showNav = !showNav">答题卡</n-button>
            <n-button class="nav-next" quaternary size="tiny" :disabled="idx === items.length - 1 || mastering" @click="goto(idx + 1)">›</n-button>
          </div>
        </div>

        <!-- 阅读题（含新题型）：材料/题目双区；桌面选择题另起材料左/题目右双栏 -->
        <div v-if="isMatFlowGroup(groupOf(item))" class="reading-flow"
          :class="{ 'desk-2col': isChoiceReadingGroup(groupOf(item)) }">
          <GroupMaterial :key="item.question.id" :group="groupOf(item)" />
          <div class="rf-q">
            <QuestionItem :key="item.question.id" :q="item.question" :model-value="item.last_answer" mode="review"
              :result="{ your_answer: item.last_answer, correct_answer: item.question.answer }"
              :shared-options="item.question.group_options" show-fav :favorited="favSet.has(item.question.id)"
              :structured="item.question.structured" @toggle-fav="toggleFav" />
          </div>
        </div>
        <template v-else>
        <GroupMaterial v-if="groupOf(item)" :key="item.question.id" :group="groupOf(item)" />
        <QuestionItem :key="item.question.id" :q="item.question" :model-value="item.last_answer" mode="review"
          :result="{ your_answer: item.last_answer, correct_answer: item.question.answer }"
          :shared-options="item.question.group_options" show-fav :favorited="favSet.has(item.question.id)"
          :structured="item.question.structured" @toggle-fav="toggleFav" />
        </template>

        <div class="verdict muted">
          我答：<b class="bad">{{ item.last_answer ?? '未答' }}</b>
          <span style="margin-left:12px">正确：<b class="ok">{{ item.question.answer }}</b></span>
          <!-- 知识卡↔题目打通：错题直达对应知识卡分类 -->
          <button type="button" class="kp-link"
            @click="$router.push(`/knowledge?subject=${subject}&module=${item.module.code}`)">
            相关知识卡 ›
          </button>
        </div>

        <div v-if="item.question.analysis" class="analysis">
          <div class="section-title toggle"
            @click="collapseAnalysis[item.question.id] = !collapseAnalysis[item.question.id]">
            {{ collapseAnalysis[item.question.id] ? '▸ 显示解析' : '▾ 收起解析' }}
          </div>
          <div v-show="!collapseAnalysis[item.question.id]" class="rich"
            v-html="renderRich(item.question.analysis)"></div>
        </div>

        <AiPanel :key="item.question.id" :endpoint="explainEndpoint(item)" />
      </div>
    </template>
  </div>
</template>

<style scoped>
/* 筛选条：科目下拉 / 模块 chips / 待巩固-已消灭 seg，一行流式 */
.wb-filters { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.subject-select { width: 128px; flex: none; }
.subject-select :deep(.n-base-selection) { min-height: 32px; }
.mod-chips { display: flex; flex-wrap: wrap; gap: 5px; flex: 1; min-width: 0; }
.mod-chips .n-button { min-height: 32px; font-size: 12.5px; padding: 0 8px; }
/* 模块多时用下拉：一行一个，宽度自适（不抢「待巩固/已消灭」分段的位置） */
.module-select { flex: 1; min-width: 140px; max-width: 260px; }
.module-select :deep(.n-base-selection) { min-height: 32px; font-size: 12.5px; }
.mastered-seg { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 4px; padding: 3px; border-radius: 8px; background: var(--line-soft); margin-left: auto; }
.mastered-seg .n-button { min-height: 32px; font-size: 12.5px; padding: 0 10px; }
.wb-filters .n-button { min-width: 0; }
.master-action { min-height: 26px; font-size: 12px; padding: 0 10px; margin-left: auto; flex: none; }
.error-state { display:flex; flex-wrap:wrap; align-items:center; gap:10px; margin:14px 0; }
.nav-pos { font-size: 12.5px; color: var(--t2); font-variant-numeric: tabular-nums; white-space: nowrap; }
.nav-grid { padding: 12px 14px; margin-bottom: 12px; display: none; }
.nav-grid.open { display: block; }
.wb-card { padding: 14px 16px; margin-bottom: 14px; }
.wb-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; min-width: 0; }
.wb-sub { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 8px; min-width: 0; }
.nav-strip { display: flex; align-items: center; gap: 2px; flex: none; }
.nav-strip .n-button { min-height: 28px; padding: 0 6px; }
.wb-kp-tag { font-size: 12px; background: var(--blue-bg); color: var(--blue-deep); cursor: pointer; max-width: 100%; min-width: 0; }
/* 考点名可能很长（会计职称/行测的长知识点），限制单标签宽度并省略，避免撑破整行 */
.wb-kp-tag :deep(.n-tag__content) { max-width: 100%; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.meta-text { font-size: 12.5px; min-width: 0; }
.verdict { margin-top: 8px; font-size: 14px; padding: 8px 12px; background: var(--line-soft); border-radius: 8px; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 0; }
.kp-link { border: none; background: none; cursor: pointer; margin-left: auto; padding: 6px 4px 6px 12px; font-size: 13px; color: var(--blue); min-height: 36px; }
.kp-link:hover { text-decoration: underline; }
.ok { color: var(--ok); } .bad { color: var(--bad); }
.toggle { cursor: pointer; user-select: none; }
.anscard .cell { width:44px; height:44px; flex-shrink:0; font-family:inherit; }
@media (max-width:768px) {
  /* 行1：科目下拉 + 待巩固/已消灭；行2：模块筛选（chips 或下拉） */
  .wb-filters { flex-wrap: wrap; gap: 8px; }
  .subject-select { width: 120px; }
  .mastered-seg { flex: 1; margin-left: 0; }
  .mod-chips { order: 3; flex-basis: 100%; }
  .module-select { order: 3; flex-basis: 100%; max-width: none; }
  .wb-sub { flex-wrap: wrap; }
  .meta-text { flex-basis: 100%; }
  .wb-card { padding:12px; }
  /* 移动端：标签换行后，按钮不再右推，改为自然靠左排布 */
  .master-action { margin-left: 0; }
}
</style>
