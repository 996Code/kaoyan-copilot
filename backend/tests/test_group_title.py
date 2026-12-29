"""题组标题不能把重建脚本的内部标记（`__CASE__<期次> …`）露给学生。"""
from app.core.paper_choice import clean_group_title


def test_clean_group_title_strips_internal_mark():
    assert clean_group_title("__CASE__2024年上半年 软件架构设计与评估") == "2024年上半年 软件架构设计与评估"
    assert clean_group_title("__ESSAY__2024年下半年 论文") == "2024年下半年 论文"
    assert clean_group_title("  普通标题 ") == "普通标题"
    assert clean_group_title(None) == ""
    # 中间出现的双下划线不动（只剥开头的大写标记）
    assert clean_group_title("试题__X__1") == "试题__X__1"
