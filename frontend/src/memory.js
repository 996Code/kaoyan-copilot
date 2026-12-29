/** 轻量本地记忆：筛选条件 / 滚动位置 / 做题进度，跨刷新与重进恢复。
 *
 *  按考试域隔离：断点续刷、科目筛选、复习游标都跟当前考试体系绑定。
 *  考研的练习断点不该出现在会计域的首页「继续练习」里——所以 key 带上域后缀。
 *  （切换考试体系时各自保留自己的一份状态，来回切也不丢。） */

import { getTrack } from './track.js'

const PREFIX = 'ky_mem_'

/** 域后缀：当前考试域；取不到就回落到考研（与 track.js 的默认值一致） */
function scope() {
  try {
    return getTrack() || 'kaoyan'
  } catch {
    return 'kaoyan'
  }
}

function scopedKey(key) {
  return `${PREFIX}${scope()}_${key}`
}

/** 旧版本没有域后缀（ky_mem_pf_session 之类）。按域隔离上线前写下的数据一律属考研域，
 *  迁移到 kaoyan 命名空间后再删旧键；其余域不继承这批历史数据。
 *  只在 kaoyan 命名空间还没有该键时迁移（域内已有值优先，别用旧键覆盖）。 */
const LEGACY_TRACK = 'kaoyan'

function migrateLegacy(key) {
  try {
    const legacy = localStorage.getItem(PREFIX + key)
    if (legacy === null) return null
    const target = `${PREFIX}${LEGACY_TRACK}_${key}`
    if (localStorage.getItem(target) === null) localStorage.setItem(target, legacy)
    localStorage.removeItem(PREFIX + key)
    return legacy
  } catch {
    return null
  }
}

export function remember(key, value) {
  try {
    localStorage.setItem(scopedKey(key), JSON.stringify(value))
  } catch { /* 忽略容量/隐私模式异常 */ }
}

export function recall(key, defaultValue = null) {
  try {
    const raw = localStorage.getItem(scopedKey(key))
    if (raw !== null) {
      // 域内已有值 → 顺手清掉旧版无后缀的遗留键（别让旧键一直留着占地方）
      if (scope() === LEGACY_TRACK) localStorage.removeItem(PREFIX + key)
      return JSON.parse(raw)
    }
    if (scope() === LEGACY_TRACK) {
      const legacy = migrateLegacy(key)
      if (legacy !== null) return JSON.parse(legacy)
    }
    return defaultValue
  } catch {
    return defaultValue
  }
}
