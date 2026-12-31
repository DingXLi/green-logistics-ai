"""
门禁自证: 窄门禁基线完整性门禁必须真的会红 (iter #90 自测, 不进默认 testpaths)

这个文件验证**窄门禁基线完整性门禁**(ADR-0022) 会不会真的挡人。
理由和 ``selftest/test_gate_vision_selftest.py`` 完全一样:

    **一个只报绿的门禁没有价值。**

为什么今天要有这道门禁
----------------------
iter #89 (ADR-0021) 把「门禁视野普查」的分母换成了自动发现, 但漏了一处:
**窄门禁(TARGETED)自己的分母**还是登记册里**手写**的 ``scope_freeze``。

改之前的普查输出:

    ✅ HTTP API 契约门禁  [http-api-contract]
       视野: 1/1 = 100.0%

那个 ``1/1`` 是恒等式 —— 分母是手挑的一个文件, 分子是「它落在扫描范围里」,
而扫描范围还是从同一个仓库读出来的。**这道门禁的数字永远不可能不是 100%。**

而且普查代码里明确把窄门禁排除在范围棘轮之外
(``if frozen and concern != "TARGETED"``) —— 「视野只许变宽不许变窄」
对最容易被悄悄收窄的那批门禁, 一次都没生效过。

验证六件事
----------
1. **有牙齿** —— 门禁的读集变小(代码里少 import 一个模块) → 判红。
2. **没人在跑它** —— 找不到测试在跑这道门禁 → 判红。
3. **地板够不着** —— 手写的 scope_freeze 落在读集之外 → 判红。
4. **快照过期** —— 快照里有登记册里已经不存在的门禁 → 判红。
5. **fail-closed** —— 一道窄门禁都找不到 → 判红(规则本身坏掉了)。
6. **不误伤** —— 完好的仓库 → 判绿。

所有坏数据都写在字符串里, 落到 tmp_path 的临时仓库上再扫 ——
本文件**自己不含**任何松断言, 所以可以被松断言门禁一起管。
"""

from __future__ import annotations

import os
import sys
from typing import Any, Dict, List

import pytest

_SCRIPTS = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"
)
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import gate_baseline_integrity as gate  # noqa: E402
import read_set as rs  # noqa: E402

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ====================================================================
# 工具: 搭一个假仓库
# ====================================================================

def _make_repo(tmp_path, files: Dict[str, str]) -> str:
    """在 tmp_path 下造一个假仓库, 返回仓库根。"""
    for rel, content in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return str(tmp_path)


_GATE_SCRIPT = '''\
#!/usr/bin/env python3
"""假门禁实现: import 一个生产模块。"""
from web.backend import main  # noqa: F401
'''


def _registry(gate_id: str = "fake-narrow",
              floor: List[str] | None = None,
              script: str = "scripts/fake_gate.py") -> Dict[str, Any]:
    """一份只含一道窄门禁的登记册。"""
    return {
        "version": 1,
        "gates": [
            {
                "id": gate_id,
                "title": "假窄门禁",
                "concern": "TARGETED",
                "scope_source": {
                    "kind": "module_refs",
                    "path": script,
                },
                "scope_freeze": floor if floor is not None else ["web/backend/main.py"],
                "min_coverage_pct": 100.0,
            }
        ],
        "mirror_claims": [],
        "known_gaps": [],
    }


@pytest.fixture()
def fake_repo(tmp_path):
    """一个假仓库: 一道窄门禁 + 一个测试在跑它。"""
    repo = _make_repo(tmp_path, {
        "scripts/fake_gate.py": _GATE_SCRIPT,
        "web/backend/main.py": "from agents.core import helper\n",
        "web/backend/__init__.py": "",
        "agents/core.py": "def helper():\n    return 1\n",
        "agents/__init__.py": "",
        "tests/test_fake_gate.py": "import fake_gate  # 引用门禁脚本\n",
    })
    return repo


def _run(registry: Dict[str, Any], repo: str,
         snapshot: Dict[str, Dict[str, List[str]]]) -> Dict[str, Any]:
    return gate.check(registry, repo, snapshot)


def _snapshot_for(registry: Dict[str, Any], repo: str) -> Dict[str, Dict[str, List[str]]]:
    return rs.build_snapshot(repo, registry)["gates"]


# ====================================================================
# 1. 有牙齿: 读集变小 → 红
# ====================================================================

def test_shrinking_read_set_is_red(fake_repo):
    """门禁少 import 一个模块 → 读集变小 → 判红。

    这就是 iter #90 之前**看不见**的那类变化:
    旧普查只比「手写的地板还在不在扫描范围里」, 读集整体缩水它一点反应都没有。
    """
    registry = _registry()
    snapshot = _snapshot_for(registry, fake_repo)
    assert not _run(registry, fake_repo, snapshot)["errors"], "健康仓库被判红"

    # 让门禁不再 import 被保护模块 → 读集缩水
    gate_path = os.path.join(fake_repo, "scripts", "fake_gate.py")
    with open(gate_path, "w", encoding="utf-8") as fh:
        fh.write("# 门禁不再 import 任何生产模块\n")

    report = _run(registry, fake_repo, snapshot)
    assert report["errors"], "读集变窄了却报绿 —— 这道门禁没有牙齿"
    assert any("读集变窄" in e for e in report["errors"]), report["errors"]


def test_shrinking_read_set_also_breaks_the_floor(fake_repo):
    """读集缩到连地板都够不着 → 两条红线都报。"""
    registry = _registry()
    snapshot = _snapshot_for(registry, fake_repo)
    gate_path = os.path.join(fake_repo, "scripts", "fake_gate.py")
    with open(gate_path, "w", encoding="utf-8") as fh:
        fh.write("# 门禁不再 import 任何生产模块\n")

    report = _run(registry, fake_repo, snapshot)
    assert any("门禁读不到自己登记的目标面" in e for e in report["errors"]), \
        report["errors"]


# ====================================================================
# 2. 没人跑它 → 红
# ====================================================================

def test_gate_without_test_baseline_is_red(fake_repo):
    """没有测试在跑这道门禁 → 判红(没人跑的门禁等于不存在)。"""
    registry = _registry()
    snapshot = _snapshot_for(registry, fake_repo)
    test_path = os.path.join(fake_repo, "tests", "test_fake_gate.py")
    os.remove(test_path)

    report = _run(registry, fake_repo, snapshot)
    assert report["errors"], "没有测试在跑它却报绿"
    assert any("没有任何测试在跑" in e for e in report["errors"]), report["errors"]


# ====================================================================
# 3. 地板够不着 → 红
# ====================================================================

def test_unreachable_floor_is_red(fake_repo):
    """手写的 scope_freeze 落在读集之外 → 判红(假门禁)。"""
    registry = _registry(floor=["web/backend/nowhere.py"])
    snapshot = _snapshot_for(registry, fake_repo)

    report = _run(registry, fake_repo, snapshot)
    assert report["errors"], "冻结了一个门禁读不到的文件却报绿"
    assert any("读不到自己登记的目标面" in e for e in report["errors"]), \
        report["errors"]


# ====================================================================
# 4. 快照过期 → 红
# ====================================================================

def test_stale_snapshot_is_red(fake_repo):
    """快照里有登记册里已经不存在的门禁 → 判红。"""
    registry = _registry()
    snapshot = _snapshot_for(registry, fake_repo)
    snapshot["ghost-gate"] = {"read_set": ["web/backend/main.py"]}

    report = _run(registry, fake_repo, snapshot)
    assert report["errors"], "快照过期却报绿"
    assert any("已经不存在的门禁" in e for e in report["errors"]), report["errors"]


def test_new_gate_without_snapshot_is_red(fake_repo):
    """新增窄门禁还没落快照 → 判红(棘轮无从谈起)。"""
    registry = _registry()

    report = _run(registry, fake_repo, {})
    assert report["errors"], "新门禁没落快照却报绿"
    assert any("快照里没有" in e for e in report["errors"]), report["errors"]


# ====================================================================
# 5. fail-closed: 规则本身坏掉 → 红
# ====================================================================

def test_no_narrow_gate_is_red(fake_repo):
    """一道窄门禁都找不到 → 判红(规则坏掉了)。"""
    registry = {"version": 1, "gates": [], "mirror_claims": [], "known_gaps": []}

    report = _run(registry, fake_repo, {})
    assert report["errors"], "登记册里没有窄门禁却报绿"
    assert any("一道窄门禁都没有" in e for e in report["errors"]), report["errors"]


def test_unresolvable_scope_source_is_red(fake_repo):
    """窄门禁的 scope_source 不是 module_refs → 判红(读集算不出来)。"""
    registry = _registry()
    registry["gates"][0]["scope_source"] = {"kind": "module_const",
                                            "path": "scripts/fake_gate.py",
                                            "names": ["SCAN_PATHS"]}

    report = _run(registry, fake_repo, {})
    assert report["errors"], "读集算不出来却报绿"
    assert any("module_refs" in e for e in report["errors"]), report["errors"]


# ====================================================================
# 6. 不误伤 + 真仓库是绿的
# ====================================================================

def test_healthy_repo_is_green(fake_repo):
    """完好的仓库 → 判绿。"""
    registry = _registry()
    snapshot = _snapshot_for(registry, fake_repo)

    report = _run(registry, fake_repo, snapshot)
    assert not report["errors"], f"完好的仓库被判红: {report['errors']}"
    assert report["narrow_gate_count"] == 1


def test_real_repo_is_green():
    """真仓库自己跑一遍 → 绿(这道门禁不许只对假仓库有效)。"""
    registry = gate.load_registry()
    snapshot = rs.load_snapshot(_REPO_ROOT)

    report = gate.check(registry, _REPO_ROOT, snapshot)
    assert not report["errors"], f"真仓库被判红: {report['errors']}"
    assert report["narrow_gate_count"] >= 6, \
        f"窄门禁数量异常少: {report['narrow_gate_count']}"


def test_real_repo_read_set_is_not_a_hand_picked_single_file():
    """真仓库里窄门禁的分母**不是**手挑的那一个文件。

    这是 iter #90 的核心: 改之前每道窄门禁都报「视野 1/1 = 100%」——
    分母是登记册里手写的单文件清单。现在分母是自动数出来的目标面。
    """
    registry = gate.load_registry()
    for gate_entry in gate.targeted_gates(registry):
        script, err = rs.targeted_script(gate_entry)
        assert not err, err
        target, errors = rs.universe(_REPO_ROOT, gate_entry, script)
        assert target, f"{gate_entry.get('id')} 的目标面是空的"
        assert not errors, f"{gate_entry.get('id')} 的目标面不可信: {errors}"
