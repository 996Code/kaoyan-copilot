"""把软考四科的题库固化成随 git 走的 fixture（服务器部署用）。

**为什么需要固化**
----------------
`data/raw/` 在 .gitignore 里（原始题库约 1 GB，不入库）。服务器部署只做
`git pull && ./update.sh` —— 新科目若没有 fixture，部署后就是空的。

固化的是**真题部分**（sourceType='real'）**与原创模拟卷**（sourceType='mock'）：
  * 客观题（综合知识）、案例大题（含背景与参考答案）、论文（含写作要点）；
  * **模拟卷也固化** —— 它是上游的原创题（不是真题），但**有题干、有选项、
    有答案**（实测四科模拟题共 975 道：分析师 150 / 架构师 525 / 网规师 150 /
    规管师 150），是可练的题，不该在服务器上凭空消失。
    代价是 fixture 体积增加约 780 KB（gzip 后约 200 KB）—— 换「四科模拟卷
    在服务器上同样存在」，值。
  * `sourceFile` 字段去掉（URL 溯源信息，服务器用不上）。

**模拟案例/论文不固化**：上游的模拟案例（各科 6 条）只有「考点提纲」没有答案，
模拟论文（各科 4~28 条）虽有写作要点但题面是提纲 —— 都是不可作答的占位，
放进 fixture 只会让学生看到「没有参考答案的题」。

用法（backend 目录）：
  .venv/bin/python -I scripts/export_soft_exam_fixtures.py            # 导出
  .venv/bin/python -I scripts/export_soft_exam_fixtures.py --check    # 只校验体积
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.soft_exam import SUBJECTS  # noqa: E402

_ROOT = Path(__file__).resolve().parents[2]
_RAW = _ROOT / "data/raw/ruankao/data"
_FIXTURES = Path(__file__).resolve().parent / "fixtures"

DROP_FIELDS = {"sourceFile"}


def slim(obj: dict) -> dict:
    return {k: v for k, v in obj.items() if k not in DROP_FIELDS}


def main(check: bool) -> None:
    _FIXTURES.mkdir(parents=True, exist_ok=True)
    for sub in SUBJECTS:
        raw = _RAW / sub.bank
        if not raw.exists():
            print(f"⚠️  跳过 {sub.code}：{raw} 不存在")
            continue
        data = json.loads(raw.read_text(encoding="utf-8"))
        # **模拟卷只固化客观题**（choices 段）—— 案例/论文的模拟题是提纲占位，
        # 不可作答（见模块文档）。
        out = {
            "schemaVersion": data.get("schemaVersion", 1),
            "subject": data.get("subject") or {"id": sub.code, "name": sub.name},
            "note": "软考高级资格题库（真题 + 客观模拟卷；sourceFile 已去）。仅供个人学习交流。",
            "choices": [slim(x) for x in data.get("choices") or []],
            "cases": [slim(x) for x in data.get("cases") or [] if x.get("sourceType") == "real"],
            "essays": [slim(x) for x in data.get("essays") or [] if x.get("sourceType") == "real"],
        }
        path = _FIXTURES / f"ruankao_{sub.code}.json"
        text = json.dumps(out, ensure_ascii=False, indent=1)
        size = len(text.encode())
        n_real = sum(1 for x in out["choices"] if x.get("sourceType") == "real")
        n_mock = len(out["choices"]) - n_real
        if check:
            print(f"  {sub.code}: 预估 {size/1024:.0f}K（选择 {len(out['choices'])} "
                  f"[真题 {n_real} + 模拟 {n_mock}] / 案例 {len(out['cases'])} / 论文 {len(out['essays'])}）")
            continue
        path.write_text(text, encoding="utf-8")
        print(f"✅ {sub.code} → {path.name}（{size/1024:.0f}K）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只打印体积，不写文件")
    main(ap.parse_args().check)
