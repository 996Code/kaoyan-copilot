<script setup>
/**
 * 长标题的**可断行渲染**。
 *
 * 背景（2026-12-24，页面截图评审）
 * ---------------------------------
 * 公考卷名 `2026年浙江省公务员录用考试《行测》题（A类）` 在 390px 视口下
 * 宽 333px，而试卷卡的正文盒只有 328px → 文本溢出 5~6px。
 *
 * 关键：**这不是 CSS 能修的**。实测 Chromium 上 `overflow-wrap: anywhere`、
 * `word-break: break-all|break-word`、`line-break: anywhere`、`text-wrap: balance`
 * 全部无效 —— 因为 ICU 断行规则不允许在 `《`/`（` 之后、`》`/`）` 之前断开，
 * `题（A类）` 被粘成一个不可断的「词」，Chromium 既不换行也不压缩 → 溢出。
 *
 * 可靠做法：**在 `《`/`（`/`【`/`「` 之前插 `<wbr>`**（`<wbr>` 只在真的需要
 * 换行时才生效，平时完全不影响排版）。
 *
 * 用法：
 *   <breakable-text :text="paper.name" />
 *   <breakable-text :text="paper.name" tag="div" />
 */
import { computed } from 'vue'
import { breakableSegments } from '../textwrap.js'

const props = defineProps({
  text: { type: String, default: '' },
  /** 渲染成什么标签（默认 span —— 不引入块级盒子的额外布局影响） */
  tag: { type: String, default: 'span' },
})

const segments = computed(() => breakableSegments(props.text))
</script>

<template>
  <component :is="tag">
    <template v-for="(seg, i) in segments" :key="i"
      ><wbr v-if="i > 0" />{{ seg }}</template
    >
  </component>
</template>
