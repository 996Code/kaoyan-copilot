<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getTrack, subjectLabel, subjectsForTrack, trackCfg } from '../track.js'
import { NButton, NCard, NEmpty, NProgress, NSpin, useMessage } from 'naive-ui'
import { api } from '../api'
import { renderRich } from '../markdown'
import AppIcon from '../components/AppIcon.vue'
import WritingView from './WritingView.vue'
import KpMastery from '../components/KpMastery.vue'
import { watchTrack } from '../composables/useTrack'

const message = useMessage()
const route = useRoute()
const router = useRouter()
const loading = ref(true)
// 页内页签：知识卡片 / 考点掌握 / 写作模板，支持 ?tab=kp|writing 深链
// 各页签由考试域配置决定（高项/会计/公考只有考点掌握）
// 域配置跟着当前考试体系走（响应式）——切体系后页签可用性同步变化
const cfg = computed(() => trackCfg(getTrack()))
const hasCards = computed(() => !!cfg.value.features?.knowledge_cards)
const hasWriting = computed(() => !!cfg.value.features?.writing_templates)
const hasKp = computed(() => !!cfg.value.features?.kp_mastery)
const defaultTab = computed(() => (hasCards.value ? 'cards' : (hasKp.value ? 'kp' : 'cards')))
const pageTab = ref('')
// 深链 ?tab= 优先；否则用当前域的默认页签
watch(
  [() => route.query.tab, defaultTab, hasCards, hasWriting, hasKp],
  ([q, def, c, w, k]) => {
    const allowed = q === 'kp' && k ? 'kp'
      : q === 'writing' && w ? 'writing'
      : q === 'cards' && c ? 'cards'
      : def
    if (allowed !== pageTab.value) pageTab.value = allowed
  },
  { immediate: true }
)
const groups = ref([])
const loadError = ref('')
const failedCategory = ref(null)

// 卡片流状态
const active = ref(null) // 当前分类组
const cards = ref([])
const idx = ref(0)
const revealed = ref(false)
const ratingBusy = ref(false)
const stats = reactive({ done: 0 })

import { reactive } from 'vue'

const finished = computed(() => active.value && cards.value.length && idx.value >= cards.value.length)
const card = computed(() => cards.value[idx.value] || null)

const subjectName = (code) => subjectLabel(code)
const grouped = computed(() => {
  const by = {}
  for (const g of groups.value) {
    const key = `${g.subject_code}|${g.module_name}`
    by[key] = by[key] || { subject_code: g.subject_code, module_name: g.module_name, cats: [] }
    by[key].cats.push(g)
  }
  return Object.values(by)
})

async function loadOverview() {
  if (ratingBusy.value) return
  loading.value = true
  loadError.value = ''
  failedCategory.value = null
  active.value = null
  try {
    const all = await api('/api/knowledge/overview')
    // 只显示当前考试体系的知识卡（后端 overview 不按域过滤，这里按科目 code 过滤）
    const codes = new Set(subjectsForTrack(await api('/api/subjects')).map((s) => s.code))
    groups.value = (all || []).filter((g) => codes.has(g.subject_code))
    // 知识卡↔题目打通：支持 /knowledge?subject=gz199&module=math 深链（错题本等入口跳入）
    const qs = route.query
    if (qs.subject && qs.module) {
      const g = matchGroup(String(qs.subject), String(qs.module))
      if (g) {
        loading.value = false
        await openCategory(g)
        return
      }
    }
  } catch (e) {
    if (e.status === 401) return
    loadError.value = e.message
    message.error(e.message)
  } finally {
    loading.value = false
  }
}

/* 练习模块 code → 知识卡分组（管综按 module_name；英二全部挂在「英语写作」下按 category 细分） */
function matchGroup(subjectCode, moduleCode) {
  if (['cloze', 'reading', 'translation'].includes(moduleCode)) {
    const cat = { cloze: '完形', reading: '阅读', translation: '翻译' }[moduleCode]
    return groups.value.find(
      (g) => g.subject_code === subjectCode && g.module_name === '英语写作' && g.category === cat
    ) || null
  }
  const name = moduleCode === 'math' ? '数学'
    : moduleCode === 'logic' ? '逻辑推理'
    : moduleCode === 'writing' ? (subjectCode === 'gz199' ? '写作' : '英语写作')
    : null
  if (!name) return null
  return groups.value.find((g) => g.subject_code === subjectCode && g.module_name === name) || null
}

/* 当前分类 → 对应练习入口（管综按模块、英二按分类细化；词汇卡去背单词） */
const practiceLink = computed(() => {
  const g = active.value
  if (!g) return null
  if (g.subject_code === 'gz199') {
    const code = g.module_name === '数学' ? 'math' : g.module_name === '逻辑推理' ? 'logic' : 'writing'
    return { to: { path: '/practice', query: { subject: 'gz199', module: code } }, label: '练相关真题' }
  }
  const catMap = { 完形: 'cloze', 阅读: 'reading', 翻译: 'translation' }
  if (catMap[g.category]) return { to: { path: '/practice', query: { subject: 'en2', module: catMap[g.category] } }, label: '练相关真题' }
  if (g.category === '词汇') return { to: { path: '/vocab' }, label: '去背单词' }
  return { to: { path: '/practice', query: { subject: 'en2', module: 'writing' } }, label: '练相关真题' }
})

async function openCategory(g) {
  if (loading.value || ratingBusy.value) return
  loading.value = true
  loadError.value = ''
  failedCategory.value = g
  try {
    // 拉全量卡片 + 学习状态（overview 只给统计；卡片状态在 learn/复习后刷新 overview）
    const data = await api('/api/knowledge/states')
    const key = `${g.subject_code}|${g.category}`
    cards.value = (data[key] || []).map((c) => ({ ...c }))
    idx.value = cards.value.findIndex((c) => !c.learned)
    if (idx.value < 0) idx.value = 0
    revealed.value = false
    stats.done = 0
    active.value = g
  } catch (e) {
    if (e.status === 401) return
    loadError.value = e.message
    message.error(e.message)
  } finally {
    loading.value = false
  }
}

async function rate(fam) {
  if (!card.value || !revealed.value || loading.value || ratingBusy.value) return
  ratingBusy.value = true
  try {
    await api('/api/knowledge/learn', {
      method: 'POST',
      body: { card_id: card.value.id, familiarity: fam },
    })
    card.value.learned = true
    stats.done += 1
    idx.value += 1
    revealed.value = false
  } catch (e) {
    if (e.status === 401) return
    message.error(e.message)
  } finally {
    ratingBusy.value = false
  }
}

function onKey(e) {
  const tag = (e.target.tagName || '').toLowerCase()
  if (['textarea', 'input', 'button', 'select'].includes(tag) || e.target.isContentEditable || e.repeat || loading.value || ratingBusy.value) return
  if (!active.value || !card.value) return
  if (!revealed.value && e.key === ' ') { revealed.value = true; e.preventDefault(); return }
  if (revealed.value) {
    if (e.key === '1') { rate(1); e.preventDefault() }
    if (e.key === '2') { rate(2); e.preventDefault() }
    if (e.key === '3') { rate(3); e.preventDefault() }
  }
}

onMounted(async () => {
  window.addEventListener('keydown', onKey)
  loadOverview()
})
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
// 切换考试体系 → 知识页重载（卡片分组属于当前体系）
watchTrack(() => loadOverview())
</script>

<template>
  <div class="page">
    <!-- 总览 -->
    <template v-if="!active">
      <div class="kb-head">
        <h1 class="page-h2">{{ pageTab === 'kp' ? '考点掌握' : (pageTab === 'writing' ? '写作模板' : '知识速成卡') }}</h1>
        <span class="sub">{{ pageTab === 'kp' ? '按考点统计正确率，薄弱在前 · 点考点直达待巩固错题' : (pageTab === 'writing' ? '常考结构与范文骨架，直接套用' : '公式 / 技法 / 谬误 / 句型，标记熟悉度即进 FSRS 复习队列') }}</span>
      </div>
      <div v-if="hasCards || hasWriting" class="page-seg" role="group" aria-label="知识板块">
      <n-button v-if="hasCards" size="small" :aria-pressed="pageTab === 'cards'" :type="pageTab === 'cards' ? 'primary' : 'default'" @click="pageTab = 'cards'">知识卡片</n-button>
      <n-button v-if="hasKp" size="small" :aria-pressed="pageTab === 'kp'" :type="pageTab === 'kp' ? 'primary' : 'default'" @click="pageTab = 'kp'">考点掌握</n-button>
      <n-button v-if="hasWriting" size="small" :aria-pressed="pageTab === 'writing'" :type="pageTab === 'writing' ? 'primary' : 'default'" @click="pageTab = 'writing'">写作模板</n-button>
    </div>

    <WritingView v-if="pageTab === 'writing'" embedded />
    <KpMastery v-else-if="pageTab === 'kp'" embedded />

    <div v-else>
    <div v-if="loading" style="display:flex;justify-content:center;padding:80px 0"><n-spin size="large" /></div>
      <div v-else-if="loadError" class="error-state" role="alert">{{ loadError }} <n-button @click="failedCategory ? openCategory(failedCategory) : loadOverview()">重试加载</n-button></div>
      <n-empty v-else-if="!groups.length" description="暂无知识卡" style="margin:60px 0" />

      <template v-if="!loading && !loadError">
      <div v-for="g in grouped" :key="g.subject_code + g.module_name" style="margin-bottom:18px">
        <div class="section-title" style="font-size:14px">
          {{ subjectName(g.subject_code) }} · {{ g.module_name }}
        </div>
        <div class="cat-grid">
          <n-card v-for="c in g.cats" :key="c.category" class="cat panel" :bordered="false" @click="openCategory(c)">
            <div class="cat-top">
              <b>{{ c.category }}</b>
              <span class="cat-num">{{ c.learned }}/{{ c.total }}</span>
            </div>
            <n-progress :height="6" :percentage="c.total ? Math.round(c.learned / c.total * 100) : 0" :show-indicator="false" />
            <div class="cat-foot muted">
              <span v-if="c.due" style="color:var(--warn)">{{ c.due }} 张待复习</span>
              <span v-else-if="c.learned >= c.total" style="color:var(--ok)">已全部学过</span>
              <span v-else>{{ c.total - c.learned }} 张待学</span>
              <span class="go">进入 ›</span>
            </div>
          </n-card>
        </div>
      </div>
      </template>
    </div>
    </template>

    <!-- 卡片流 -->
    <template v-else>
      <div class="flow-head">
        <n-button quaternary size="small" :disabled="ratingBusy" @click="loadOverview()">‹ 返回分类</n-button>
        <span class="nav-pos">{{ subjectName(active.subject_code) }} · {{ active.category }}
          <template v-if="cards.length">（{{ Math.min(idx + 1, cards.length) }} / {{ cards.length }}）</template>
        </span>
      </div>

      <n-empty v-if="!loading && !cards.length" description="该分类暂无卡片" style="margin:60px 0">
        <template #extra><n-button size="small" @click="loadOverview()">返回</n-button></template>
      </n-empty>

      <div v-else-if="card" class="kcard panel">
        <div class="kcard-tag">
          <span class="tag b">{{ card.module_name }}</span>
          <span class="tag" :class="card.learned ? 'g' : 'o'">{{ card.learned ? '已学过' : '新卡' }}</span>
        </div>
        <div class="kfront">
          <div class="ktitle">{{ card.title }}</div>
          <n-button v-if="!revealed" size="large" style="margin-top:22px" @click="revealed = true">
            查看内容（空格）
          </n-button>
        </div>
        <div v-if="revealed" class="kback">
          <div class="rich" v-html="renderRich(card.back)"></div>
          <div class="krate">
            <n-button size="large" type="error" ghost :loading="ratingBusy" @click="rate(1)">没记住 <span class="kbd-hint">(1)</span></n-button>
            <n-button size="large" :loading="ratingBusy" @click="rate(2)">模糊 <span class="kbd-hint">(2)</span></n-button>
            <n-button size="large" type="success" ghost :loading="ratingBusy" @click="rate(3)">记住了 <span class="kbd-hint">(3)</span></n-button>
          </div>
          <!-- 知识卡↔题目打通：学完即练对应模块真题 -->
          <div v-if="practiceLink" class="kpractice">
            <n-button quaternary size="small" @click="router.push(practiceLink.to)">
              {{ practiceLink.label }} ›
            </n-button>
          </div>
        </div>
      </div>

      <div v-else-if="finished" class="finish-card">
        <AppIcon name="check" :size="52" style="color:var(--ok)" />
        <h2>本组学完</h2>
        <p class="muted">共 {{ stats.done }} 张首评完成——没记住的会尽快出现在复习中心</p>
        <div style="display:flex;gap:10px;justify-content:center;margin-top:14px">
          <n-button @click="loadOverview()">回分类</n-button>
          <n-button type="primary" @click="$router.push('/review')">去复习</n-button>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
/* 页签条：flex 均分（按钮数随域而变），公共样式见 style.css */
.page-seg .n-button { font-size: 13px; }
.kb-head { display:flex; align-items:baseline; gap:12px; margin:6px 0 14px; }
.kb-head h1 { font-size:20px; font-weight:700; margin:0; }
.kb-head .sub { color:var(--t3); font-size:13px; }
.cat-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(210px,1fr)); gap:10px; }
.cat { border-radius:var(--r-card); cursor:pointer; }
.cat:hover { border-color:var(--blue); }
.cat-top { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:8px; align-items:baseline; margin-bottom:8px; }
.cat-top b { font-size:14.5px; min-width:0; overflow-wrap:anywhere; }
.cat-num { font-size:12px; color:var(--t3); font-variant-numeric:tabular-nums; white-space:nowrap; flex-shrink:0; }
.cat-foot { display:flex; justify-content:space-between; font-size:12px; margin-top:8px; }
.flow-head { display:grid; grid-template-columns:auto minmax(0,1fr); align-items:center; gap:12px; margin:6px 0 12px; }
.flow-head .n-button { min-height:44px; }
.nav-pos { font-size:14px; font-weight:600; overflow-wrap:anywhere; }
.kcard { padding:26px 24px; min-height:300px; }
.kcard-tag { display:flex; gap:8px; margin-bottom:14px; }
.kfront { text-align:center; padding:18px 0 26px; }
.ktitle { font-size:26px; font-weight:800; overflow-wrap:anywhere; }
.kback .rich { font-size:15.5px; line-height:1.9; }
.kpractice { margin-top: 12px; text-align: center; }
.kpractice .n-button { min-height: 36px; }
.krate { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; max-width:480px; margin:22px auto 0; }
.krate .n-button { min-width:0; min-height:44px; padding:0 8px; }
.error-state { display:flex; flex-wrap:wrap; align-items:center; gap:12px; margin:14px 0; }
.finish-card { text-align:center; padding:60px 0; }
@media (max-width:768px) {
  .ktitle { font-size:21px; }
  .kcard { padding:18px 16px; }
  .cat-grid { grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px; }
  .cat :deep(.n-card__content) { padding:14px 12px; }
  .cat-top b { font-size:13px; }
  .cat-foot { font-size:12px; gap:6px; flex-wrap:wrap; }
  .go { flex-shrink:0; white-space:nowrap; }
  .krate { gap:8px; }
  .krate .n-button { font-size:14px; }
}
@media (max-width:420px) {
  .cat-grid { grid-template-columns:minmax(0,1fr); }
}
</style>
