<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { NButton, NEmpty, NSelect, NSpin, NTag } from 'naive-ui'
import { api } from '../api'
import { recall, remember } from '../memory'
import { getTrack, subjectShort, subjectsForTrack } from '../track.js'
import HistoryView from './HistoryView.vue'
import AiPaperGen from './AiPaperGen.vue'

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
// 高项按考试大纲分三块：综合知识 / 案例分析 / 论文（块由卷名判定，chips 过滤）
const isGaoxiang = getTrack() === 'gaoxiang'
const blockTab = ref('') // '' 全部
const BLOCKS = [
  { key: '综合知识', label: '综合知识' },
  { key: '案例分析', label: '案例分析' },
  { key: '论文', label: '论文' },
]
function blockOf(name) {
  if ((name || '').indexOf('案例分析') >= 0) return '案例分析'
  if ((name || '').indexOf('论文') >= 0) return '论文'
  return '综合知识'
}
const yearPapersFiltered = computed(() =>
  blockTab.value ? yearPapers.value.filter((p) => blockOf(p.name) === blockTab.value) : yearPapers.value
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
    if (!subject.value || !map[subject.value]) {
      subject.value = props.subject || recall('papers_subject', '') || subs[0]?.code || ''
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

function pick(c) {
  subject.value = c
  remember('papers_subject', c)
  year.value = (allPapers.value[c][0] || {}).year ?? null
}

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

const yearOptions = computed(() => years.value.map((y) => ({ label: `${y} 年`, value: y })))
</script>

<template>
  <div :class="embedded ? '' : 'page'">
    <!-- 页签：真题模考 / AI 模拟卷 / 模考记录（嵌入模式下由父级「练习」页接管） -->
    <div v-if="!embedded" class="page-seg" role="group" aria-label="真题模考板块">
      <n-button size="small" :aria-pressed="pageTab === 'mock'" :type="pageTab === 'mock' ? 'primary' : 'default'" @click="pageTab = 'mock'">真题模考</n-button>
      <n-button size="small" :aria-pressed="pageTab === 'ai'" :type="pageTab === 'ai' ? 'primary' : 'default'" @click="pageTab = 'ai'">AI 模拟卷</n-button>
      <n-button size="small" :aria-pressed="pageTab === 'record'" :type="pageTab === 'record' ? 'primary' : 'default'" @click="pageTab = 'record'">模考记录</n-button>
    </div>

    <!-- 模考记录：整块复用记录页 -->
    <HistoryView v-if="pageTab === 'record'" embedded />
    <!-- AI 模拟卷：出卷 + 任务列表 -->
    <AiPaperGen v-else-if="pageTab === 'ai'" />

    <template v-else>
      <!-- 科目选择（多科目才显示）+ 年份下拉 -->
      <div v-if="subjectList.length > 1" class="subj-bar">
        <div class="subject-segment" role="group" aria-label="模考科目">
        <n-button v-for="c in subjectList.map((x) => x.code)" :key="c" size="small" :disabled="loading"
          :aria-pressed="subject === c" :type="subject === c ? 'primary' : 'default'" @click="pick(c)">
          {{ subjectName(c) }}
        </n-button>
        </div>
        <div class="year-field"><span>年份</span><n-select v-model:value="year" aria-label="试卷年份" :input-props="{ 'aria-label': '试卷年份' }" :disabled="loading || !years.length" :options="yearOptions" placeholder="选择年份" /></div>
      </div>

      <div v-if="loading" style="display:flex;justify-content:center;padding:80px 0"><n-spin size="large" /></div>
      <div v-else-if="loadError" class="error-state" role="alert">{{ loadError }} <n-button @click="load">重试试卷加载</n-button></div>

      <template v-else-if="subject && paper">
        <!-- 高项：按考试大纲三块筛选（综合知识/案例分析/论文） -->
        <div v-if="isGaoxiang" class="muted" style="font-size:12px; margin:0 0 8px">
          高项自 2024 起一年一考（5 月机考），同场考试分多批次上机，各批次题本不同——「第1/第2批次」均为真实批次卷，历年真题间部分题目复用属考试常态。
        </div>
        <div v-if="isGaoxiang" class="block-tabs" role="group" aria-label="试卷分块与年份">
          <n-button size="small" :type="blockTab === '' ? 'primary' : 'default'" @click="blockTab = ''">全部（{{ yearPapers.length }}）</n-button>
          <n-button v-for="b in BLOCKS" :key="b.key" size="small" :type="blockTab === b.key ? 'primary' : 'default'" @click="blockTab = b.key">
            {{ b.label }}（{{ yearPapers.filter((p) => blockOf(p.name) === b.key).length }}）
          </n-button>
          <div class="year-field year-inline"><n-select v-model:value="year" aria-label="试卷年份" :input-props="{ 'aria-label': '试卷年份' }" :disabled="loading || !years.length" :options="yearOptions" placeholder="年份" size="small" /></div>
        </div>
        <!-- 选中年份的试卷卡：考研一年一套，高项一年多批次，全部渲染 -->
        <div v-if="!yearPapersFiltered.length" class="muted" style="padding:28px 0; text-align:center">
          {{ year }} 年该考试块暂无收录试卷（源卷录入进度所限），可切换年份或考试块。
        </div>
        <div v-for="hp in yearPapersFiltered" :key="hp.id" class="paper-hero panel" style="margin-bottom:12px">
          <div class="ph-year">{{ hp.year }}</div>
          <div class="ph-name">{{ hp.name }}</div>
          <div class="ph-meta muted">
            {{ hp.total_score }} 分 · {{ hp.duration_minutes }} 分钟
            · {{ hp.question_count ?? '—' }} 题
            <n-tag v-if="isGaoxiang && hp.question_count != null && hp.total_score != null && hp.question_count < hp.total_score * 0.9"
              size="tiny" type="warning" :bordered="false">源卷收录不全</n-tag>
          </div>
          <n-button type="primary" size="large" style="margin-top:16px; width:100%"
            @click="$router.push(`/exam/${hp.id}`)">
            开始模考
          </n-button>
        </div>
        <p class="muted" style="font-size:12px; text-align:center; margin-top:10px">
          断点续答：中途退出自动保存，回来继续
        </p>
      </template>

      <n-empty v-else :description="subject ? '该科目暂无可用试卷' : '请选择科目'" style="margin:60px 0" />
    </template>
  </div>
</template>

<style scoped>
.page-seg { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:4px; padding:4px; border-radius:8px; background:var(--line-soft); margin:14px 0 12px; }
.page-seg .n-button { min-height:44px; }
.subj-bar { display:grid; grid-template-columns:minmax(0,1fr) minmax(140px,180px); align-items:end; gap:14px; margin:14px 0 12px; }
.subject-segment { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); max-width:360px; gap:4px; padding:4px; border-radius:8px; background:var(--line-soft); }
.subject-segment .n-button { min-width:0; min-height:44px; }
.year-field { display:grid; gap:6px; min-width:0; font-size:12px; color:var(--t2); }
.year-field :deep(.n-base-selection) { min-height:44px; }
.error-state { display:flex; flex-wrap:wrap; align-items:center; gap:12px; margin:14px 0; }
.paper-hero .n-button { min-height:44px; }
.block-tabs { display:flex; gap:6px; margin-bottom:10px; flex-wrap:wrap; align-items:center; }
.block-tabs .year-inline { margin-left:auto; width:132px; }
.block-tabs .year-inline .n-base-selection { min-height:32px; }
.paper-hero { padding: 28px 24px; text-align: center; border-radius: var(--r-card); }
.ph-year { font-size: 34px; font-weight: 900; color: var(--blue); font-variant-numeric: tabular-nums; line-height: 1; }
.ph-name { font-size: 15px; margin: 10px 0 4px; font-weight: 600; }
.ph-meta { font-size: 12.5px; }
@media (max-width: 768px) {
  .subj-bar { grid-template-columns:minmax(0,1fr); }
  .subject-segment { max-width:none; }
  .year-field { grid-template-columns:auto minmax(0,1fr); align-items:center; gap:12px; }
  .paper-hero { padding:24px 16px; }
  .ph-name, .ph-meta { overflow-wrap:anywhere; }
}
</style>
