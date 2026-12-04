"""把库中已生成的考点内容导出为代码常量（app/core/kp_content_data.py），随 git 走。

更新流程：后台跑 scripts/gen_kp_content.py 生成 → 本脚本导出 → git 提交；
bootstrap 启动时把常量填充到 description 为空的考点（内容随代码走，部署即有）。

用法（backend 目录）：
  .venv/bin/python scripts/export_kp_content.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import KnowledgePoint, Module, Subject  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "app" / "core" / "kp_content_data.py"
HEADER = (
    '"""考点讲解内容常量（LLM 预生成后固化随代码走；bootstrap 启动时填充到 description 为空的考点）。\n'
    "\n"
    "键：(subject_code, 考点名)。更新流程：后台跑 scripts/gen_kp_content.py 后重新导出本文件。\n"
    '"""\n'
    "\n"
    "KP_CONTENT = {}\n"
)


def main():
    with SessionLocal() as s:
        rows = s.execute(
            select(Subject.code, KnowledgePoint.name, KnowledgePoint.description)
            .join(Module, KnowledgePoint.module_id == Module.id)
            .join(Subject, Module.subject_id == Subject.id)
            .where(KnowledgePoint.description.is_not(None))
            .order_by(Subject.code, KnowledgePoint.id)
        ).all()
        with open(OUT, "w", encoding="utf-8") as f:
            f.write(HEADER)
            f.write("KP_CONTENT.update({\n")
            for code, name, desc in rows:
                key = f"({code!r}, {name!r})"
                f.write(f"    {key}: {desc!r},\n")
            f.write("})\n")
        print(f"导出 {len(rows)} 条考点内容 -> {OUT}")


if __name__ == "__main__":
    main()
