<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { NButton, NEmpty, NSelect, NSpin, NTag } from 'naive-ui'
import { api } from '../api'
import { recall, remember } from '../memory'
import { getTrack, has, subjectShort, subjectsForTrack, trackCfg } from '../track.js'
import { watchTrack } from '../composables/useTrack'
import HistoryView from './HistoryView.vue'
import AiPaperGen from './AiPaperGen.vue'
import BreakableText from '../components/BreakableText.vue'

// embedded=true 时作为「练习」页的真题模考页签嵌入：不渲染页面壳与自身页签，固定显示模考内容
const props = defineProps({
  subject: { type: String, default: '' },
  embedded: { type: Boolean, default: false },
})
const route = useRoute()

const loading = ref(true)
const loadError = ref('')
const allPapers = ref({})
const subjectList = ref([]) // 当前考试类别下的科目（含 track 过滤）
// 无参数进入时恢复上次科目；有参数（首页跳转）优先
const subject = ref(props.subject || recall('papers_subject', '') || '')
const year = ref(null)
// 页内页签：模考（选卷开考）/ AI 模拟卷 / 模考记录（历史成绩），支持 ?tab=ai|record 深链
const pageTab = ref(props.embedded ? 'mock' : (['record', 'ai'].includes(route.query.tab) ? route.query.tab : 'mock'))
// 独立页内 query 变化时同步页签（如记录页空态「去模考」）
watch(() => route.query.tab, (t) => {
  if (!props.embedded) pageTab.value = ['record', 'ai'].includes(t) ? t : 'mock'
})
// 未开启 AI 出卷的域：深链 ?tab=ai 回落到真题模考（否则会看到空白的 AI 面板）
watch(() => has('ai_paper_gen'), (on) => {
  if (!on && pageTab.value === 'ai') pageTab.value = 'mock'
}, { immediate: true })

const subjectName = (c) => subjectShort(c, subjectList.value.find((x) => x.code === c)?.name)
const years = computed(() => {
  const set = [...new Set((allPapers.value[subject.value] || []).map((p) => p.year))]
  return set.sort((a, b) => b - a)
})
const paper = computed(() =>
  (allPapers.value[subject.value] || []).find((p) => p.year === year.value) || null
)
// 高项等考试域一年多批次卷：选中年份渲染全部卷卡
const yearPapers = computed(() =>
  (allPapers.value[subject.value] || []).filter((p) => p.year === year.value)
)
/** 试卷分块（块由卷名关键词判定，chips 过滤）——各域在 track.js 配置里声明 */
const paperBlocks = computed(() => trackCfg(getTrack()).paperBlocks || [])
const blockTab = ref('') // '' 全部
function blockOf(name) {
  const n = name || ''
  for (const b of paperBlocks.value) {
    if ((b.match || [b.key]).some((k) => n.indexOf(k) >= 0)) return b.key
  }
  return ''
}
const yearPapersFiltered = computed(() =>
  blockTab.value ? yearPapers.value.filter((p) => blockOf(p.name) === blockTab.value) : yearPapers.value
)
/** 各分块在所选年份的卷数 */
const blockCounts = computed(() => {
  const m = {}
  for (const b of paperBlocks.value) {
    m[b.key] = yearPapers.value.filter((p) => blockOf(p.name) === b.key).length
  }
  return m
})
/** 只显示**该年真有卷**的分块：空块（0 卷）纯噪音，点进去还是空页 */
const visibleBlocks = computed(() => paperBlocks.value.filter((b) => blockCounts.value[b.key] > 0))
// 切年份后原分块可能已空 → 回落「全部」
watch([year, visibleBlocks], () => {
  if (blockTab.value && !visibleBlocks.value.some((b) => b.key === blockTab.value)) blockTab.value = ''
})

const subjectOptions = computed(() =>
  subjectList.value.map((x) => ({ label: subjectName(x.code), value: x.code }))
)

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    const subs = subjectsForTrack(await api('/api/subjects'))
    subjectList.value = subs
    const pairs = await Promise.all(subs.map((x) => api(`/api/papers?subject=${x.code}`)))
    const map = {}
    subs.forEach((x, i) => { map[x.code] = pairs[i] })
    allPapers.value = map
    // 上次选的科目属于别的域（memory.js 已按域隔离，这里只做兜底校验）
    const remembered = recall('papers_subject', '')
    // **路由带的 subject 也要过域校验**：切域后 props.subject 仍是上一个域的科目码
    // （首页「整卷模考」/报告页「返回试卷列表」都会带它）→ 不校验的话
    // subject 指向一个当前域没有的科目 → paper 为 null → 整页空白。
    const propsOk = props.subject && map[props.subject]?.length
    const rememberedOk = remembered && subs.some((x) => x.code === remembered)
    if (!subject.value || !map[subject.value]?.length) {
      subject.value = (propsOk ? props.subject : '') || (rememberedOk ? remembered : '') || subs[0]?.code || ''
    }
    if (!year.value || !years.value.includes(year.value)) {
      year.value = years.value[0] // 最新一年
    }
  } catch (e) {
    if (e.status !== 401) loadError.value = e.message
  } finally {
    loading.value = false
  }
}

/** 选科目：切科目 → 年份跟着回到该科目最新年 + 记住选择。 */
function pick(c) {
  if (!c) return
  subject.value = c
  remember('papers_subject', c)
  const list = allPapers.value[c] || []
  // 该科目一卷都没有 → 年份清空（否则会留着旧科目的年份，列表区报「该年暂无收录」）
  year.value = (list[0] || {}).year ?? null
}
/**
 * 下拉切科目。
 *
 * **不能早退 `c === subject.value`**：模板同时写了 `v-model:value` 与
 * `@update:value`，Vue 把两个处理器合并成数组且 **v-model 的赋值在前**
 * （编译产物：`onUpdate:value: [$event => subject = $event, onSubjectChange]`），
 * 所以到这里时 subject.value 已经是新值 → 早退 → pick() 永不执行 →
 * 年份停在旧科目的年份 → 列表整片空白。
 * 所以这里直接以「科目是否真的变了」为准，并且不依赖执行顺序。
 */
function onSubjectChange(c) {
  if (!c) return
  // v-model 已先把 subject 改成新值 → 不能用 `c === subject.value` 判断「有没有变」
  if (c === subject.value && year.value && years.value.includes(year.value)) return
  pick(c)
}

// 路由参数变化（/papers/xingce → /papers/shenlun）：同一组件复用，onMounted 不再触发 → 手动切科目
watch(() => props.subject, (c) => {
  if (!c || c === subject.value) return
  if (!allPapers.value[c]?.length) return
  pick(c)
})

onMounted(async () => {
  await load()
  if (props.subject && allPapers.value[props.subject]?.length) {
    subject.value = props.subject
  } else if (subject.value && allPapers.value[subject.value]?.length) {
    year.value = (allPapers.value[subject.value][0] || {}).year ?? null
  } else {
    pick(subjectList.value[0]?.code || 'gz199')  // 默认第一个科目最新年
  }
})

// 切换考试体系 → 科目/年份/分块全部重置并重拉（卷子属于当前体系）
watchTrack(() => {
  subject.value = ''
  year.value = null
  blockTab.value = ''
  load()
})
const yearOptions = computed(() => years.value.map((y) => ({ label: `${y} 年`, value: y })))

/** 试卷性质徽标：真题 / 模拟卷 / 押题卷 / 练习卷。
 *
 *  判据 = 卷名是否以年份开头（真题卷名都以年份开头：「2017年下半年 综合知识」、
 *  「2025年上海市公务员…《行测》题」；模拟 / 押题 / 章节练习卷没有年份前缀）。
 *  跟 track.js 的 paperShortTitle 同一口径 —— 之前这些卷被标成「2026 高项真题」，
 *  年份是编的、性质也标错了。
 */
function paperKind(name) {
  const n = name || ''
  if (/^\d{4}/.test(n)) return { text: '真题', cls: 'k-real' }
  if (n.indexOf('模拟') >= 0) return { text: '模拟卷', cls: 'k-mock' }
  if (n.indexOf('押题') >= 0) return { text: '押题卷', cls: 'k-mock' }
  if (n.indexOf('练习') >= 0) return { text: '练习卷', cls: 'k-mock' }
  return { text: '试卷', cls: 'k-mock' }
}
</script>

<template>
  <div :class="embedded ? '' : 'page'">
    <!-- 页签：真题模考 / AI 模拟卷 / 模考记录（嵌入模式下由父级「练习」页接管） -->
    <div v-if="!embedded" class="page-seg" role="group" aria-label="真题模考板块">
      <n-button size="small" :aria-pressed="pageTab === 'mock'" :type="pageTab === 'mock' ? 'primary' : 'default'" @click="pageTab = 'mock'">真题模考</n-button>
      <n-button v-if="has('ai_paper_gen')" size="small" :aria-pressed="pageTab === 'ai'" :type="pageTab === 'ai' ? 'primary' : 'default'" @click="pageTab = 'ai'">AI 模拟卷</n-button>
      <n-button size="small" :aria-pressed="pageTab === 'record'" :type="pageTab === 'record' ? 'primary' : 'default'" @click="pageTab = 'record'">模考记录</n-button>
    </div>

    <!-- 模考记录：整块复用记录页 -->
    <HistoryView v-if="pageTab === 'record'" embedded />
    <!-- AI 模拟卷：出卷 + 任务列表 -->
    <AiPaperGen v-else-if="pageTab === 'ai'" />

    <template v-else>
      <!-- 筛选：科目 + 年份（各域多科目，统一用下拉：省掉一整段按钮网格，首屏留给卷卡） -->
      <div class="filter-row">
        <div class="filter-field">
          <span>科目</span>
          <n-select v-model:value="subject" aria-label="模考科目" :input-props="{ 'aria-label': '模考科目' }"
            :disabled="loading" :options="subjectOptions" @update:value="onSubjectChange" />
        </div>
        <div class="filter-field">
          <span>年份</span>
          <n-select v-model:value="year" aria-label="试卷年份" :input-props="{ 'aria-label': '试卷年份' }"
            :disabled="loading || !years.length" :options="yearOptions" placeholder="选择年份" />
        </div>
      </div>

      <div v-if="loading" style="display:flex;justify-content:center;padding:80px 0"><n-spin size="large" /></div>
      <div v-else-if="loadError" class="error-state" role="alert">{{ loadError }} <n-button @click="load">重试试卷加载</n-button></div>

      <template v-else-if="subject && paper">
        <!-- 分块筛选：只列该年真有卷的块（空块是噪音），只有一个块时不占行 -->
        <div v-if="visibleBlocks.length > 1" class="block-tabs" role="group" aria-label="试卷分块">
          <n-button size="small" :type="blockTab === '' ? 'primary' : 'default'" @click="blockTab = ''">全部（{{ yearPapers.length }}）</n-button>
          <n-button v-for="b in visibleBlocks" :key="b.key" size="small" :type="blockTab === b.key ? 'primary' : 'default'" @click="blockTab = b.key">
            {{ b.label }}（{{ blockCounts[b.key] }}）
          </n-button>
        </div>
        <!-- 选中年份的试卷卡：考研一年一套，高项一年多批次，全部渲染 -->
        <div v-if="!yearPapersFiltered.length" class="muted empty-hint">
          {{ year }} 年该考试块暂无收录试卷（源卷录入进度所限），可切换年份或考试块。
        </div>
        <div v-else class="paper-list">
          <div v-for="hp in yearPapersFiltered" :key="hp.id" class="paper-card panel">
            <div class="pc-head">
              <span class="pc-kind" :class="paperKind(hp.name).cls">{{ paperKind(hp.name).text }}</span>
              <div class="pc-name"><BreakableText :text="hp.name" /></div>
            </div>
            <div class="pc-meta muted">
              <span>{{ hp.total_score }} 分</span>
              <span>{{ hp.duration_minutes }} 分钟</span>
              <template v-if="hp.choice">
                <span>候选 {{ hp.choice.units }} 道{{ hp.choice.block }}（选 {{ hp.choice.choose }} 道）</span>
              </template>
              <template v-else>
                <span>{{ hp.question_count ?? '—' }} 题</span>
              </template>
              <n-tag v-if="hp.incomplete" size="tiny" type="warning" :bordered="false">源卷收录不全</n-tag>
            </div>
            <!-- 收录不全时把「实际收录到多少分」说出来，否则「75 分」与实际题数对不上，
                 用户做完发现分母不是 75，会以为平台算错 -->
            <div v-if="hp.incomplete && hp.score_got" class="pc-got muted">
              实际收录 {{ hp.score_got }} 分（满分 {{ hp.total_score }} 分）
            </div>
            <!-- 用户状态徽章：考没考过、能不能接着做，一眼看到（不用点进去才知道） -->
            <div v-if="hp.in_progress || hp.best_score != null" class="pc-status">
              <n-tag v-if="hp.in_progress" size="small" type="warning" :bordered="false">进行中 · 可续答</n-tag>
              <n-tag v-if="hp.best_score != null" size="small" type="success" :bordered="false">
                最高 {{ hp.best_score }}<template v-if="hp.best_total"> / {{ hp.best_total }}</template>
              </n-tag>
              <span v-if="hp.attempts > 1" class="muted pc-tries">已考 {{ hp.attempts }} 次</span>
            </div>
            <n-button type="primary" size="large" class="pc-go"
              @click="$router.push(`/exam/${hp.id}`)">
              {{ hp.in_progress ? '继续模考' : '开始模考' }}
            </n-button>
          </div>
        </div>
        <p class="muted foot-hint">断点续答：中途退出自动保存，回来继续</p>
        <!-- 各域考试说明（软考一年两考 / 批次卷说明） -->
        <p v-if="paperBlocks.length && trackCfg(getTrack()).papersNote" class="muted papers-note">
          {{ trackCfg(getTrack()).papersNote }}
        </p>
      </template>

      <n-empty v-else :description="subject ? '该科目暂无可用试卷' : '请选择科目'" style="margin:60px 0" />
    </template>
  </div>
</template>

<style scoped>
/* 筛选行：科目 + 年份并排两格（手机各占一半，桌面科目更宽） */
.filter-row { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); gap: 10px; margin: 12px 0 10px; }
.filter-field { display: grid; gap: 5px; min-width: 0; font-size: 12px; color: var(--t2); }
.filter-field :deep(.n-base-selection) { min-height: 44px; }
.block-tabs { display: flex; gap: 6px; margin-bottom: 10px; flex-wrap: wrap; align-items: center; }
.block-tabs .n-button { min-height: 36px; }
.empty-hint { padding: 26px 0; text-align: center; font-size: 13px; }
/* 卷卡网格：手机 1 列，桌面自动多列（1240px 宽时 3 列） */
.paper-list { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 12px; }
.paper-card { display: flex; flex-direction: column; gap: 8px; padding: 14px 16px; border-radius: var(--r-card); }
.pc-head { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; }
/* 性质徽标：真题用主色（权威），模拟/押题/练习用弱化灰（不跟真题抢注意力） */
.pc-kind { flex: none; font-size: 11px; font-weight: 700; line-height: 1.6; padding: 1px 6px; border-radius: var(--r-tag); }
.pc-kind.k-real { background: var(--blue-bg); color: var(--blue-deep); }
.pc-kind.k-mock { background: var(--line-soft); color: var(--t2); }
.pc-name { font-size: 15px; font-weight: 600; line-height: 1.45; min-width: 0; overflow-wrap: anywhere; }
.pc-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; font-size: 12.5px; }
.pc-got { font-size: 12px; }
.pc-status { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.pc-tries { font-size: 12px; }
.pc-go { margin-top: auto; width: 100%; }
.foot-hint { font-size: 12px; text-align: center; margin-top: 12px; }
.papers-note { font-size: 12px; line-height: 1.65; margin: 10px 0 0; }
@media (max-width: 768px) {
  .paper-card { padding: 13px 14px; }
  .block-tabs .n-button { min-height: 40px; }
}
</style>
