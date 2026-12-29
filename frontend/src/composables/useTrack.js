/** 响应式的「当前考试体系」入口。
 *
 *  背景：平台已接入考研 / 高项 / 会计 / 公考四个体系，页面内容必须跟着当前体系走。
 *  以前各视图在 setup 里 `const track = getTrack()` 快照一次，切体系后页面还停在上一个
 *  体系的数据上（目标页显示成「公务员考试目标 / 行测 / 申论」）。
 *
 *  现在 track.js 里 currentTrack 是响应式单例，这里把它包成视图友好的形式：
 *  - useTrack()：拿到 track / cfg / has()，在 computed 里用会自动跟随切换；
 *  - watchTrack()：切体系时回调，重新拉数据（各视图各自实现重载逻辑）。 */

import { computed, watch } from 'vue'
import { currentTrack, trackCfg, has as cfgHas, isRankingBased as cfgRanking } from '../track.js'

export function useTrack() {
  const track = computed(() => currentTrack.value)
  const cfg = computed(() => trackCfg(currentTrack.value))
  const has = (feature) => cfgHas(feature, currentTrack.value)
  const isRankingBased = computed(() => cfgRanking(currentTrack.value))
  return { track, cfg, has, isRankingBased }
}

/** 考试体系切换时重跑回调（重拉数据 / 重置筛选）。
 *  flush:'post' 保证 DOM 已更新后再跑，避免视图里读到的还是旧体系的 DOM。 */
export function watchTrack(fn, opts = {}) {
  return watch(currentTrack, (v, old) => fn(v, old), { flush: 'post', ...opts })
}
