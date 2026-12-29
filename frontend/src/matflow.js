/** 「材料/题目双区」（移动端）题组类型：材料长、做题时题面需要常驻的题型。
 *  完形（cloze）同属选择题：语段长、空位在语段里，也必须左材料右题目，
 *  否则选一个空要来回滚整页。4 个视图（模考/练习/错题/报告）统一用此判定。
 *  gwy_data = 公务员资料分析共享材料（一整张统计表 + 5 道题），同理。
 *  chuji_material = 会计材料型（一段资料 + N 道客观题）；
 *  chuji_calc = 会计计算/简答题（长资料 + 分步主观作答）——两者材料都很长，
 *  题面必须常驻，否则每答一小问就要滚回材料。
 *  case = 软考案例分析（长背景材料 + N 道主观小问）——同一诉求：
 *  材料要对照着看，但小问（问题1/问题2…）必须常驻，否则每答一问都要翻回背景。
 *  soft_passage = 软考客观题的**共享材料段**（架构师 2024 上半年 #69-70 的作业表、
 *  #71-75 的英文 data dictionary 段落）——同一诉求，材料里还含表格。
 *
 *  **没有材料就不进双区**：知识型问答（题面自足，如「采购管理的活动有哪些？」）
 *  没有背景可对照 —— 硬塞进双区只会留一个空左栏，题面被挤到半屏。
 */
export const MAT_FLOW_GTYPES = [
  'reading', 'matching', 'heading_matching', 'translation_full', 'cloze',
  'shenlun_material', 'gwy_data', 'chuji_material', 'chuji_calc', 'case',
  'soft_passage',
]

export function isMatFlowGroup(group) {
  return !!group && !!group.material && MAT_FLOW_GTYPES.includes(group.gtype || '')
}

/** 桌面端「材料左 / 选项右」双栏：材料长、题面必须能对照材料。
 *  gwy_data（公考资料分析）/ chuji_material（会计材料型客观题）每题有独立选项 → 对照表格作答。
 *  chuji_calc（会计计算/简答题）虽为主观题，但材料是长案例、题面要对着资料写
 *  —— 同样要双栏，否则材料一屏撑到底下、题目被推到屏幕外。
 *  case（软考案例分析）同理：背景材料长，小问要对照背景作答；
 *  整宽堆叠时切到下一小问会把页面滚回顶部，用户得重新翻背景。
 *  翻译/作文（translation_full / gz_essay / writing）材料本身就是题目 → 整宽堆叠。 */
export const MAT_DESK_2COL_GTYPES = [
  'reading', 'matching', 'heading_matching', 'cloze', 'gwy_data',
  'chuji_material', 'chuji_calc', 'case', 'soft_passage',
]

export function isDesk2ColGroup(group) {
  return !!group && !!group.material && MAT_DESK_2COL_GTYPES.includes(group.gtype || '')
}

/** 兼容旧名：等同于桌面双栏判定 */
export function isChoiceReadingGroup(group) {
  return isDesk2ColGroup(group)
}
