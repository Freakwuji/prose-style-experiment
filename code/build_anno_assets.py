# -*- coding: utf-8 -*-
"""把 `anno_ui.py` 里的点评引擎摊成静态文件，给**站根**那张手写页用。

（11 个 /eval/ 页面是生成器内联的；站根 index.html 是手写的，就挂外部文件。）

用法：
    python code/build_anno_assets.py
产物：
    cloudbase/site/anno.css
    cloudbase/site/anno.js
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from anno_ui import ANNO_CSS, ANNO_JS  # noqa: E402

SITE = ROOT / "cloudbase" / "site"


def main() -> int:
    (SITE / "anno.css").write_text(ANNO_CSS.lstrip("\n"), encoding="utf-8")
    (SITE / "anno.js").write_text(ANNO_JS.lstrip("\n"), encoding="utf-8")
    print(f"已写 {SITE/'anno.css'}（{len(ANNO_CSS)} B）、{SITE/'anno.js'}（{len(ANNO_JS)} B）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
