<script setup>
// 全局图片/SVG 点击放大：document 级事件委托，无需各页面接入。
//
// 规则（2026-12-16 扩）：
//   - 材料 / 题干 / 解析里的 <img> 与 <svg> 一律可点开——此前只认
//     img.chart-img / img.lightbox-img（只有英二作文图表带这两个类），
//     公考资料分析的统计图、行测图形推理的图全部点不动。
//   - 选项行（.opt-row）里的图：点图 = 放大看（不选答案），点选项文字/字母仍选中。
//     公考有 1780 道题的选项本身就是一张小图（175×31 的公式条），手机上根本看不清。
//
// 两种状态：
//   适应屏幕（默认）——小图放大到可用区（位图最多 3 倍，再放就糊）；大图缩到刚好铺满，
//                    整张先看全貌。
//   原始像素——1:1 渲染，可上下左右拖动看细节（比「适应屏幕」更大才提供，
//                    小图在适应屏幕下已是最大清晰度，切过去反而变小）。
// 点图片切换状态，点空白或 ✕ 关闭，舞台内可双指缩放。
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

const visible = ref(false)
const mode = ref('fit') // fit = 适应屏幕；actual = 原始像素
const stageRef = ref(null) // 用 ref 引用 stage 元素，不走 querySelector（有 Vue 渲染时序问题）
const canActual = ref(false)

let downPt = null
let baseNat = null // 原始元素的像素尺寸（克隆体未加载时 naturalWidth=0，只能取原图的）
let baseIsImg = false

function onClick(e) {
  if (visible.value) return
  const target = e.target
  if (!(target instanceof Element)) return
  const svg = target.closest('.rich svg')
  const img = target.closest('.rich img, img.chart-img, img.lightbox-img')

  // 选项行里的图：点图 = 放大看（不选答案），点选项文字/字母 = 选中
  if (target.closest('.opt-row')) {
    if (!img) return
    e.preventDefault()
    e.stopPropagation()
    openElement(img)
    return
  }
  if (!svg && !img) return
  e.preventDefault()
  e.stopPropagation()
  openElement(svg || img)
}

/** 取图形的「原始尺寸」：位图用像素宽高，SVG 用 viewBox / getBBox */
function intrinsicSize(el) {
  if (!el) return null
  if (el.tagName.toLowerCase() === 'img') {
    if (!el.naturalWidth || !el.naturalHeight) return null
    return { w: el.naturalWidth, h: el.naturalHeight }
  }
  // SVG：优先 viewBox（矢量，放大不失真，可放心放大）
  const vb = (el.getAttribute('viewBox') || '').split(/[\s,]+/).map(Number)
  if (vb.length === 4 && vb[2] > 0 && vb[3] > 0) return { w: vb[2], h: vb[3] }
  try {
    const b = el.getBBox()
    if (b && b.width > 0 && b.height > 0) return { w: b.width, h: b.height }
  } catch { /* 某些浏览器对 detached SVG 报错，忽略 */ }
  return null
}

/** 舞台可用尺寸（扣掉内边距） */
function stageBox(stage) {
  const cs = getComputedStyle(stage)
  const availW = Math.max(
    120,
    stage.clientWidth - parseFloat(cs.paddingLeft || 0) - parseFloat(cs.paddingRight || 0)
  )
  const maxH = Math.max(160, window.innerHeight * 0.8)
  const availH = Math.max(
    120,
    maxH - parseFloat(cs.paddingTop || 0) - parseFloat(cs.paddingBottom || 0)
  )
  return { availW, availH }
}

/** 适应屏幕时的目标尺寸（等比缩放到可用区；位图放大上限 3 倍） */
function fitSize(nat, box, isImg) {
  const maxUp = isImg ? 3 : 100 // 矢量图放大不糊；位图最多 3 倍
  let scale = Math.min(box.availW / nat.w, box.availH / nat.h, maxUp)
  if (!isFinite(scale) || scale <= 0) scale = 1
  return {
    w: Math.max(1, Math.round(nat.w * scale)),
    h: Math.max(1, Math.round(nat.h * scale)),
  }
}

/** 给克隆节点定尺寸 */
function sizeClone(clone, stage) {
  const nat = baseNat || intrinsicSize(clone)
  if (!nat) {
    // 图还没加载出来：先按容器宽铺开，加载完再按比例收
    clone.style.width = '100%'
    clone.style.height = 'auto'
    if (baseIsImg) {
      clone.addEventListener('load', () => {
        baseNat = intrinsicSize(clone)
        sizeClone(clone, stage)
      }, { once: true })
    }
    return
  }
  if (mode.value === 'actual') {
    clone.style.width = nat.w + 'px'
    clone.style.height = nat.h + 'px'
    return
  }
  const f = fitSize(nat, stageBox(stage), baseIsImg)
  clone.style.width = f.w + 'px'
  clone.style.height = f.h + 'px'
}

/** 打开指定图形元素（点击放大 / 外部调用共用一条路径） */
function openElement(node) {
  if (!node) return
  const svg = node.tagName && node.tagName.toLowerCase() === 'svg' ? node : node.closest?.('svg')
  const img = node.tagName && node.tagName.toLowerCase() === 'img' ? node : node.closest?.('img')
  const target = svg || img
  if (!target) return

  // 关键：克隆体还没加载，naturalWidth=0——尺寸必须从「原图」取
  baseNat = intrinsicSize(target)
  baseIsImg = !!img

  const clone = target.cloneNode(true)
  clone.removeAttribute('style')
  clone.removeAttribute('width')
  clone.removeAttribute('height')
  if (img) clone.setAttribute('loading', 'eager')

  mode.value = 'fit'
  visible.value = true

  // nextTick 确保 v-if 已渲染出 .lightbox-stage，再插入克隆节点
  nextTick(() => {
    const stage = stageRef.value
    if (!stage) return
    stage.innerHTML = ''
    stage.appendChild(clone)
    sizeClone(clone, stage)

    // 1:1 是否比「适应屏幕」更大——不大就别切状态（小图切了反而变小）
    if (baseNat) {
      const fit = fitSize(baseNat, stageBox(stage), baseIsImg)
      canActual.value = baseNat.w > fit.w + 1 || baseNat.h > fit.h + 1
    } else {
      canActual.value = false
    }
  })
}

function close() {
  visible.value = false
  mode.value = 'fit'
  canActual.value = false
  baseNat = null
}

/** 舞台内点击：点在图上→切换原始像素/适应屏幕；点在空白→关闭 */
function onStageClick(e) {
  if (e.target === stageRef.value) {
    close()
    return
  }
  if (!canActual.value) return // 已经是最清晰状态，别再切
  mode.value = mode.value === 'fit' ? 'actual' : 'fit'
  const stage = stageRef.value
  const clone = stage?.firstElementChild
  if (stage && clone) {
    sizeClone(clone, stage)
    stage.scrollTop = 0
    stage.scrollLeft = 0
  }
}

/** 拖动与点击区分：滚动/捏合时不算点击 */
function onPointerDown(e) {
  downPt = { x: e.clientX, y: e.clientY }
}
function onPointerUp(e) {
  const p = downPt
  downPt = null
  if (!p) return
  if (Math.abs(e.clientX - p.x) > 8 || Math.abs(e.clientY - p.y) > 8) return
  onStageClick(e)
}

onMounted(() => document.addEventListener('click', onClick, true))
onBeforeUnmount(() => document.removeEventListener('click', onClick, true))
</script>

<template>
  <div v-if="visible" class="lightbox" @click.self="close">
    <button type="button" class="lightbox-close" aria-label="关闭" @click.stop="close">✕</button>
    <div ref="stageRef" class="lightbox-stage" :class="{ actual: mode === 'actual' }"
      @pointerdown="onPointerDown" @pointerup="onPointerUp"></div>
    <div class="lightbox-tip">
      <template v-if="mode === 'actual'">原始像素 · 可拖动查看细节 · 点图片缩回</template>
      <template v-else-if="canActual">点图片看原始像素 · 点空白处关闭</template>
      <template v-else>已按最大清晰度显示 · 双指缩放可看细节 · 点空白处关闭</template>
    </div>
  </div>
</template>

<style scoped>
.lightbox {
  position: fixed; inset: 0; z-index: 999;
  background: rgba(10, 14, 24, .92);
  display: flex; align-items: center; justify-content: center;
  padding: 16px;
}
.lightbox-close {
  position: absolute; top: calc(12px + env(safe-area-inset-top)); right: 12px;
  width: 40px; height: 40px; border-radius: 50%;
  border: none; background: rgba(255,255,255,.14); color: #fff;
  font-size: 17px; line-height: 1; cursor: pointer; z-index: 2;
}
/* 舞台高度随图片走（白卡片贴合图片，不留大片空白）；原始像素模式下按内容撑开并可滚动 */
.lightbox-stage {
  width: 100%; max-height: 88vh;
  display: flex; align-items: center; justify-content: center;
  background: #fff; border-radius: 12px; padding: 14px;
  overflow: auto; -webkit-overflow-scrolling: touch; touch-action: pinch-zoom;
}
.lightbox-stage.actual { align-items: flex-start; justify-content: flex-start; }
.lightbox-stage :deep(svg) { max-width: 100%; height: auto; }
.lightbox-stage :deep(img) { max-width: none; max-height: none; }
/* 「原始像素」模式：SVG 不能被 max-width:100% 再夹回容器宽度
   （否则切到原始像素后 SVG 大小完全不变，而提示条却写着「原始像素」） */
.lightbox-stage.actual :deep(svg) { max-width: none; }
.lightbox-tip {
  position: absolute; bottom: calc(20px + env(safe-area-inset-bottom)); left: 0; right: 0;
  text-align: center; color: rgba(255,255,255,.75); font-size: 12px; pointer-events: none;
}
</style>
