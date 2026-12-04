<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NModal, NSpin, useDialog, useMessage } from 'naive-ui'
import { api } from '../api'
import QuestionItem from '../components/QuestionItem.vue'
import AppIcon from '../components/AppIcon.vue'
import GroupMaterial from '../components/GroupMaterial.vue'
import { isMatFlowGroup, isChoiceReadingGroup } from '../matflow'
import { subjectLabel } from '../track.js'

const props = defineProps({ paperId: { type: String, required: true } })
const route = useRoute()
const router = useRouter()
const dialog = useDialog()
const message = useMessage()

const loading = ref(true)
const exam = ref(null)
const paper = ref(null)
const answers = reactive({}) // qid(str) -> answer
const flat = ref([]) // [{q, group, sectionIndex}]
const sections = ref([])
const current = ref(0)
const saving = ref(false)
const saveFailed = ref(false)
const savedAt = ref('')
const submitting = ref(false)
const confirmSubmit = ref(false)
const showCard = ref(false) // 移动端答题卡抽屉

/* ---------- 标记本题：模考内的记号笔（答题卡红点角标），按卷存本地 ---------- */
const flagged = reactive(new Set())
const flagKey = computed(() => `ky_exam_flags_${exam.value?.id ?? props.paperId}`)
function loadFlags() {
  try { JSON.parse(localStorage.getItem(flagKey.value) || '[]').forEach((id) => flagged.add(String(id))) } catch { /* 忽略脏数据 */ }
}
function saveFlags() { localStorage.setItem(flagKey.value, JSON.stringify([...flagged])) }
const isFlagged = computed(() => flagged.has(String(item.value?.q?.id)))
function toggleFlag() {
  const id = String(item.value?.q?.id)
  if (!id) return
  if (flagged.has(id)) flagged.delete(id); else flagged.add(id)
  saveFlags()
}
let clockTimer = null
let saveTimer = null
let serverOffset = 0
const remainingMs = ref(0)

/* ---------- 载入 / 构建 ---------- */
async function load() {
  const data = await api('/api/exams', { method: 'POST', body: { paper_id: Number(props.paperId) } })
  if (data.exam.status === 'submitted') {
    router.replace(`/report/${data.exam.id}`)
    return
  }
  exam.value = data.exam
  paper.value = data.paper
  sections.value = data.paper.sections
  serverOffset = Date.now() - new Date(data.exam.server_now).getTime()

  const list = []
  data.paper.sections.forEach((sec, si) => {
    sec.blocks.forEach((b) => {
      if (b.kind === 'group') {
        b.group.questions.forEach((q) => list.push({ q, group: b.group, sectionIndex: si }))
      } else {
        list.push({ q: b.question, group: null, sectionIndex: si })
      }
    })
  })
  flat.value = list
  flagged.clear()
  loadFlags()
  Object.assign(answers, data.answers || {})
  const firstUnanswered = list.findIndex((it) => !answers[String(it.q.id)])
  current.value = firstUnanswered >= 0 ? firstUnanswered : 0
  loading.value = false
}

/* ---------- 倒计时 ---------- */
function tick() {
  if (!exam.value) return
  remainingMs.value = new Date(exam.value.deadline_at).getTime() - (Date.now() - serverOffset)
  if (remainingMs.value <= 0 && !submitting.value) {
    doSubmit(true)
  }
}
const countdownText = computed(() => {
  const s = Math.max(0, Math.floor(remainingMs.value / 1000))
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60
  const pad = (n) => String(n).padStart(2, '0')
  return `${pad(h)}:${pad(m)}:${pad(sec)}`
})
const urgent = computed(() => remainingMs.value > 0 && remainingMs.value < 5 * 60 * 1000)

/* ---------- 自动保存 ---------- */
watch(answers, () => {
  if (loading.value || submitting.value) return
  clearTimeout(saveTimer)
  saveTimer = setTimeout(saveNow, 1200)
})
async function saveNow() {
  if (!exam.value || exam.value.status !== 'in_progress') return
  saving.value = true
  try {
    await api(`/api/exams/${exam.value.id}/answers`, { method: 'PUT', body: { answers: { ...answers } } })
    savedAt.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
    saveFailed.value = false
    return true
  } catch {
    saveFailed.value = true
    return false
  } finally {
    saving.value = false
  }
}

/* ---------- 当前题目 ---------- */
const item = computed(() => flat.value[current.value] || null)
const answeredCount = computed(() => flat.value.filter((it) => answers[String(it.q.id)] != null && answers[String(it.q.id)] !== '').length)
const sectionName = computed(() => {
  const name = item.value ? sections.value[item.value.sectionIndex]?.name : ''
  if (!name) return ''
  // 卷名已含分区名（高项卷如「2023年上半年 案例分析」+ 分区「案例分析」）→ 不重复展示
  if (paper.value?.name && paper.value.name.indexOf(name) >= 0) return ''
  return name
})

const clozeBlanks = computed(() => {
  // 完形：题号 -> 字母
  const map = {}
  if (item.value?.group && /cloze/i.test(item.value.group.gtype || '')) {
    item.value.group.questions.forEach((q) => {
      if (answers[String(q.id)]) map[q.number] = answers[String(q.id)]
    })
  }
  return map
})

const isReadingSplit = computed(() => item.value?.group && ['reading'].includes(item.value.group.gtype))
// 阅读类（含新题型/翻译）：移动端进「材料/题目」双区
const isMatFlow = computed(() => isMatFlowGroup(item.value?.group))
// 选择题阅读组：桌面「材料左 / 选项右」双栏（主观题不双栏，保持整宽堆叠）
const isChoiceReading = computed(() => isChoiceReadingGroup(item.value?.group))

function goto(i) {
  if (i < 0 || i >= flat.value.length) return
  current.value = i
  showCard.value = false
  window.scrollTo({ top: 0 })
  // 阅读双区：切题后题目区回顶（材料区保持原位，正是要避免"滚来滚去"）
  nextTick(() => document.querySelector('.reading-flow .q-pane')?.scrollTo({ top: 0 }))
}
function jumpNumber(number) {
  const idx = flat.value.findIndex((it) => it.q.number === number)
  if (idx >= 0) goto(idx)
}

/* ---------- 键盘 ---------- */
function onKey(e) {
  if (submitting.value || confirmSubmit.value) return
  const tag = (e.target.tagName || '').toLowerCase()
  const typing = tag === 'textarea' || tag === 'input'
  if (typing) return
  const q = item.value?.q
  const letters = ['a', 'b', 'c', 'd', 'e']
  if (q && q.qtype === 'single_choice') {
    const li = letters.indexOf(e.key.toLowerCase())
    const ni = Number(e.key) >= 1 && Number(e.key) <= 5 ? Number(e.key) - 1 : -1
    const idx = li >= 0 ? li : ni
    if (idx >= 0 && q.options && idx < q.options.length) {
      const key = q.options[idx].key
      answers[String(q.id)] = answers[String(q.id)] === key ? null : key
      e.preventDefault()
      return
    }
  }
  if (e.key === 'ArrowRight' || e.key === 'k') { goto(current.value + 1); e.preventDefault() }
  if (e.key === 'ArrowLeft' || e.key === 'j') { goto(current.value - 1); e.preventDefault() }
}

/* ---------- 交卷 ---------- */
async function exitExam() {
  const saved = await saveNow()
  if (saved === false) {
    message.error('进度尚未保存，请重试后退出')
    return
  }
  message.success('进度已保存，回来可继续作答；考试计时仍会继续')
  router.push(`/papers/${paper.value?.subject_code || 'gz199'}`)
}

function askSubmit() {
  saveNow()
  confirmSubmit.value = true
}
async function doSubmit(auto = false) {
  if (submitting.value || !exam.value) return
  submitting.value = true
  confirmSubmit.value = false
  clearTimeout(saveTimer)
  try {
    await api(`/api/exams/${exam.value.id}/submit`, { method: 'POST', body: { answers: { ...answers } } })
    router.replace(`/report/${exam.value.id}`)
  } catch (e) {
    dialog.error({ title: '交卷失败', content: String(e.message || e) })
    submitting.value = false
    if (auto) {
      clearInterval(clockTimer)
      clockTimer = setInterval(tick, 1000)
    }
  }
}

async function boot() {
  try {
    await load()
    tick()
  } catch (e) {
    if (e.status === 401) return
    dialog.error({ title: '加载失败', content: String(e.message || e) })
  }
}

onMounted(async () => {
  window.addEventListener('keydown', onKey)
  clockTimer = setInterval(tick, 1000)
  await boot()
})

// 路由参数变化（同组件复用，如从 /exam/89 切到 /exam/87）：重置状态并重新载入，
// 否则会继续显示上一张卷子（onMounted 只跑一次）。
watch(() => props.paperId, async (val, old) => {
  if (old === undefined || val === old) return
  loading.value = true
  Object.keys(answers).forEach((k) => delete answers[k])
  exam.value = null
  paper.value = null
  flat.value = []
  sections.value = []
  current.value = 0
  flagged.clear()
  await boot()
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  clearInterval(clockTimer)
  clearTimeout(saveTimer)
  saveNow() // 离开页面前兜底保存
})
</script>

<template>
  <div class="exam-page">
    <div v-if="loading" class="loading-center"><n-spin size="large" /></div>

    <template v-else-if="item">
      <!-- 顶栏 -->
      <div class="exam-topbar">
        <button class="exit-btn" @click="exitExam" title="保存并退出" aria-label="保存并退出">‹</button>
        <div class="et-left">
          <b><span class="pn-full">{{ paper.name }}</span><span class="pn-short">{{ paper.source === 'ai' ? 'AI 模拟卷' : `${paper.year} ${subjectLabel(paper.subject_code)}真题` }}</span></b>
          <span class="muted et-section">{{ sectionName }}</span>
        </div>
        <div class="et-right">
          <span class="autosave muted">
            {{ saving ? '保存中…' : savedAt ? `已保存 ${savedAt}` : '自动保存已开启' }}
          </span>
          <span class="countdown" :class="{ urgent, overtime: remainingMs <= 0 }">{{ countdownText }}</span>
          <span class="progress muted">{{ answeredCount }}/{{ flat.length }}</span>
          <n-button type="primary" :loading="submitting" @click="askSubmit">交卷</n-button>
        </div>
      </div>

      <div class="exam-progress-line">
        <span>{{ sectionName }}</span>
        <span role="status" :class="{ 'save-failed': saveFailed }">{{ saveFailed ? '保存失败，请重试' : saving ? '保存中' : savedAt ? '已保存' : '自动保存' }}</span>
      </div>
      <div class="exam-body">
        <!-- 顶部信息行：左＝分区说明，右＝答题卡（桌面默认收成一枚按钮，点开向下弹出题号网格）；
             移动端答题卡仍是底部抽屉（见 .card-fab / .anscard-close） -->
        <div class="exam-head-row">
          <div v-if="sections[item.sectionIndex]?.instructions" class="section-instr muted">
            {{ sections[item.sectionIndex].instructions }}
          </div>
          <aside class="anscard-pane" :class="{ open: showCard }">
            <button type="button" class="anscard-head" :aria-expanded="showCard" @click="showCard = !showCard">
              <span class="ah-title">答题卡</span>
              <span class="ah-prog">已答 {{ answeredCount }}/{{ flat.length }}</span>
              <span class="ah-caret" :class="{ open: showCard }">▾</span>
            </button>
            <div class="anscard-close" @click="showCard = false">收起 ✕</div>
            <div class="anscard-body">
              <template v-for="(sec, si) in sections" :key="sec.id">
                <div class="section-title">{{ sec.name }}</div>
                <div class="anscard">
                  <template v-for="(it, idx) in flat" :key="it.q.id">
                    <div v-if="it.sectionIndex === si" class="cell"
                      :class="{ answered: answers[String(it.q.id)] != null && answers[String(it.q.id)] !== '', current: idx === current }"
                      @click="goto(idx)">{{ it.q.number }}<i v-if="flagged.has(String(it.q.id))" class="flag-dot"></i></div>
                  </template>
                </div>
              </template>
              <div class="muted anscard-legend">深色＝已作答 · 橙框＝当前题 · 红点＝已标记</div>
            </div>
          </aside>
        </div>

        <!-- 题目区 -->
        <div class="q-area">
          <!-- 阅读题：桌面双栏（选择题）/ 移动端上下双区（题区自适应、材料吃剩余；新题型仅移动端双区） -->
          <div :class="[isMatFlow ? 'reading-flow fit' : '', isChoiceReading ? 'desk-2col' : '', isReadingSplit ? 'split reading-split' : '']"
            :style="isMatFlow ? '--rf-chrome: 275px; --rf-desk-chrome: 170px' : null">
            <!-- 共享材料 -->
            <div v-if="item.group" class="material-pane">
              <GroupMaterial :key="item.group.id" :group="item.group" :blanks="clozeBlanks"
                :current-number="item.q.number" @jump="jumpNumber" />
            </div>
            <!-- 题目 -->
            <div class="q-pane">
              <QuestionItem :q="item.q" v-model="answers[String(item.q.id)]"
                :shared-options="item.group?.options" />
              <div class="q-nav">
                <span class="qn-left">
                  <n-button quaternary :type="isFlagged ? 'warning' : 'default'" @click="toggleFlag">
                    <AppIcon name="flag" :size="14" style="margin-right:4px" />{{ isFlagged ? '已标记' : '标记' }}
                  </n-button>
                  <n-button quaternary :disabled="current === 0" @click="goto(current - 1)">← 上一题</n-button>
                </span>
                <span class="kbd-hint">
                  <kbd>A</kbd>-<kbd>E</kbd> 选题 · <kbd>←</kbd><kbd>→</kbd> 切题
                </span>
                <n-button type="primary" ghost :disabled="current === flat.length - 1" @click="goto(current + 1)">
                  下一题 →
                </n-button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 交卷确认 -->
      <n-modal v-model:show="confirmSubmit" preset="dialog" title="确认交卷？"
        :content="`还有 ${flat.length - answeredCount} 题未作答，交卷后立即出分。`"
        positive-text="交卷" negative-text="继续作答" @positive-click="doSubmit()" />

      <div v-if="showCard" class="card-backdrop" @click="showCard = false"></div>
      <!-- 移动端答题卡浮钮 -->
      <button class="card-fab" @click="showCard = !showCard">
        答题卡 {{ answeredCount }}/{{ flat.length }}
      </button>
    </template>
  </div>
</template>

<style scoped>
.exam-page { min-height: 100vh; background: var(--card); }
.loading-center { display: flex; justify-content: center; padding-top: 120px; }
.anscard .cell { position: relative; }
.flag-dot { position: absolute; top: 2px; right: 2px; width: 6px; height: 6px; border-radius: 50%; background: var(--bad); }
.qn-left { display: flex; align-items: center; gap: 6px; min-width: 0; }
.exam-topbar { position: sticky; top: 0; z-index: 15; display: flex; align-items: center; gap: 12px;
  padding: 10px 20px; background: var(--card); border-bottom: 1px solid var(--line-soft); }
.exit-btn { width: 44px; height: 44px; border: 1px solid var(--line); border-radius: var(--r-btn);
  background: var(--card); color: var(--t2); font-size: 24px; cursor: pointer; flex: none; }
.exit-btn:hover { border-color: var(--blue); color: var(--blue); }
.et-left { display: flex; align-items: baseline; gap: 10px; min-width: 0; flex: 1; }
.et-left b { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pn-short { display: none; }
.et-section { font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.et-right { display: flex; align-items: center; gap: 14px; flex: none; }
.countdown { font-variant-numeric: tabular-nums; font-weight: 700; font-size: 16px; white-space: nowrap; }
.countdown.urgent, .countdown.overtime, .save-failed { color: var(--bad); }
.autosave { font-size: 12px; }
.progress { font-size: 13px; font-variant-numeric: tabular-nums; white-space: nowrap; }
.exam-progress-line { display: none; }
.exam-body { display: block; max-width: 1440px; margin: 0 auto; padding: 20px 20px 16px; }
/* 顶部信息行：左＝分区说明（吃满剩余宽），右＝答题卡（收成一枚胶囊按钮） */
.exam-head-row { display: flex; align-items: flex-start; gap: 12px; margin-bottom: 14px; }
.section-instr { flex: 1; min-width: 0; font-size: 13px; padding: 8px 12px; background: var(--bg);
  border-radius: var(--r-btn); margin: 0; }
.material-pane, .q-pane, .q-area { min-width: 0; }
.reading-split { align-items: stretch; }
.q-nav { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 18px; }

/* 答题卡：桌面收成右侧胶囊；点开向下弹出题号网格浮层（不挤压正文高度）
   margin-left:auto 保证该分区没有 instructions 时也靠右（否则会贴左边，浮层错位） */
.anscard-pane { position: relative; flex: none; margin-left: auto; border: 1px solid var(--line);
  border-radius: var(--r-btn); background: var(--bg); }
.anscard-head { display: flex; align-items: center; gap: 8px; min-height: 38px;
  padding: 0 12px; border: none; border-radius: var(--r-btn); background: transparent; cursor: pointer;
  font-size: 13px; color: var(--t1); text-align: left; white-space: nowrap; }
.anscard-head:hover { background: var(--card-hover); }
.ah-title { font-weight: 700; flex: none; }
.ah-prog { color: var(--t3); font-size: 13px; font-variant-numeric: tabular-nums; }
.ah-caret { color: var(--t3); font-size: 12px; transition: transform .18s ease; }
.ah-caret.open { transform: rotate(180deg); }
.anscard-body { display: none; position: absolute; right: 0; top: calc(100% + 6px); z-index: 30;
  width: 460px; max-width: 72vw; padding: 10px 14px 14px; max-height: 62dvh; overflow: auto;
  border: 1px solid var(--line); border-radius: var(--r-card); background: var(--card);
  box-shadow: var(--shadow-pop); }
.anscard-pane.open { z-index: 31; }
.anscard-pane.open .anscard-body { display: block; }
.anscard-legend { font-size: 12px; margin-top: 12px; }
.anscard-title, .anscard-close, .card-fab, .card-backdrop { display: none; }
@media (max-width: 980px) {
  .exam-body { padding: 14px; padding-bottom: 150px; }
  .exam-head-row { display: block; margin-bottom: 0; }
  .section-instr { margin-bottom: 12px; }
  .anscard-pane { position: fixed; left: 0; right: 0; bottom: 0; top: auto; z-index: 50; margin: 0;
    max-height: 68dvh; border-radius: 12px 12px 0 0; padding-bottom: calc(20px + env(safe-area-inset-bottom));
    transform: translateY(110%); visibility: hidden; pointer-events: none; transition: transform .2s ease;
    overflow: auto; background: var(--bg); }
  .anscard-pane.open { transform: translateY(0); visibility: visible; pointer-events: auto; }
  .anscard-head { display: none; }
  .anscard-body { display: block; position: static; right: auto; top: auto; width: auto;
    max-height: none; overflow: visible; border-top: none; padding: 14px; box-shadow: none;
    border: none; background: transparent; }
  .anscard-close { display: block; text-align: right; font-size: 14px; color: var(--blue);
    padding: 12px 14px 0; cursor: pointer; }
  .card-backdrop { display: block; position: fixed; inset: 0; background: rgba(0,0,0,.35); z-index: 49; }
  .card-fab { display: block; position: fixed; right: 14px; bottom: calc(80px + env(safe-area-inset-bottom));
    z-index: 25; min-height: 44px; border: none; border-radius: var(--r-btn); padding: 10px 16px;
    background: var(--blue); color: #fff; font-size: 14px; cursor: pointer; }
  .q-nav { position: fixed; left: 0; right: 0; bottom: 0; z-index: 20;
    background: var(--card); padding: 10px 14px calc(10px + env(safe-area-inset-bottom));
    border-top: 1px solid var(--line-soft); margin: 0; }
  .q-nav .n-button { flex: 1; min-height: 44px; }
  .q-nav .kbd-hint { display: none; }
}
@media (max-width: 768px) {
  .exam-topbar { padding: 8px 12px; gap: 8px; }
  .et-left { min-width: 0; }
  .et-left b { font-size: 14px; }
  .pn-full, .et-section, .autosave, .progress { display: none; }
  .pn-short { display: inline; }
  .countdown { font-size: 16px; }
  .et-right { gap: 8px; }
  .et-right .n-button { min-height: 44px; }
  .exam-progress-line { display: flex; justify-content: space-between; gap: 12px; padding: 8px 14px;
    color: var(--t2); font-size: 12px; border-bottom: 1px solid var(--line-soft); }
}
</style>
