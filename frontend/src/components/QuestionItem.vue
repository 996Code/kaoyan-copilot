<script setup>
import { computed } from 'vue'
import RichText from './RichText.vue'
import AppIcon from './AppIcon.vue'
import { hasNoask, NOASK_HINT } from '../noask'

const props = defineProps({
  q: { type: Object, required: true },
  modelValue: { default: null }, // 字母 / 字母数组 / 文本
  mode: { type: String, default: 'take' }, // take | review
  result: { type: Object, default: null }, // {your_answer, is_correct, correct_answer}
  sharedOptions: { type: Object, default: null }, // 新题型共享选项 {A:text}
  retapSubmit: { type: Boolean, default: false }, // 练习模式：选中行再点一次=提交
  showFav: { type: Boolean, default: false }, // 是否显示收藏星标（练习/错题/报告）
  favorited: { type: Boolean, default: false },
  structured: { type: Object, default: null }, // 离线预生成结构化解析 {core,trap,options}
})
const emit = defineEmits(['update:modelValue', 'confirm', 'toggle-fav'])

const options = computed(() => {
  if (props.q.options && props.q.options.length) return props.q.options
  if (props.sharedOptions) {
    return Object.entries(props.sharedOptions).map(([key, text]) => ({ key, text: String(text) }))
  }
  return []
})

/** 题型：single_choice / multi_choice / judge / uncertain（不定项）/ 主观题 */
const qtype = computed(() => props.q.qtype || 'single_choice')
const isSingle = computed(() => qtype.value === 'single_choice')
const isMulti = computed(() => qtype.value === 'multi_choice' || qtype.value === 'uncertain')
const isJudge = computed(() => qtype.value === 'judge')
/** 需要作答的题型（多选/判断也算选择题） */
const isChoice = computed(() => isSingle.value || isMulti.value || isJudge.value)
/** 多选/不定项：可同时勾选多个 */
const isMultiPick = computed(() => isMulti.value)

/** 当前已选（多选为数组，单选为字符串） */
const selected = computed(() => {
  if (isMultiPick.value) {
    const v = props.modelValue
    if (Array.isArray(v)) return v.map((x) => String(x).toUpperCase())
    if (typeof v === 'string' && v) return v.replace(/[^A-E]/gi, '').toUpperCase().split('')
    return []
  }
  return props.modelValue ? String(props.modelValue).toUpperCase() : ''
})

function isSelected(key) {
  return isMultiPick.value ? selected.value.includes(key) : selected.value === key
}

function pick(key) {
  if (props.mode !== 'take' || !isChoice.value) return
  if (isMultiPick.value) {
    // 多选/不定项：点选切换（可多选），不自动提交
    const next = new Set(selected.value)
    if (next.has(key)) next.delete(key)
    else next.add(key)
    emit('update:modelValue', [...next].sort())
    return
  }
  // 单选/判断：练习时选中项再点一次 → 提交；点其他项 → 换选。模考保持原 toggle（可取消作答）
  if (props.retapSubmit && props.modelValue === key) {
    emit('confirm')
    return
  }
  emit('update:modelValue', props.retapSubmit ? key : (props.modelValue === key ? null : key))
}

/** 判断题的答案 → 选项键（A/B）。题库答案是「对/错」，后端判分也回传
 *  「对/错」或 'T'/'F'，都不是选项键 → 直接进 letterSet 会得到空集合，
 *  结果「正确项不高亮、答对被标红」。这里统一映射回选项键。
 *  **优先按选项文本反查**（万一某题的选项是 A=错误 / B=对，也能对上）。 */
function judgeKey(v) {
  if (v == null) return ''
  const s = String(v).trim().toUpperCase()
  if (!s) return ''
  const opts = props.q?.options || []
  for (const o of opts) {
    const key = (o.key || '').trim().toUpperCase()
    const text = String(o.text || '').trim().toUpperCase()
    if (key && text && text === s) return key
  }
  if (s === '对' || s === '正确' || s === '√' || s === 'T' || s === 'TRUE' || s === 'Y') return 'A'
  if (s === '错' || s === '错误' || s === '×' || s === 'F' || s === 'FALSE' || s === 'N') return 'B'
  return s
}

/** 复习态：把作答/答案归一化成字母集合，便于高亮。
 *  字母表放宽到 A–H：英语二新题型（Part B）选项是 A–G。
 *  判断题的答案由后端回传**选项键**（A=对 / B=错），与选项 key 一致可直接高亮。 */
function letterSet(v) {
  if (v == null) return []
  if (Array.isArray(v)) return v.map((x) => String(x).toUpperCase())
  if (qtype.value === 'judge') {
    const k = judgeKey(v)
    return k ? [k] : []
  }
  const s = String(v).replace(/[^A-H]/gi, '').toUpperCase()
  return s ? s.split('') : []
}
function optClass(o) {
  if (props.mode !== 'review' || !props.result) {
    return isSelected(o.key) ? 'selected' : ''
  }
  const yours = letterSet(props.result.your_answer)
  const correct = letterSet(props.result.correct_answer)
  if (correct.includes(o.key)) return 'correct'
  if (yours.includes(o.key)) return 'wrong'
  return ''
}
const wordCount = computed(() =>
  props.modelValue ? String(props.modelValue).replace(/\s/g, '').length : 0
)
/** 题型角标（多选/不定项/判断） */
const typeHint = computed(() => {
  if (qtype.value === 'multi_choice') return '多选'
  if (qtype.value === 'uncertain') return '不定项'
  if (qtype.value === 'judge') return '判断'
  return ''
})

/** 题号：优先用卷内序号 pos（同一题被多套卷复用时 q.number 是原卷题号，会乱序） */
const qno = computed(() => props.q.pos ?? props.q.number ?? null)

/** 一题多空：题面里有「（不作答）」的兄弟空 → 给一句说明（否则学生会以为这题不用做） */
const isNoask = computed(() => hasNoask(props.q.stem))
</script>

<template>
  <div class="qitem">
    <div class="stem-wrap">
      <span class="qnum" v-if="qno != null">{{ qno }}.</span>
      <span v-if="typeHint" class="qtype-tag">{{ typeHint }}</span>
      <RichText :text="q.stem" />
      <button v-if="showFav" type="button" class="fav-btn" :class="{ on: favorited }"
        :title="favorited ? '取消收藏' : '收藏本题'" :aria-pressed="favorited"
        @click.stop="emit('toggle-fav')">
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8"
          stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 3l2.7 5.6 6.1.8-4.5 4.2 1.1 6-5.4-2.9-5.4 2.9 1.1-6L3.2 9.4l6.1-.8L12 3z" />
        </svg>
      </button>
    </div>

    <!-- 一题多空的说明：题面上有「（不作答）」的兄弟空时，先把口径讲清楚 -->
    <div v-if="isNoask" class="noask-hint">{{ NOASK_HINT }}</div>

    <div v-if="isChoice" class="opts">
      <div v-for="o in options" :key="o.key" class="opt-row" :class="optClass(o)" @click="pick(o.key)">
        <span class="opt-key">{{ o.key }}</span>
        <RichText :text="o.text" style="flex:1" />
        <button v-if="retapSubmit && mode === 'take' && !isMultiPick && modelValue === o.key" type="button"
          class="opt-submit" aria-label="提交答案" title="提交答案"
          @click.stop="pick(o.key)">
          <AppIcon name="check" :size="16" />
        </button>
      </div>
      <!-- 多选/不定项：勾选计数 + 提交按钮（不占额外行） -->
      <div v-if="isMultiPick && mode === 'take'" class="multi-bar">
        <span class="multi-count">已选 <b>{{ selected.length }}</b> 项</span>
        <button type="button" class="multi-submit" :disabled="!selected.length" @click="emit('confirm')">
          提交答案
        </button>
      </div>
    </div>

    <div v-else class="subjective">
      <textarea v-if="mode === 'take'" class="essay" placeholder="在此作答…"
        :value="modelValue || ''"
        @input="emit('update:modelValue', $event.target.value)"></textarea>
      <div v-else class="essay readonly-essay">{{ modelValue || '（未作答）' }}</div>
      <div class="muted" style="text-align:right; font-size:12px; margin-top:4px">
        {{ wordCount }} 字
      </div>
    </div>

    <!-- 离线预生成结构化解析：考点 / 易错 / 选项逐项（review 态由各视图随题目带入） -->
    <div v-if="mode === 'review' && structured" class="structured">
      <span v-if="structured.core" class="sa-core">核心考点：{{ structured.core }}</span>
      <div v-if="structured.trap" class="sa-trap">易错点：{{ structured.trap }}</div>
      <div v-if="structured.options" class="sa-opts">
        <div v-for="(t, k) in structured.options" :key="k" class="sa-opt">
          <b>{{ k }}</b><span>{{ t }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.qitem { font-size: 15px; }
/* 宽屏限宽：1280px 下题干一行 100+ 个汉字，阅读吃力（答题/报告/错题/练习共用本组件）。
   分栏有材料时题目栏本就窄于 900px，不受影响；移动端（<1100px）不设限。 */
@media (min-width: 1100px) { .qitem { max-width: 900px; } }
.stem-wrap { display: flex; gap: 8px; margin-bottom: 8px; align-items: baseline; }
.qnum { font-weight: 700; flex: none; }
/* 题型角标：多选 / 不定项 / 判断 */
.qtype-tag { flex: none; font-size: 11.5px; font-weight: 600; color: var(--blue-deep);
  background: var(--blue-bg); border-radius: 4px; padding: 1px 6px; line-height: 1.5; }
/* 一题多空说明：把「只考一个空」的口径讲在题面正下方 */
.noask-hint { margin: -2px 0 8px; font-size: 12.5px; line-height: 1.6; color: var(--t3);
  padding: 5px 9px; border-left: 3px solid var(--line); background: rgba(128,128,128,.05);
  border-radius: 0 6px 6px 0; }
/* 收藏星标：题干行右侧，顺手标记 */
.fav-btn { flex: none; margin-left: auto; align-self: center; width: 30px; height: 30px;
  border: none; background: transparent; color: var(--t3); cursor: pointer;
  display: inline-flex; align-items: center; justify-content: center; border-radius: 50%; }
.fav-btn:hover { background: var(--line-soft); color: var(--warn); }
.fav-btn.on { color: var(--warn); }
.fav-btn.on svg { fill: currentColor; }
/* 结构化解析块 */
.structured { margin-top: 10px; display: grid; gap: 6px; }.sa-core { display: inline-block; align-self: flex-start; max-width: 100%; padding: 3px 10px;
  border-radius: 99px; background: var(--blue-bg); color: var(--blue-deep); font-size: 12.5px; font-weight: 600; }
.sa-trap { padding: 6px 10px; border-radius: 8px; background: var(--warn-bg); color: var(--warn-ink);
  font-size: 13px; line-height: 1.6; }
.sa-opts { display: grid; gap: 4px; }
.sa-opt { display: flex; gap: 8px; font-size: 13px; color: var(--t2); line-height: 1.6; }
.sa-opt b { flex: none; color: var(--t1); }
.subjective { margin-top: 6px; }
.readonly-essay { white-space: pre-wrap; background: rgba(128,128,128,.05); border: 1px dashed #d5d9e4; border-radius: 10px; padding: 12px 14px; min-height: 60px; }
/* 选中行上的提交按钮：再点一次即提交，不另占一行 */
.opt-submit { flex: none; width: 30px; height: 30px; border-radius: 50%; border: none;
  background: var(--blue); color: #fff; display: inline-flex; align-items: center; justify-content: center;
  cursor: pointer; margin-left: 6px; box-shadow: 0 1px 4px rgba(22,119,255,.35);
  animation: opt-pop .16s ease; }
@keyframes opt-pop { from { transform: scale(.5); opacity: 0 } to { transform: scale(1); opacity: 1 } }
/* 多选：勾选计数 + 提交（与选项列表同块，紧凑一行） */
.multi-bar { display: flex; align-items: center; gap: 10px; margin-top: 8px;
  padding-top: 8px; border-top: 1px dashed var(--line); }
.multi-count { font-size: 12.5px; color: var(--t3); }
.multi-count b { color: var(--blue); font-size: 14px; }
.multi-submit { margin-left: auto; min-height: 32px; padding: 0 16px; border: none; border-radius: 8px;
  background: var(--blue); color: #fff; font-size: 13.5px; font-weight: 600; cursor: pointer; }
.multi-submit:disabled { background: var(--line-soft); color: var(--t3); cursor: not-allowed; }
.multi-submit:not(:disabled):hover { filter: brightness(1.06); }
</style>
