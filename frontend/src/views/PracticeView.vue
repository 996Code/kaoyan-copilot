<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  NButton, NCard, NSelect, NSpin, NTag, useMessage,
} from 'naive-ui'
import { api } from '../api'
import { recall, remember } from '../memory'
import { getTrack, has, subjectsForTrack } from '../track.js'
import { watchTrack } from '../composables/useTrack'
import { renderRich } from '../markdown'
import QuestionItem from '../components/QuestionItem.vue'
import GroupMaterial from '../components/GroupMaterial.vue'
import AiPanel from '../components/AiPanel.vue'
import { isMatFlowGroup, isChoiceReadingGroup } from '../matflow'
import { isObjective } from '../qtype'
import PapersView from './PapersView.vue'
import HistoryView from './HistoryView.vue'
import AiPaperGen from './AiPaperGen.vue'

const message = useMessage()
const route = useRoute()

/* 「练习」归纳做题四入口：专项抽题 / 真题整卷 / AI 出卷 / 模考记录
   AI 出卷按考研真题结构命制，未开启 ai_paper_gen 的域（高项/会计/公考）不显示该入口 */
const ALL_TABS = [
  { key: 'special', label: '专项练习' },
  { key: 'papers', label: '真题模考' },
  { key: 'ai', label: 'AI 模拟卷' },
  { key: 'record', label: '模考记录' },
]
const TAB_KEYS = ALL_TABS.map((t) => t.key)
const TABS = computed(() => ALL_TABS.filter((t) => t.key !== 'ai' || has('ai_paper_gen')))
const pageTab = ref(TAB_KEYS.includes(route.query.tab) ? route.query.tab : 'special')
// 深链 ?tab=papers|ai|record 切换时同步页签（如从首页/知识卡片跳转带参数）
watch(() => route.query.tab, (t) => {
  if (TAB_KEYS.includes(t)) pageTab.value = t
})
// 未开启 AI 出卷的域：深链 ?tab=ai 回落到专项练习（否则会看到空白的 AI 面板）
watch(() => TABS.value.map((t) => t.key).join(','), () => {
  if (!TABS.value.some((t) => t.key === pageTab.value)) pageTab.value = 'special'
})

const subjects = ref([])
const subject = ref('')  // 载入科目后取当前类别第一个
const moduleCode = ref('')
const year = ref(null)
const count = ref(10)

// 题型专项包（海绵刷题营思路：按题型集中突破）
// 考研域有专门设计的专项包；其他域（高项/会计/公考）从科目模块动态生成章节包
const KAOKAO_PACKS = [
  { label: '条充专项', subject: 'gz199', module: 'math', min: 16, max: 25 },
  { label: '数学求解', subject: 'gz199', module: 'math', min: 1, max: 15 },
  { label: '逻辑推理', subject: 'gz199', module: 'logic' },
  { label: '英二完形', subject: 'en2', module: 'cloze' },
  { label: '英二阅读', subject: 'en2', module: 'reading' },
]
/** 只有考研域用预置专项包（按题型集中突破），其余域用「模块」下拉选模块 */
const hasCustomPacks = computed(() => getTrack() === 'kaoyan')
const moduleName = (code) => {
  for (const sub of subjects.value) {
    const m = (sub.modules || []).find((x) => x.code === code)
    if (m) return m.name
  }
  return code
}
/** 专项包：考研=题型包；其他域只保留「收藏题」（模块选择交给下方「模块」下拉，
 *  否则会计 5 科 × 5 卷型会摊成 25 个同名按钮，挤爆一行且看不出属于哪一科） */
const PACKS = computed(() => {
  const base = hasCustomPacks.value
    ? KAOKAO_PACKS
    : []
  return [...base, { label: '收藏题', favorite: true }]
})
const activePack = ref(null)
const favoriteOnly = ref(false)
function packActive(pk) {
  return activePack.value && activePack.value.label === pk.label
}
function applyPack(pk) {
  if (loading.value || submitting.value) return
  if (pk.favorite) {
    favoriteOnly.value = true
    activePack.value = pk
    start()
    return
  }
  favoriteOnly.value = false
  subject.value = pk.subject
  moduleCode.value = pk.module
  activePack.value = pk
  minNumber.value = pk.min || null
  maxNumber.value = pk.max || null
  year.value = null
  start()
}

/* ---------- 收藏题：题面星标跨页共享一份名单 ---------- */
const favSet = ref(new Set())
async function loadFavorites() {
  try { favSet.value = new Set(await api('/api/favorites')) } catch { /* 静默：星标属增强功能 */ }
}
async function toggleFav() {
  const q = item.value
  if (!q) return
  try {
    const r = await api(`/api/favorites/${q.id}`, { method: 'POST' })
    const next = new Set(favSet.value)
    if (r.favorited) next.add(q.id); else next.delete(q.id)
    favSet.value = next
    message.success(r.favorited ? '已收藏，可在专项包「收藏题」里集中刷' : '已取消收藏')
  } catch (e) {
    if (e.status !== 401) message.error(e.message)
  }
}

/* ---------- 断点续刷：会话存本地，重进可从上次那题继续 ---------- */
const resume = ref(null)
function saveCheckpoint() {
  if (!started.value || finished.value || !questions.value.length) return
  remember('pf_session', {
    questions: JSON.parse(JSON.stringify(questions.value)),
    idx: current.value,
    stats: { ...stats },
    answers: JSON.parse(JSON.stringify(givenAnswers)),
    results: JSON.parse(JSON.stringify(checkedMap)),
    label: favoriteOnly.value ? '收藏题' : `${moduleName(moduleCode.value)} · ${count.value} 题`,
    savedAt: Date.now(),
  })
}
function clearCheckpoint() { remember('pf_session', null) }
function restoreSession(snap) {
  questions.value = snap.questions
  current.value = snap.idx || 0
  stats.done = snap.stats?.done || 0
  stats.correct = snap.stats?.correct || 0
  Object.keys(givenAnswers).forEach((k) => delete givenAnswers[k])
  Object.assign(givenAnswers, snap.answers || {})
  Object.keys(checkedMap).forEach((k) => delete checkedMap[k])
  Object.assign(checkedMap, snap.results || {})
  myAnswer.value = givenAnswers[current.value] ?? null
  checked.value = checkedMap[current.value] ?? null
  finished.value = false
  started.value = true
  resume.value = null
  setTimeout(() => { document.querySelector('.pstats')?.scrollIntoView({ block: 'start' }) }, 0)
}
function resumeSession() { if (resume.value) restoreSession(resume.value) }
function discardResume() { resume.value = null; clearCheckpoint() }
const minNumber = ref(null)
const maxNumber = ref(null)

const questions = ref([])
const loading = ref(false)
const submitting = ref(false)
const finished = ref(false)
const loadError = ref('')
const subjectsError = ref('')
const started = ref(false)
const current = ref(0)
const myAnswer = ref(null)
const checked = ref(null) // check 接口返回
const stats = reactive({ done: 0, correct: 0 })
const givenAnswers = reactive({}) // idx -> 已选答案（跳题回看用）
const checkedMap = reactive({}) // idx -> check 返回（三态格子数据源）

const moduleOptions = computed(() => {
  const sub = subjects.value.find((s) => s.code === subject.value)
  return (sub?.modules || []).map((m) => ({ label: m.name, value: m.code }))
})
const yearOptions = computed(() => {
  // 通用范围：各考试域年份跨度不同，放宽到 2008-当年
  const end = new Date().getFullYear()
  const opts = [{ label: '全部年份（随机）', value: null }]
  for (let y = end; y >= 2008; y--) opts.push({ label: `${y} 年`, value: y })
  return opts
})

const item = computed(() => questions.value[current.value] || null)
const group = computed(() => {
  if (!item.value || !item.value.group_material && !item.value.group_options && !item.value.group_image && !item.value.group_title) return null
  if (isObjective(item.value.qtype) && !item.value.group_material && !item.value.group_options) return null
  const material = item.value.group_material || ''
  // 题组类型优先用后端给的 gtype（申论材料组等），否则按题型/内容推断
  const gtype = item.value.group_gtype
    || (item.value.group_options ? 'matching'
      : /\{\{\d+\}\}/.test(material) ? 'cloze'
        : item.value.qtype === 'essay' ? 'gz_essay'
          : 'reading')
  return {
    gtype,
    title: item.value.group_title,
    material: item.value.group_material,
    options: item.value.group_options,
    material_image: item.value.group_image,
  }
})

async function start() {
  if (loading.value || submitting.value || !moduleCode.value) return
  loading.value = true
  loadError.value = ''
  started.value = true
  try {
    const params = new URLSearchParams({ limit: String(count.value), random: 'true' })
    if (favoriteOnly.value) {
      params.set('favorite', '1')
    } else {
      params.set('subject', subject.value)
      params.set('module', moduleCode.value)
      if (year.value) params.set('year', String(year.value))
      if (minNumber.value != null) params.set('min_number', String(minNumber.value))
      if (maxNumber.value != null) params.set('max_number', String(maxNumber.value))
    }
    questions.value = await api(`/api/practice/questions?${params}`)
    current.value = 0
    myAnswer.value = null
    checked.value = null
    finished.value = false
    stats.done = 0
    stats.correct = 0
    Object.keys(givenAnswers).forEach((k) => delete givenAnswers[k])
    Object.keys(checkedMap).forEach((k) => delete checkedMap[k])
    clearCheckpoint()
    if (!questions.value.length) message.warning('没有符合条件的题目')
    else setTimeout(() => {
      // 题目区滚到视口顶部：筛选项不占首屏，阅读双区即刻满屏可见
      document.querySelector('.pstats')?.scrollIntoView({ block: 'start' })
    }, 0)
  } catch (e) {
    if (e.status === 401) return
    loadError.value = e.message
    message.error(e.message)
  } finally {
    loading.value = false
  }
}

async function check() {
  if (!item.value || loading.value || submitting.value || checked.value || finished.value || myAnswer.value == null || myAnswer.value === '') return
  submitting.value = true
  const answer = myAnswer.value
  try {
    checked.value = await api('/api/practice/check', {
      method: 'POST',
      body: { question_id: item.value.id, answer },
    })
    myAnswer.value = answer
    stats.done += 1
    if (checked.value.correct) stats.correct += 1
    givenAnswers[current.value] = answer
    checkedMap[current.value] = JSON.parse(JSON.stringify(checked.value))
    saveCheckpoint()
  } catch (e) {
    if (e.status !== 401) message.error(e.message)
  } finally {
    submitting.value = false
  }
}

function next() {
  if (!checked.value || submitting.value || finished.value) return
  if (current.value >= questions.value.length - 1) {
    finished.value = true
    clearCheckpoint()
    return
  }
  current.value += 1
  myAnswer.value = givenAnswers[current.value] ?? null
  checked.value = checkedMap[current.value] ?? null
  saveCheckpoint()
  // 阅读双区：换题后题目区回顶，材料区位置不动
  nextTick(() => document.querySelector('.reading-flow .rf-q')?.scrollTo({ top: 0 }))
}

// 本轮答题卡：点格子跳题（已答的题回看判定，未答的继续作答）
function jumpTo(i) {
  if (i < 0 || i >= questions.value.length || i === current.value) return
  current.value = i
  myAnswer.value = givenAnswers[i] ?? null
  checked.value = checkedMap[i] ?? null
  saveCheckpoint() // 浏览到哪题，断点就停在哪题
}
function cellCls(i) {
  const c = checkedMap[i]
  if (!c) return ''
  return c.correct === true ? 'ok' : c.correct === false ? 'bad' : 'sub'
}

// 做题中：顶部（页签+筛选表单）整体收起，页面不整体滚动，只剩题面
const topCollapsed = computed(() => pageTab.value === 'special' && started.value && !finished.value)
function exitSession() {
  if (submitting.value || loading.value) return
  started.value = false
  questions.value = []
  myAnswer.value = null
  checked.value = null
  clearCheckpoint()
}

watch(subject, () => {
  activePack.value = null
  minNumber.value = maxNumber.value = null
  year.value = null
  moduleCode.value = moduleOptions.value[0]?.value
}, { flush: 'sync' })
watch(moduleCode, () => {
  activePack.value = null
  minNumber.value = maxNumber.value = null
}, { flush: 'sync' })
watch([subject, moduleCode, year, count], () => {
  remember('pf_state', { subject: subject.value, module: moduleCode.value, year: year.value, count: count.value })
})

function onKey(e) {
  const tag = (e.target.tagName || '').toLowerCase()
  if (['textarea', 'input', 'button', 'select'].includes(tag) || e.target.isContentEditable || e.repeat) return
  if (!item.value || loading.value || submitting.value || finished.value) return
  const letters = ['a', 'b', 'c', 'd', 'e']
  const qt = item.value.qtype
  const isMulti = qt === 'multi_choice' || qt === 'uncertain'
  const isObj = isObjective(qt)
  if (isObj && item.value.options && !checked.value) {
    const li = letters.indexOf(e.key.toLowerCase())
    const ni = Number(e.key) >= 1 && Number(e.key) <= 5 ? Number(e.key) - 1 : -1
    const idx = li >= 0 ? li : ni
    if (idx >= 0 && idx < item.value.options.length) {
      const key = item.value.options[idx].key
      if (isMulti) {
        // 多选/不定项：字母键切换勾选（不自动提交），Enter 提交
        const cur = Array.isArray(myAnswer.value) ? [...myAnswer.value] : []
        const at = cur.indexOf(key)
        if (at >= 0) cur.splice(at, 1)
        else cur.push(key)
        myAnswer.value = cur.sort()
      } else {
        myAnswer.value = key
      }
      e.preventDefault(); return
    }
    if (e.key === 'Enter') { check(); e.preventDefault(); return }
  }
  if (e.key === 'Enter' && checked.value) { next(); e.preventDefault() }
}

async function loadSubjects() {
  subjectsError.value = ''
  try {
  subjects.value = subjectsForTrack(await api('/api/subjects'))
  // 支持看板跳转预选：/practice?subject=gz199&module=math
  // 另支持题号定向：?min_number=56&max_number=56（写作模板页「练这篇真题」用）
  const qs = new URLSearchParams((location.hash.split('?')[1] || ''))
  const qsSubject = qs.get('subject')
  const qsModule = qs.get('module')
  const qsMin = qs.get('min_number')
  const qsMax = qs.get('max_number')
  const mem = recall('pf_state', {}) || {}
  const qsOverride = qsSubject != null
  const preset = subjects.value.find((s) => s.code === qsSubject)
    || subjects.value.find((s) => s.code === mem.subject)
    || subjects.value[0]
  if (preset) {
    subject.value = preset.code
    const wantModule = qsModule || (qsOverride ? null : mem.module)
    moduleCode.value = preset.modules.find((m) => m.code === wantModule)?.code || preset.modules[0]?.code
  }
  if (!qsOverride && mem.year !== undefined) year.value = mem.year
  if (!qsOverride && mem.count) count.value = mem.count
  if (qsMin != null) minNumber.value = Number(qsMin)
  if (qsMax != null) maxNumber.value = Number(qsMax)
  // 带题号定向进来 → 直接开练（用户点的是「练这篇真题」，不该再点一次「开始练习」）
  if (qsMin != null && qsMax != null && moduleCode.value) {
    setTimeout(() => start(), 0)
  }
  } catch (e) {
    if (e.status !== 401) {
      subjectsError.value = e.message
      message.error(e.message)
    }
  }
}
onMounted(() => {
  window.addEventListener('keydown', onKey)
  loadSubjects()
  loadFavorites()
  restoreResume()
})
/** 断点恢复：7 天内的未完成会话给出「继续练习」入口（按域隔离，只认当前体系） */
function restoreResume() {
  resume.value = null
  const saved = recall('pf_session', null)
  if (saved && saved.questions?.length && (saved.idx || 0) < saved.questions.length
      && Date.now() - (saved.savedAt || 0) < 7 * 24 * 3600 * 1000) {
    resume.value = saved
  }
}
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  saveCheckpoint() // 离开页面即存断点，下次可续刷
})
// 切换考试体系 → 科目/模块/断点全部重置（题目与断点都属于当前体系）
watchTrack(() => {
  started.value = false
  questions.value = []
  subject.value = ''
  moduleCode.value = ''
  year.value = null
  activePack.value = null
  favoriteOnly.value = false
  loadSubjects()
  restoreResume()
})
</script>

<template>
  <div class="page" :class="{ 'session-on': topCollapsed }">
    <!-- 页签：专项练习 / 真题模考 / 模考记录（做题三入口归纳于一页）；做题中移动端整条收起 -->
    <div class="page-seg" role="group" aria-label="练习板块">
      <n-button v-for="t in TABS" :key="t.key" size="small" :aria-pressed="pageTab === t.key"
        :type="pageTab === t.key ? 'primary' : 'default'" @click="pageTab = t.key">{{ t.label }}</n-button>
    </div>

    <!-- 真题模考 / AI 模拟卷 / 模考记录：整块复用对应页面 -->
    <PapersView v-if="pageTab === 'papers'" embedded />
    <AiPaperGen v-else-if="pageTab === 'ai'" />
    <HistoryView v-else-if="pageTab === 'record'" embedded />

    <template v-else>
    <h2 class="page-h2" style="margin:2px 0 4px">专项练习</h2>
    <p class="muted pf-sub" style="margin:0 0 14px">按模块/年份抽题，即答即判，错题自动进错题记录</p>

    <!-- 断点续刷：上次没练完的会话，一键接着来 -->
    <div v-if="resume && !started" class="resume-bar">
      <span class="rb-text">上次练到「{{ resume.label }}」第 {{ resume.idx + 1 }} / {{ resume.questions.length }} 题</span>
      <n-button size="small" type="primary" @click="resumeSession">继续练习</n-button>
      <button type="button" class="rb-discard" @click="discardResume">放弃</button>
    </div>

    <n-card class="filters-card" :bordered="false" style="border-radius:14px; margin-bottom:16px">
      <!-- 专项包：仅考研域有题型包；其他域用下方「科目 / 模块」筛选。
           **「收藏题」这一项任何域都要露出来**：其他域 PACKS 只有它一个，
           条件写成 PACKS.length > 1 会把整条包条隐藏 → 软考/会计/公考域
           就没有任何收藏题入口了（与注释意图相反）。 -->
      <div v-if="PACKS.length" class="packs">
        <span class="packs-label muted">专项包：</span>
        <n-button v-for="pk in PACKS" :key="pk.label" size="small"
          :disabled="loading || submitting || (!subjects.length && !pk.favorite) || (pk.favorite && !favSet.size)"
          :title="pk.favorite && !favSet.size ? '先在题目右侧点星标收藏' : ''"
          :type="packActive(pk) ? 'primary' : 'default'" @click="applyPack(pk)">
          {{ pk.label }}{{ pk.favorite && favSet.size ? ` ${favSet.size}` : '' }}
        </n-button>
      </div>
      <div class="filters" style="margin-top:10px">
        <div class="filter-field"><span>科目</span><n-select v-model:value="subject" aria-label="练习科目" :input-props="{ 'aria-label': '练习科目' }" :disabled="loading || submitting" :options="subjects.map(s => ({ label: s.name, value: s.code }))" /></div>
        <div class="filter-field"><span>模块</span><n-select v-model:value="moduleCode" aria-label="练习模块" :input-props="{ 'aria-label': '练习模块' }" :disabled="loading || submitting" :options="moduleOptions" /></div>
        <div class="filter-field"><span>年份</span><n-select v-model:value="year" aria-label="练习年份" :input-props="{ 'aria-label': '练习年份' }" :disabled="loading || submitting" :options="yearOptions" /></div>
        <div class="filter-field"><span>题量</span><n-select v-model:value="count" aria-label="练习题量" :input-props="{ 'aria-label': '练习题量' }" :disabled="loading || submitting" :options="[{label:'10 题',value:10},{label:'20 题',value:20},{label:'30 题',value:30}]" /></div>
        <n-button type="primary" :loading="loading" :disabled="submitting || !subjects.length || !moduleCode" @click="start">开始练习</n-button>
      </div>
      <div v-if="subjectsError" class="error-state" role="alert">{{ subjectsError }} <n-button @click="loadSubjects">重试科目加载</n-button></div>
    </n-card>

    <div v-if="loading" style="display:flex;justify-content:center;padding:80px 0"><n-spin size="large" /></div>

    <div v-else-if="loadError" class="error-state" role="alert">{{ loadError }} <n-button @click="start">重试练习加载</n-button></div>
    <div v-else-if="finished" class="finish-card panel">
      <h3>本组练习完成</h3>
      <p>已提交 {{ stats.done }} 题 · 答对 {{ stats.correct }} 题</p>
      <n-button type="primary" @click="start">再练一组</n-button>
    </div>
    <div v-else-if="started && !questions.length" class="error-state">没有符合条件的题目，请调整筛选后重试。</div>
    <template v-else-if="item">
      <div class="pstats">
        <span>第 {{ current + 1 }} / {{ questions.length }} 题</span>
        <span v-if="item.year">{{ item.year }} 年真题</span>
        <span :style="stats.done ? '' : 'opacity:.4'">
          正确率 {{ stats.done ? Math.round((stats.correct / stats.done) * 100) : 0 }}%（{{ stats.correct }}/{{ stats.done }}）
        </span>
        <button type="button" class="exit-session" @click="exitSession">重选</button>
      </div>

      <!-- 本轮答题卡：绿=对 红=错 灰=未答，点格子跳题 -->
      <div v-if="questions.length > 1" class="pf-nav" role="group" aria-label="本轮答题卡">
        <button v-for="(qq, i) in questions" :key="qq.id" type="button" class="pf-cell"
          :class="[cellCls(i), { cur: i === current }]"
          :title="`第 ${i + 1} 题${checkedMap[i] ? (checkedMap[i].correct === true ? ' · 答对' : checkedMap[i].correct === false ? ' · 答错' : ' · 主观题') : ' · 未答'}`"
          @click="jumpTo(i)">{{ i + 1 }}</button>
      </div>

      <div class="practice-card">
        <!-- 阅读题（含新题型）：移动端双区；桌面选择题双栏（材料左/选项右）。确认按钮并入题区 -->
        <div v-if="isMatFlowGroup(group)" class="reading-flow fit" :class="{ 'desk-2col': isChoiceReadingGroup(group) }"
          style="--rf-chrome: 190px; --rf-desk-chrome: 232px">
          <GroupMaterial :key="item.group_id ?? item.id" :group="group" />
          <div class="rf-q" :inert="submitting">
            <QuestionItem :key="item.id" :q="item" v-model="myAnswer" :mode="checked ? 'review' : 'take'"
              :result="checked ? { your_answer: myAnswer, correct_answer: checked.correct_answer } : null"
              :shared-options="group?.options" retap-submit show-fav :favorited="favSet.has(item.id)"
              :structured="checked?.structured" @confirm="check" @toggle-fav="toggleFav" />
            <div class="p-actions" v-if="checked || !isObjective(item.qtype)">
              <n-button v-if="!checked" type="primary" :loading="submitting" :disabled="submitting || myAnswer == null || myAnswer === ''" @click="check">
                确认答案
              </n-button>
              <n-button v-else type="primary" @click="next">{{ current === questions.length - 1 ? '完成本组' : '下一题 →' }}</n-button>
            </div>
          </div>
        </div>
        <template v-else>
        <GroupMaterial v-if="group" :key="item.group_id ?? item.id" :group="group" />
        <div :inert="submitting">
        <QuestionItem :key="item.id" :q="item" v-model="myAnswer" :mode="checked ? 'review' : 'take'"
          :result="checked ? { your_answer: myAnswer, correct_answer: checked.correct_answer } : null"
          :shared-options="group?.options" retap-submit show-fav :favorited="favSet.has(item.id)"
          :structured="checked?.structured" @confirm="check" @toggle-fav="toggleFav" />
        </div>

        <div class="p-actions" v-if="checked || !isObjective(item.qtype)">
          <span class="kbd-hint">
            <kbd>A</kbd>-<kbd>E</kbd> 选题 · <kbd>Enter</kbd> {{ checked ? '下一题' : '确认' }}
          </span>
          <n-button v-if="!checked" type="primary" :loading="submitting" :disabled="submitting || myAnswer == null || myAnswer === ''" @click="check">
            确认答案
          </n-button>
          <n-button v-else type="primary" @click="next">{{ current === questions.length - 1 ? '完成本组' : '下一题 →' }}</n-button>
        </div>
        </template>

        <div v-if="checked" class="feedback">
          <div class="fb-line">
            <n-tag :type="checked.correct === true ? 'success' : checked.correct === false ? 'error' : 'info'">
              {{ checked.correct === true ? '✓ 回答正确' : checked.correct === false ? '✗ 回答错误' : '主观题，待 AI 批改' }}
            </n-tag>
            <span v-if="checked.correct === false" style="margin-left:10px">
              正确答案：<b style="color:var(--ok)">{{ checked.correct_answer }}</b>
            </span>
            <span v-if="checked.partial" style="margin-left:10px; color:var(--warn)">
              {{ checked.detail }}
            </span>
            <n-tag v-if="checked.disputed" type="warning" size="small" style="margin-left:10px">该题答案存在版本争议</n-tag>
          </div>
          <div v-if="checked.analysis">
            <div class="section-title">解析</div>
            <div class="rich" v-html="renderRich(checked.analysis)"></div>
          </div>
          <AiPanel :key="item.id" :endpoint="`/api/ai/explain/${item.id}?student_answer=${encodeURIComponent(String(myAnswer ?? ''))}`"
            label="AI 讲解本题" />
        </div>
      </div>
    </template>
    </template>
  </div>
</template>

<style scoped>
.resume-bar { display:flex; align-items:center; gap:10px; padding:10px 14px; margin-bottom:12px;
  border:1px solid var(--blue-line); background:var(--blue-bg); border-radius:10px; font-size:13px; }
.rb-text { flex:1; min-width:0; color:var(--blue-deep); overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.rb-discard { border:none; background:transparent; color:var(--t3); font-size:12px; cursor:pointer; padding:4px 6px; }
.pf-nav { display:flex; flex-wrap:wrap; gap:5px; margin-bottom:10px; }
.pf-cell { min-width:30px; height:26px; padding:0 5px; border-radius:6px; border:1px solid var(--line);
  background:transparent; color:var(--t2); font-size:12px; cursor:pointer; font-variant-numeric:tabular-nums; }
.pf-cell.ok { background:var(--ok-bg); border-color:var(--ok); color:var(--ok-ink); }
.pf-cell.bad { background:var(--bad-bg); border-color:var(--bad); color:var(--bad-ink); }
.pf-cell.sub { background:var(--blue-bg); border-color:var(--blue-line); color:var(--blue-deep); }
.pf-cell.cur { outline:2px solid var(--warn); outline-offset:1px; font-weight:700; }
/* 页签条：flex 均分（按钮数随域而变 —— 软考/会计/公考没有「AI 模拟卷」，
   固定 4 列会留一条空槽，看上去像少了一个按钮）。公共样式见 style.css。 */
.page-seg .n-button { padding: 0 4px; font-size: 13px; }
.filters { display:grid; grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr) minmax(0, 1.3fr) minmax(0, .8fr) auto; gap:10px; align-items:end; }
.filter-field { display:grid; gap:6px; min-width:0; font-size:12px; color:var(--t2); }
.filter-field :deep(.n-base-selection) { min-height:44px; }
.filters > .n-button, .packs .n-button, .p-actions .n-button { min-height:44px; }
.error-state { display:flex; flex-wrap:wrap; align-items:center; gap:12px; margin:14px 0; font-size:14px; }
.finish-card { padding:28px 18px; text-align:center; }
.packs { display:flex; flex-wrap:wrap; gap:6px; align-items:center; }
.packs-label { font-size:12px; }
.exit-session { display: inline-flex; align-items: center; margin-left: auto; border: none; background: transparent;
  color: var(--blue); font-size: 12px; padding: 0 2px; cursor: pointer; }
/* 做题中（含桌面）：顶部页签+筛选表单整块收起，进入沉浸刷题；清双重底部留白（page + shell tabbar） */
.page.session-on .page-seg, .page.session-on .filters-card { display: none; }
.page.session-on { padding-bottom: 0; }
@media (max-width: 768px) {
  .pf-sub, .packs-label { display:none; }
  .vb-head h2, h2 { margin-top: 12px; }
  .practice-card { padding: 14px; }
  .pstats { font-size: 12px; gap: 12px; align-items: center; scroll-margin-top: 58px; }
  /* 阅读双区：确认/下一题按钮紧凑右对齐，紧贴选项 */
  .reading-flow .p-actions { margin-top: 10px; justify-content: flex-end; }
  .reading-flow .p-actions .n-button { min-height: 40px; }
}
.pstats { display: flex; flex-wrap:wrap; gap: 18px; font-size: 13px; color: var(--t3); margin-bottom: 10px; }
.practice-card { background: #fff; border: 1px solid var(--line); border-radius: 14px; padding: 18px 20px; }
.feedback { margin-top: 14px; padding-top: 12px; border-top: 1px dashed var(--line-soft); }
.fb-line { display: flex; flex-wrap:wrap; gap:8px; align-items: center; margin-bottom: 8px; }
.p-actions { display: flex; justify-content: space-between; align-items: center; margin-top: 16px; }
@media (max-width: 768px) {
  .filters { grid-template-columns:repeat(2,minmax(0,1fr)); }
  .filters > .n-button { grid-column:1 / -1; }
  .p-actions { justify-content:flex-end; }
  .practice-card { padding:14px; }
}
</style>
