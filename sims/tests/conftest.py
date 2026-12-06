# -*- coding: utf-8 -*-
"""2.6 单元测试共享 fixtures：导入路径处理。

口径与 sims/host/visual_check_2_4.py L18-19 一致：把仓库根加入 sys.path，
测试文件统一用 `from sims.plant import ...` 导入，不引入第二套导入口径。
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
