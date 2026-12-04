<script setup>
import { computed, ref } from 'vue'
import RichText from './RichText.vue'
import { splitCloze, isClozeBlank, clozeNum } from '../markdown'
import { api } from '../api'
const base = (import.meta.env.BASE_URL || '/').replace(/\/$/, '') + '/'

const props = defineProps({
  group: { type: Object, required: true },
  blanks: { type: Object, default: () => ({}) },
  currentNumber: { type: Number, default: null },
})
const emit = defineEmits(['jump'])

const isCloze = () => (props.group.gtype === 'cloze' || /cloze/i.test(props.group.gtype || ''))

/* ---------- 移动端材料卡：可收起（阅读双区时题目常驻，材料按需展开） ---------- */
const folded = ref(false)

/* ---------- 精读模式：点词查义（真题生词一键进词本） ---------- */
const intensive = ref(false)
const popup = ref(null) // { x, y, loading, data, word }
const isTextMat = computed(
  () => !!props.group.material && !isCloze() && ['reading', 'gz_essay', 'matching', 'heading_matching', 'translation_full'].includes(props.group.gtype || '')
)

function lookup(evt, word) {
  if (!intensive.value) return
  const rect = (evt.target).closest('span, b, i')?.getBoundingClientRect() || evt.target.getBoundingClientRect()
  const clean = word.replace(/[^A-Za-z'-]/g, '')
  if (clean.length < 2) return
  popup.value = { x: Math.min(rect.left, window.innerWidth - 240), y: rect.bottom + 6, loading: true, word: clean }
  api(`/api/vocab/lookup?word=${encodeURIComponent(clean)}`)
    .then((d) => { if (popup.value) { popup.value.data = d; popup.value.loading = false } })
    .catch(() => { if (popup.value) { popup.value.data = { found: false }; popup.value.loading = false } })
}

async function addToVocab() {
  if (!popup.value?.data?.found) return
  try {
    await api('/api/vocab/learn', {
      method: 'POST',
      body: { word_id: popup.value.data.word_id, familiarity: 'hard' },
    })
    popup.value.data.learned = true
  } catch { /* 忽略 */ }
}

function closePopup() { popup.value = null }

// 图表作文缺图占位：英二大作文（组内题号≥48）按历年惯例必配图表，缺了就明确占位，
// 小作文（47）书信无图属正常；管综写作仅在题面文字提及图时占位
const chartMissing = computed(() => {
  if (props.group.material_image) return false
  const g = props.group.gtype || ''
  if (g === 'writing') {
    const qs = props.group.questions || []
    const maxNo = qs.length ? Math.max(...qs.map((x) => x.number || 0)) : 48
    return maxNo >= 48
  }
  return g === 'gz_essay' && /图|chart|漫画/i.test(`${props.group.title || ''}${props.group.material || ''}`)
})

// 材料按单词拆分（精读开启时），保留空白结构
const matSegments = computed(() => {
  if (!intensive.value || !props.group.material || isCloze()) return null
  return props.group.material.split(/([A-Za-z][A-Za-z'-]*)/)
})
</script>

<template>
  <div class="gmat" :class="{ 'is-textmat': isTextMat, 'is-cloze': isCloze(), folded: folded && isTextMat }" v-click-outside="closePopup">
    <!-- 移动端材料头：标题 + [精读|收起] 按钮组（桌面隐藏收起） -->
    <div v-if="isTextMat" class="gmat-mhead">
      <span v-if="group.title" class="gmh-title">{{ group.title }}</span>
      <span class="gmh-title" v-else>原文</span>
      <div class="gmh-actions">
        <button type="button" class="gmh-btn" :class="{ on: intensive }" title="点击单词查释义，可加入词本"
          :aria-pressed="intensive" @click="intensive = !intensive">{{ intensive ? '精读中' : '精读' }}</button>
        <button type="button" class="gmh-btn gmh-fold" :aria-expanded="!folded"
          @click="folded = !folded">{{ folded ? '展开' : '收起' }}</button>
      </div>
    </div>

    <div class="gmat-body">
    <div v-if="group.title" class="gtitle">{{ group.title }}</div>

    <!-- 普通模式（完形除外：完形由下方空位分支独占渲染，否则 {{n}} 会原样多出一遍） -->
    <RichText v-if="group.material && !isCloze() && (!intensive || !isTextMat)" :text="group.material" />

    <!-- 精读模式：单词可点 -->
    <div v-if="intensive && isTextMat && matSegments" class="rich intensive-text">
      <template v-for="(seg, i) in matSegments" :key="i">
        <span v-if="/^[A-Za-z][A-Za-z'-]*$/.test(seg)" class="lookup-word"
          @click="lookup($event, seg)">{{ seg }}</span>
        <span v-else>{{ seg }}</span>
      </template>
    </div>

    <!-- 完形语段：{{n}} 渲染为可点击空位 -->
    <div v-if="group.material && isCloze()" class="rich cloze-passage">
      <template v-for="(seg, i) in splitCloze(group.material)" :key="i">
        <span v-if="isClozeBlank(seg)" class="blank-chip"
          :class="{ 'is-answered': blanks[clozeNum(seg)], 'is-current': currentNumber === clozeNum(seg) }"
          :title="`第 ${clozeNum(seg)} 空`"
          @click="emit('jump', clozeNum(seg))">
          {{ blanks[clozeNum(seg)] || clozeNum(seg) }}
        </span>
        <span v-else>{{ seg }}</span>
      </template>
    </div>

    <!-- 新题型共享选项 -->
    <div v-if="group.options" class="shared-options">
      <div v-for="(text, key) in group.options" :key="key" class="shared-opt">
        <b class="so-key">{{ key }}</b><RichText class="so-text" :text="String(text)" />
      </div>
    </div>

    <!-- 作文图表 -->
    <img v-if="group.material_image" :src="base + 'paper-assets/' + group.material_image"
      :alt="group.title || '图表'" class="chart-img lightbox-img" />
    <div v-else-if="chartMissing" class="chart-missing">原图待补录 · 图表素材缺失，请按题干文字描述作答</div>
    </div>

    <!-- 查词弹层 -->
    <div v-if="popup" class="word-popup" :style="{ left: popup.x + 'px', top: popup.y + 'px' }">
      <template v-if="popup.loading">
        <span class="muted" style="font-size:12px">查询中…</span>
      </template>
      <template v-else-if="popup.data?.found">
        <div class="wp-head">
          <b>{{ popup.data.headword }}</b>
          <span v-if="popup.data.freq_rank" class="muted" style="font-size:11px">#{{ popup.data.freq_rank }}</span>
          <span class="wp-close" @click="closePopup">✕</span>
        </div>
        <div class="wp-def">{{ popup.data.definition }}</div>
        <button v-if="!popup.data.learned" class="wp-add" @click="addToVocab">＋ 加入词本（进复习队列）</button>
        <span v-else class="muted" style="font-size:11px">已在词本中</span>
      </template>
      <template v-else>
        <span class="muted" style="font-size:12px">词表中未收录</span>
        <span class="wp-close" @click="closePopup">✕</span>
      </template>
    </div>
  </div>
</template>

<script>
export default {
  directives: {
    'click-outside': {
      mounted(el, binding) {
        el.__co__ = (e) => { if (!el.contains(e.target)) binding.value() }
        document.addEventListener('click', el.__co__)
      },
      unmounted(el) { document.removeEventListener('click', el.__co__) },
    },
  },
}
</script>

<style scoped>
.gmat { background: rgba(128,128,128,.045); border: 1px solid var(--line-soft); border-radius: var(--r-card); padding: 14px 18px; }
.gtitle { font-weight: 700; margin-bottom: 6px; font-size: 15px; }
.intensive-text .lookup-word { cursor: pointer; border-bottom: 1px dotted var(--blue-line); }
.intensive-text .lookup-word:hover { background: var(--blue-bg); }
.shared-options { margin-top: 10px; display: grid; gap: 6px; }
.shared-opt { display: flex; gap: 8px; align-items: baseline; }
.so-key { flex: none; color: var(--blue); }
.chart-img { max-width: 92%; display: block; margin: 10px auto; border: 1px solid var(--line); border-radius: 8px; }
.chart-missing { margin: 10px auto; max-width: 92%; padding: 14px 12px; text-align: center;
  border: 1px dashed var(--line); border-radius: 8px; color: var(--t3); font-size: 12.5px;
  background: rgba(128,128,128,.04); }
.word-popup { position: fixed; z-index: 60; width: 224px; background: #fff; border: 1px solid var(--line);
  border-radius: 10px; padding: 10px 12px; box-shadow: var(--shadow-pop); font-size: 13px; }
.wp-head { display: flex; align-items: center; gap: 6px; }
.wp-close { margin-left: auto; cursor: pointer; color: var(--t3); padding: 0 2px; }
.wp-def { margin: 6px 0; color: var(--t1); line-height: 1.5; }
.wp-add { border: none; background: var(--blue-bg); color: var(--blue-deep); border-radius: 6px;
  padding: 4px 10px; font-size: 12px; cursor: pointer; }

/* 材料头：标题 | [精读|收起] 按钮组。桌面替代原 gmat-bar，避免多占一行 */
.gmat-mhead { display: flex; align-items: center; gap: 8px; margin: -2px 0 8px; }
.gmh-title { flex: 1; min-width: 0; font-size: 13px; font-weight: 700; color: var(--t1);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap; text-align: left; }
.gmh-actions { display: flex; flex: none; gap: 6px; align-items: center; }
.gmh-btn { display: inline-flex; align-items: center; justify-content: center; line-height: 1;
  height: 26px; padding: 0 12px; border-radius: 13px; border: 1px solid var(--line);
  background: var(--card); color: var(--t2); font-size: 12px; cursor: pointer; white-space: nowrap; }
.gmh-btn.on { background: var(--blue); border-color: var(--blue); color: #fff; }
.gmh-fold { display: none; border: none; background: var(--blue-bg); color: var(--blue-deep); }
.gmat.is-textmat .gtitle { display: none; }

@media (max-width: 768px) {
  /* 阅读双区：材料卡独立内部滚动，占位由外层 .reading-flow 弹性分配（无 flow 时空限高） */
  .gmat.is-textmat { display: flex; flex-direction: column; padding: 0; max-height: 44dvh; }
  .gmat.is-textmat .gmat-body { position: relative; flex: 1 1 auto; min-height: 0; overflow-y: auto;
    -webkit-overflow-scrolling: touch; padding: 12px 14px 14px; }
  .gmat.is-textmat .gmat-mhead { gap: 6px; margin: 0; min-height: 40px;
    padding: 0 14px 0 12px; border-bottom: 1px solid var(--line-soft); }
  .gmh-title { font-size: 12px; font-weight: 600; color: var(--t2); }
  .gmh-fold { display: inline-flex; }
  .gmat.is-textmat.folded { flex: 0 0 auto; max-height: none; min-height: 0 !important; }
  .gmat.is-textmat.folded .gmat-body { display: none; }
  /* 完形语段没有折叠头，直接整卡内滚（双区内占满材料位） */
  .gmat.is-cloze { overflow-y: auto; -webkit-overflow-scrolling: touch; }
}
</style>
