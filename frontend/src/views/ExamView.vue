<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NCheckbox, NModal, NSpin, useDialog, useMessage } from 'naive-ui'
import { api } from '../api'
import QuestionItem from '../components/QuestionItem.vue'
import AppIcon from '../components/AppIcon.vue'
import GroupMaterial from '../components/GroupMaterial.vue'
import { isMatFlowGroup, isChoiceReadingGroup } from '../matflow'
import { isObjective } from '../qtype'
import { paperShortTitle } from '../track.js'

const props = defineProps({ paperId: { type: String, required: true } })
const route = useRoute()
const router = useRouter()
const dialog = useDialog()
const message = useMessage()

const loading = ref(true)
const exam = ref(null)
const paper = ref(null)
const answers = reactive({}) // qid(str) -> answer
const sections = ref([])
const current = ref(0)
const saving = ref(false)
const saveFailed = ref(false)
const savedAt = ref('')
const submitting = ref(false)
const confirmSubmit = ref(false)
const showCard = ref(false) // 移动端答题卡抽屉

/* ---------- 选做题池（高项案例/论文：候选题里选 N 道作答） ---------- */
const selection = ref({})     // {sectionId: [unitKey]}
const choiceOpen = ref(false)
const choiceSecId = ref(null)
const choicePicks = ref([])

/** 默认选法：服务端已按「默认选前 N 个」标好 selected；没标则取前 N 个 */
function defaultSelection(secs) {
  const sel = {}
  for (const sec of secs || []) {
    if (!sec.choose_count || !sec.units?.length) continue
    const marked = sec.units.filter((u) => u.selected).map((u) => u.key)
    sel[sec.id] = marked.length ? marked : sec.units.slice(0, sec.choose_count).map((u) => u.key)
  }
  return sel
}

const secById = computed(() => {
  const m = {}
  for (const s of paper.value?.sections || []) m[s.id] = s
  return m
})

/** 该块是否属于当前选中的候选单元 */
function unitAllowed(sec, block) {
  if (!sec.choose_count || !sec.units?.length) return true
  const picked = selection.value[sec.id]
  if (!picked || !picked.length) return true
  const key = block.unit?.key
  if (!key) return true
  return picked.includes(key)
}

/** 生效的分区（未选中的候选块不出现） */
const visibleSections = computed(() =>
  (paper.value?.sections || []).map((sec) => ({
    ...sec,
    blocks: (sec.blocks || []).filter((b) => unitAllowed(sec, b)),
  })),
)

const choiceSections = computed(() =>
  (paper.value?.sections || []).filter((s) => s.choose_count && s.units?.length),
)
const choiceSection = computed(() => secById.value[choiceSecId.value] || null)
const choiceLimit = computed(() => choiceSection.value?.choose_count || 1)
const choicePickedCount = computed(() => choicePicks.value.length)

function openChoice(secId) {
  choiceSecId.value = secId
  choicePicks.value = [...(selection.value[secId] || [])]
  choiceOpen.value = true
}
function togglePick(key) {
  const arr = choicePicks.value
  const i = arr.indexOf(key)
  if (i >= 0) { arr.splice(i, 1); return }
  if (arr.length >= choiceLimit.value) {
    message.warning(`本部分最多选 ${choiceLimit.value} 道`)
    return
  }
  arr.push(key)
}
async function confirmChoice() {
  const secId = choiceSecId.value
  selection.value = { ...selection.value, [secId]: [...choicePicks.value] }
  choiceOpen.value = false
  await persistSelection()
}
/** 保存选择并重新拉卷（服务端会按新选择裁剪题目） */
async function persistSelection() {
  if (!exam.value || exam.value.status !== 'in_progress') return
  try {
    await api(`/api/exams/${exam.value.id}/answers`, {
      method: 'PUT',
      body: { answers: { ...answers }, chosen_units: choicePayload() },
    })
    const data = await api(`/api/exams/${exam.value.id}`)
    paper.value = data.paper
    const idx = flat.value.findIndex((it) => !answers[String(it.q.id)])
    current.value = idx >= 0 ? idx : 0
    savedAt.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
  } catch (e) {
    message.error(String(e.message || e))
  }
}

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
  selection.value = defaultSelection(data.paper.sections)
  serverOffset = Date.now() - new Date(data.exam.server_now).getTime()

  flagged.clear()
  loadFlags()
  Object.assign(answers, data.answers || {})
  const firstUnanswered = flat.value.findIndex((it) => !answers[String(it.q.id)])
  current.value = firstUnanswered >= 0 ? firstUnanswered : 0
  loading.value = false
}

/** 当前生效的题目序列（选做题池只含选中的候选） */
const flat = computed(() => {
  const list = []
  visibleSections.value.forEach((sec, si) => {
    sec.blocks.forEach((b) => {
      if (b.kind === 'group') {
        b.group.questions.forEach((q) => list.push({ q, group: b.group, sectionIndex: si }))
      } else {
        list.push({ q: b.question, group: null, sectionIndex: si })
      }
    })
  })
  return list
})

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
    await api(`/api/exams/${exam.value.id}/answers`, {
      method: 'PUT',
      body: { answers: { ...answers }, chosen_units: choicePayload() },
    })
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

/** 选做题选择（服务端按此裁剪题目） */
function choicePayload() {
  const payload = {}
  for (const [k, v] of Object.entries(selection.value)) if (v?.length) payload[k] = v
  return payload
}

/* ---------- 当前题目 ---------- */
const item = computed(() => flat.value[current.value] || null)
const answeredCount = computed(() => flat.value.filter((it) => answers[String(it.q.id)] != null && answers[String(it.q.id)] !== '').length)
/** 当前题是否客观题：主观题（案例/论文）没有选项，键盘 A-E 不生效，底部提示就不该写「A-E 选题」 */
const curObjective = computed(() => { const q = item.value?.q; return !q || isObjective(q.qtype) })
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
  const qt = q?.qtype
  const isMulti = qt === 'multi_choice' || qt === 'uncertain'
  const isObj = isObjective(qt)
  if (q && isObj) {
    const li = letters.indexOf(e.key.toLowerCase())
    const ni = Number(e.key) >= 1 && Number(e.key) <= 5 ? Number(e.key) - 1 : -1
    const idx = li >= 0 ? li : ni
    if (idx >= 0 && q.options && idx < q.options.length) {
      const key = q.options[idx].key
      const id = String(q.id)
      if (isMulti) {
        // 多选/不定项：字母键切换勾选（模考不自动提交，交卷统一判）
        const cur = Array.isArray(answers[id]) ? [...answers[id]] : []
        const at = cur.indexOf(key)
        if (at >= 0) cur.splice(at, 1)
        else cur.push(key)
        answers[id] = cur.sort()
      } else {
        answers[id] = answers[id] === key ? null : key
      }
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
    await api(`/api/exams/${exam.value.id}/submit`, {
      method: 'POST',
      body: { answers: { ...answers }, chosen_units: choicePayload() },
    })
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
  sections.value = []
  selection.value = {}
  // 选做弹窗也要重置：它的候选项属于上一张卷的分区。
  // 换卷后继续开着 → 标题空（「选择作答题目（）」）、底部计数错乱（「已选 3/1」）。
  choiceOpen.value = false
  choiceSecId.value = null
  choicePicks.value = []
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
          <b><span class="pn-full">{{ paper.name }}</span><span class="pn-short">{{ paperShortTitle(paper) }}</span></b>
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
        <!-- 选做题池提示条（高项案例/论文：候选题里选 N 道作答） -->
        <div v-if="choiceSections.length" class="choice-bar">
          <div v-for="sec in choiceSections" :key="sec.id" class="choice-item">
            <span class="ci-text">{{ sec.choice_note || `本部分从 ${sec.units.length} 道候选中选 ${sec.choose_count} 道作答` }}</span>
            <n-button size="small" quaternary @click="openChoice(sec.id)">
              {{ (selection[sec.id]?.length || 0) }}/{{ sec.choose_count }} · 选择
            </n-button>
          </div>
        </div>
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
              <template v-for="(sec, si) in visibleSections" :key="sec.id">
                <div class="section-title">{{ sec.name }}</div>
                <div class="anscard">
                  <template v-for="(it, idx) in flat" :key="it.q.id">
                    <div v-if="it.sectionIndex === si" class="cell"
                      :class="{ answered: answers[String(it.q.id)] != null && answers[String(it.q.id)] !== '', current: idx === current }"
                      @click="goto(idx)">{{ it.q.pos ?? it.q.number }}<i v-if="flagged.has(String(it.q.id))" class="flag-dot"></i></div>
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
                  <template v-if="curObjective"><kbd>A</kbd>-<kbd>E</kbd> 选题 · </template><kbd>←</kbd><kbd>→</kbd> 切题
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
      <n-modal v-model:show="confirmSubmit" preset="card" title="确认交卷？" class="modal-w-sm">
        <div class="confirm-body">
          <p class="confirm-line">
            共 <b>{{ flat.length }}</b> 题，已作答 <b>{{ answeredCount }}</b> 题。
          </p>
          <p v-if="flat.length - answeredCount > 0" class="confirm-line warn">
            还有 <b>{{ flat.length - answeredCount }}</b> 题未作答，未作答按 0 分计。
          </p>
          <p v-else class="confirm-line ok">全部作答完成，交卷后立即出分。</p>
        </div>
        <template #footer>
          <div class="modal-actions">
            <n-button @click="confirmSubmit = false">继续作答</n-button>
            <n-button type="primary" :loading="submitting" @click="doSubmit()">确认交卷</n-button>
          </div>
        </template>
      </n-modal>

      <!-- 选做题候选选择 -->
      <n-modal v-model:show="choiceOpen" preset="card" class="modal-w-md modal-scroll"
        :title="`选择作答题目（${choiceSection?.name || ''}）`">
        <div v-if="choiceSection" class="choice-modal">
          <p class="choice-note">{{ choiceSection.choice_note }}</p>
          <!-- 选做题候选：整行可点。
               原先用 <label> 包着 naive-ui 的 checkbox（它渲染成 div，不是原生 input）
               → 浏览器的 label→控件隐式关联不成立 → 点整行（标题/预览/分值）没反应，
               只能点那个 16px 的小方框；软考案例/论文选做在手机上等于「选不动」。
               现在整行是 button，checkbox 只作纯展示。 -->
          <button v-for="u in choiceSection.units" :key="u.key" type="button" class="choice-row"
            :class="{ picked: choicePicks.includes(u.key), disabled: !choicePicks.includes(u.key) && choicePickedCount >= choiceLimit }"
            :aria-pressed="choicePicks.includes(u.key)" @click="togglePick(u.key)">
            <n-checkbox :checked="choicePicks.includes(u.key)" :pointer-events="none" />
            <span class="cr-main">
              <span class="cr-title">{{ u.title }}</span>
              <span v-if="u.preview" class="cr-preview muted">{{ u.preview }}</span>
            </span>
            <span class="cr-score muted">{{ u.score }} 分 · {{ u.count }} 小问</span>
          </button>
        </div>
        <template #footer>
          <div class="modal-actions">
            <span class="choice-count muted">已选 {{ choicePickedCount }}/{{ choiceLimit }}</span>
            <n-button @click="choiceOpen = false">取消</n-button>
            <n-button type="primary" :disabled="choicePickedCount === 0" @click="confirmChoice">确定</n-button>
          </div>
        </template>
      </n-modal>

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
.confirm-body { display: grid; gap: 6px; }
.confirm-line { margin: 0; font-size: 13.5px; line-height: 1.75; color: var(--t2); }
.confirm-line b { color: var(--t1); font-variant-numeric: tabular-nums; }
.confirm-line.warn { color: var(--warn-ink); }
.confirm-line.warn b { color: var(--warn-ink); }
.confirm-line.ok { color: var(--ok-ink); }
.anscard .cell { position: relative; }
.flag-dot { position: absolute; top: 2px; right: 2px; width: 6px; height: 6px; border-radius: 50%; background: var(--bad); }
.qn-left { display: flex; align-items: center; gap: 6px; min-width: 0; }
/* 选做题池提示条 */
.choice-bar { display: flex; flex-direction: column; gap: 8px; margin-bottom: 12px; }
.choice-item { display: flex; align-items: center; gap: 12px; flex-wrap: wrap;
  padding: 10px 12px; background: var(--blue-bg); border: 1px solid var(--blue-line);
  border-radius: var(--r-btn); }
.ci-text { flex: 1; min-width: 200px; font-size: 13px; color: var(--blue-deep); line-height: 1.6; }
.choice-item :deep(.n-button) { min-height: 32px; color: var(--blue-deep); }
/* 候选选择弹窗 */
.choice-modal { display: grid; gap: 8px; }
.choice-note { margin: 0 0 4px; font-size: 13px; line-height: 1.7; color: var(--t2); }
/* 整行是 <button>：需要显式重置按钮默认样式（按钮才有整行可点的语义） */
.choice-row { display: flex; align-items: center; gap: 10px; padding: 10px 12px; width: 100%;
  border: 1px solid var(--line); border-radius: var(--r-btn); cursor: pointer; transition: all .15s ease;
  background: var(--card); text-align: left; font-family: inherit; color: inherit; }
.choice-row:hover { border-color: var(--blue-line); }
.choice-row.picked { border-color: var(--blue); background: var(--blue-bg); }
.choice-row.disabled { opacity: .5; cursor: not-allowed; }
.cr-main { flex: 1; min-width: 0; display: grid; gap: 2px; }
.cr-title { font-size: 14px; color: var(--t1); overflow-wrap: anywhere; }
.cr-preview { font-size: 12px; line-height: 1.55; overflow-wrap: anywhere; }
.cr-score { font-size: 12px; white-space: nowrap; }
.choice-count { margin-right: auto; font-size: 13px; }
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
  /* 抽屉必须**压过**自己的遮罩（.card-backdrop z=49）。
     桌面态的 `.anscard-pane.open { z-index: 31 }` 特指度更高，会把这里的 50 顶掉 →
     手机上抽屉被遮罩盖住，点格子点不动。 */
  .anscard-pane.open { z-index: 50; transform: translateY(0); visibility: visible; pointer-events: auto; }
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
  /* 选做题池：手机上说明文字与按钮各占一行，按钮做足触摸高度 */
  .choice-item { flex-direction: column; align-items: stretch; gap: 8px; }
  .choice-item :deep(.n-button) { min-height: 44px; width: 100%; }
  .ci-text { min-width: 0; }
  .choice-row { padding: 12px; }
  .cr-score { font-size: 12px; }
}
</style>
