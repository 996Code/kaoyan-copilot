/** 考试类别（track）：kaoyan（管综+英二）｜ gaoxiang（软考高项）。
 *  登录页选择后写入 cookie + localStorage，下次登录自动选中；
 *  各页面按 track 过滤科目、裁剪考研专属入口（背单词等）。 */

export const TRACKS = {
  kaoyan: { name: '考研冲刺', short: '考研', desc: '199 管综 + 英语二' },
  gaoxiang: { name: '高项备考', short: '高项', desc: '信息系统项目管理师' },
}

const KEY = 'kaoyan_track'

export function getTrack() {
  // cookie 优先（跨子域/持久策略与 localStorage 双写，读任一即可）
  const m = document.cookie.match(new RegExp('(?:^|; )' + KEY + '=([^;]*)'))
  const v = m ? decodeURIComponent(m[1]) : localStorage.getItem(KEY)
  return v === 'gaoxiang' ? 'gaoxiang' : 'kaoyan'
}

export function setTrack(track) {
  const v = TRACKS[track] ? track : 'kaoyan'
  localStorage.setItem(KEY, v)
  document.cookie = `${KEY}=${v}; path=/; max-age=31536000; samesite=lax`
}

/** 科目代号 → 展示名（完整/简短）。高项等新科目回退用后端 name。 */
export const SUBJECT_LABEL = { gz199: '管综', en2: '英二', gaoxiang: '高项' }
export const SUBJECT_SHORT = { gz199: '199 管综', en2: '英语二', gaoxiang: '高项综合' }
export function subjectLabel(code) { return SUBJECT_LABEL[code] || code }
export function subjectShort(code, name) { return SUBJECT_SHORT[code] || name || code }

/** 按当前考试类别过滤科目列表（/api/subjects 返回带 track）。 */
export function subjectsForTrack(subjects, track = getTrack()) {
  return (subjects || []).filter((s) => (s.track || 'kaoyan') === track)
}
