"""
门禁自证: 门禁登记完备性门禁必须真的会红 (iter #89 自测, 不进默认 testpaths)

这个文件验证**门禁登记完备性门禁**(ADR-0021) 会不会真的挡人。
理由和 ``selftest/test_gate_vision_selftest.py`` 完全一样:

    **一个只报绿的门禁没有价值。**

为什么今天要有这道门禁
--------------------
iter #88 的门禁视野普查(ADR-0020)最后打印:

    ✅ 每道门禁的视野都覆盖了它该管的全集

但那天仓库里实际有 **13 道门禁**, 普查只算了 **3 道** ——
因为普查只认登记册里登记过的门禁, 登记册漏了 9 道, 而**没有任何东西会发现**。
这跟 ADR-0019 的教训一模一样: 分母必须是「全部」, 不是「我看得见的那部分」。

验证六件事
----------
1. **有牙齿** —— 自动发现到的门禁没登记 → 判红。
2. **不误伤** —— 门禁都登记在案 → 判绿。
3. **fail-closed** —— 登记项没写 discovery → 判红。
4. **登记过期** —— 登记册指向一个不存在的 step → 判红。
5. **孤儿门禁** —— scripts/ 下像门禁, 但没有任何 CI step 调用它 → 判红。
6. **发现规则本身坏了** —— 一道门禁都发现不到 → 判红
   (否则「全部都普查过了」会变成一句永远成立的话)。

所有坏数据都写在字符串里, 落到 tmp_path 的临时仓库上再扫 ——
本文件**自己不含**任何松断言, 所以可以被松断言门禁一起管。
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict, List, Optional

import pytest

_SCRIPTS = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"
)
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import gate_registry_completeness as gate  # noqa: E402
import registry_discovery as disc  # noqa: E402


# ====================================================================
# 工具: 搭一个假仓库
# ====================================================================

_WORKFLOW = """\
name: CI
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - name: Set up Python
        run: |
          python -V
      - name: Fake lint gate (iter #1)
        run: |
          python scripts/fake_gate.py
"""

_GATE_SCRIPT = """\
#!/usr/bin/env python3
\"\"\"假的门禁实现。\"\"\"


def main() -> int:
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
"""


def _write(root, rel: str, content: str) -> None:
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)


def _fake_repo(tmp_path, with_gate: bool = True,
               registry: Optional[Dict[str, Any]] = None) -> str:
    """在 tmp_path 下造一个假仓库, 返回仓库根。

    ``with_gate=False`` → 仓库里一道门禁都没有(用来验证「发现规则坏了」的红)。
    """
    root = str(tmp_path)
    _write(root, ".github/workflows/ci-cd.yml",
           _WORKFLOW if with_gate else "name: CI\njobs: {}\n")
    if with_gate:
        _write(root, "scripts/fake_gate.py", _GATE_SCRIPT)
    if registry is not None:
        _write(root, "config/gate_vision.json",
               json.dumps(registry, ensure_ascii=False, indent=2))
    return root


def _claim_step(step: str) -> List[Dict[str, str]]:
    return [{
        "kind": "workflow_step",
        "path": ".github/workflows/ci-cd.yml",
        "step": step,
    }]


def _claim_script(path: str) -> List[Dict[str, str]]:
    return [{"kind": "script", "path": path}]


def _run_check(root: str, registry: Dict[str, Any]) -> Dict[str, Any]:
    """在假仓库上跑一次检查(临时改环境变量指过去)。"""
    old_root = os.environ.get("GATE_REPO_ROOT")
    old_registry = os.environ.get("GATE_REGISTRY_PATH")
    os.environ["GATE_REPO_ROOT"] = root
    registry_path = os.path.join(root, "config", "gate_vision.json")
    os.environ["GATE_REGISTRY_PATH"] = registry_path
    try:
        # registry_discovery 的仓库根在 import 时就定死了 → 现场改一下
        disc._REPO_ROOT = root
        return gate.check(registry)
    finally:
        if old_root is None:
            os.environ.pop("GATE_REPO_ROOT", None)
        else:
            os.environ["GATE_REPO_ROOT"] = old_root
        if old_registry is None:
            os.environ.pop("GATE_REGISTRY_PATH", None)
        else:
            os.environ["GATE_REGISTRY_PATH"] = old_registry
        disc._REPO_ROOT = os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))


# ====================================================================
# 1. 有牙齿
# ====================================================================

def test_unregistered_gate_is_red(tmp_path):
    """发现到的门禁没登记 → 必须判红。"""
    root = _fake_repo(tmp_path, registry={"version": 2, "gates": [], "known_gaps": []})
    report = _run_check(root, {"version": 2, "gates": [], "known_gaps": []})

    assert report["violations"], "没登记的门禁必须被判红, 但报告是空的"
    joined = " ".join(report["violations"])
    assert "Fake lint gate (iter #1)" in joined
    assert "scripts/fake_gate.py" in joined


def test_registered_gate_is_green(tmp_path):
    """门禁都登记在案 → 必须判绿(不误伤)。"""
    registry = {
        "version": 2,
        "gates": [{
            "id": "fake-gate",
            "title": "假门禁",
            "concern": "ALL_PY",
            "scope_source": {"kind": "module_const", "path": "scripts/fake_gate.py",
                             "names": ["SCAN_PATHS"]},
            "min_coverage_pct": 100.0,
            "discovery": _claim_step("Fake lint gate (iter #1)") + _claim_script(
                "scripts/fake_gate.py"),
        }],
        "known_gaps": [],
        "mirror_claims": [],
    }
    root = _fake_repo(tmp_path, registry=registry)
    report = _run_check(root, registry)

    assert report["violations"] == []
    assert report["errors"] == []


# ====================================================================
# 2. fail-closed
# ====================================================================

def test_missing_discovery_is_error(tmp_path):
    """登记项没写「自己是怎么被发现的」→ 判红。"""
    registry = {
        "version": 2,
        "gates": [{
            "id": "fake-gate",
            "title": "假门禁",
            "concern": "ALL_PY",
            "scope_source": {"kind": "module_const", "path": "scripts/fake_gate.py",
                             "names": ["SCAN_PATHS"]},
            "min_coverage_pct": 100.0,
        }],
        "known_gaps": [],
    }
    root = _fake_repo(tmp_path, registry=registry)
    report = _run_check(root, registry)

    assert report["errors"], "没写 discovery 的登记项必须判红"
    assert "fake-gate" in " ".join(report["errors"])


def test_stale_discovery_is_error(tmp_path):
    """登记册指向一个已经不存在的 step → 判红(登记过期)。"""
    registry = {
        "version": 2,
        "gates": [{
            "id": "fake-gate",
            "title": "假门禁",
            "concern": "ALL_PY",
            "scope_source": {"kind": "module_const", "path": "scripts/fake_gate.py",
                             "names": ["SCAN_PATHS"]},
            "min_coverage_pct": 100.0,
            "discovery": _claim_step("Gate that was deleted yesterday"),
        }],
        "known_gaps": [],
    }
    root = _fake_repo(tmp_path, registry=registry)
    report = _run_check(root, registry)

    assert report["errors"], "过期登记必须判红"
    assert "登记过期" in " ".join(report["errors"])


# ====================================================================
# 3. 孤儿门禁 + 发现规则自检
# ====================================================================

def test_orphan_gate_script_is_red(tmp_path):
    """scripts/ 下像门禁, 但没有任何 CI step 调用它 → 判红。

    这是最丢人的一种漏洞: 门禁脚本写完了, 忘了接进 workflow,
    于是它一道都挡不住 —— 但所有人都会以为「有这道门禁」。
    """
    root = _fake_repo(tmp_path, with_gate=False, registry={"version": 2, "gates": []})
    _write(root, "scripts/orphan_gate.py", _GATE_SCRIPT)
    registry = {"version": 2, "gates": [], "known_gaps": []}
    report = _run_check(root, registry)

    assert report["violations"], "孤儿门禁必须被判红"
    assert "孤儿门禁" in " ".join(report["violations"])


def test_zero_discovered_gates_is_error(tmp_path):
    """一道门禁都发现不到 → 判红(发现规则本身坏了)。"""
    root = _fake_repo(tmp_path, with_gate=False)
    registry = {"version": 2, "gates": [], "known_gaps": []}
    report = _run_check(root, registry)

    assert report["errors"], "发现规则坏了必须判红"
    assert "自动发现到的门禁数是 0" in " ".join(report["errors"])
