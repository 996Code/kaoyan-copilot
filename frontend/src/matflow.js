/** 「材料/题目双区」（移动端）题组类型：材料长、做题时题面需要常驻的题型。
 *  完形（cloze）同属选择题：语段长、空位在语段里，也必须左材料右题目，
 *  否则选一个空要来回滚整页。4 个视图（模考/练习/错题/报告）统一用此判定。 */
export const MAT_FLOW_GTYPES = ['reading', 'matching', 'heading_matching', 'translation_full', 'cloze']

export function isMatFlowGroup(group) {
  return !!group && MAT_FLOW_GTYPES.includes(group.gtype || '')
}

/** 桌面端「材料左 / 选项右」双栏只对选择题型：主观题（翻译/作文）仍整宽堆叠。 */
export const CHOICE_READING_GTYPES = ['reading', 'matching', 'heading_matching', 'cloze']

export function isChoiceReadingGroup(group) {
  return !!group && CHOICE_READING_GTYPES.includes(group.gtype || '')
}
