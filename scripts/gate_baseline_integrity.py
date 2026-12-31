#!/usr/bin/env python3
"""
gate_baseline_integrity.py — **窄门禁的基线完整性门禁** (iter #90 / ADR-0022)

这道门禁要证明的命题
---------------------
    **「一道窄门禁的视野」不是登记册里手写的一句话。**

iter #88 (ADR-0020) 造了门禁视野普查, iter #89 (ADR-0021) 给普查的**分母**
换成了自动发现。但 iter #89 漏了一处 —— **窄门禁(TARGETED)自己的分母**
还是登记册里**手写**的 ``scope_freeze`` 清单。

改之前的普查实际输出:

    ✅ HTTP API 契约门禁  [http-api-contract]
       实际扫描: scripts/gen_http_contract.py, tests, web/backend/main.py
       视野: 1/1 = 100.0%   (自报门槛 100.0%)

那个 ``1`` 是**手挑的一个文件**, 扫描范围是**从同一个仓库自动读出来的** ——
所以这个 100% 不可能是别的数。它不是度量, 是恒等式。
更要命的是, 普查代码里把窄门禁**显式排除**在范围棘轮之外:

    if frozen and concern != "TARGETED":   # ← 窄门禁被跳过

于是「视野只许变宽不许变窄」这条承诺, 对**最容易被悄悄收窄**的那批门禁,
一次都没生效过 —— 收窄了照样绿灯。

四条红线(fail-closed)
----------------------
1. **没有测试基线** —— 找不到任何测试在跑这道门禁 → 红
   (一道没人跑的门禁, 和不存在的门禁没有区别)
2. **地板够不着** —— 手写的 ``scope_freeze`` 落在自动推导出的读集之外 → 红
   (你冻结了一个门禁根本不会打开的文件 = 假门禁)
3. **读集变窄** —— 当前读集比 ``config/gate_read_set.json`` 快照里的更小 → 红
   (棘轮比的是「今天 vs 那天」, 不是「今天 vs 自己」, 所以它才有牙齿)
4. **快照过期** —— 快照里有登记册里已经不存在的门禁 → 红

外加两条自检:
- **一道窄门禁都找不到** → 红(规则本身坏掉了)
- **新窄门禁没落快照** → 红(它的读集还没被记下来, 棘轮无从谈起)

跑法
----
    python scripts/gate_baseline_integrity.py
    python scripts/gate_baseline_integrity.py --json
    python scripts/gate_baseline_integrity.py --write   # 刷新读集快照
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict, List, Set

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import read_set as gb  # noqa: E402

_REPO_ROOT = os.path.dirname(_SCRIPTS_DIR)
REGISTRY_PATH = os.path.join(_REPO_ROOT, "config", "gate_vision.json")

# 这道门禁自己的扫描范围: 登记册(config/) + 读集快照(config/) +
# 窄门禁的实现脚本(scripts/)。扫描范围写在代码里, 不抄登记册。
SCAN_PATHS = ["scripts", "config"]


# ====================================================================
# 1. 登记册
# ====================================================================

def load_registry(path: str = REGISTRY_PATH) -> Dict[str, Any]:
    if not os.path.exists(path):
        return {"gates": []}
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    data.setdefault("gates", [])
    return data


def targeted_gates(registry: Dict[str, Any]) -> List[Dict[str, Any]]:
    """登记册里所有窄门禁(TARGETED)。"""
    return [g for g in registry.get("gates", []) if g.get("concern") == "TARGETED"]


# ====================================================================
# 2. 单道窄门禁的检查
# ====================================================================

def check_gate(gate: Dict[str, Any], repo_root: str,
               snapshot: Dict[str, Dict[str, List[str]]]) -> Dict[str, Any]:
    """一道窄门禁 → 检查结果。"""
    gid = str(gate.get("id", "?"))
    errors: List[str] = []

    script, err = gb.targeted_script(gate)
    if err:
        return {"id": gid, "script": "", "read_set": [], "baseline_tests": [],
                "floor": [], "errors": [f"[{gid}] {err}"]}

    reads = gb.read_set(repo_root, script)
    tests = gb.baseline_tests(repo_root, script)
    floor = [str(f) for f in (gate.get("scope_freeze") or [])]

    # ---- 红线 1: 没人跑这道门禁 ----
    if not tests:
        errors.append(
            f"[{gid}] 没有任何测试在跑 {script} —— "
            f"没有测试基线的门禁, 和不存在的门禁没有区别"
        )

    universe, uerr = gb.universe(repo_root, gate, script)
    for u in uerr:
        errors.append(f"[{gid}] {u}")

    # ---- 红线 2: 地板够不着 ----
    if not floor:
        errors.append(
            f"[{gid}] 没有写 scope_freeze —— 窄门禁必须声明它当初要守住的"
            f"那几个文件, 那才是它的地板"
        )
    else:
        unreachable = [f for f in floor if not _reachable(f, universe)]
        if unreachable:
            errors.append(
                f"[{gid}] 门禁读不到自己登记的目标面了: {', '.join(unreachable)} —— "
                f"你冻结了一个门禁根本不会打开的文件(假门禁)"
            )
    # ---- 红线 3: 读集变窄 ----
    frozen = list((snapshot.get(gid) or {}).get("read_set") or [])
    if not frozen:
        errors.append(
            f"[{gid}] 快照里没有这道门禁的读集 —— 新增窄门禁必须先跑一次 "
            f"`python scripts/gate_baseline_integrity.py --write` 把读集记下来"
        )
    else:
        shrunk = [f for f in frozen if not _reachable(f, universe)]
        if shrunk:
            errors.append(
                f"[{gid}] 读集变窄了: {', '.join(shrunk[:6])}"
                + (f" ... 等 {len(shrunk)} 个" if len(shrunk) > 6 else "")
                + " —— 门禁当初看得见的东西, 现在看不见了"
            )

    return {
        "id": gid,
        "script": script,
        "read_set": reads,
        "baseline_tests": tests,
        "floor": floor,
        "universe": universe,
        "errors": errors,
    }


def _universe(gate: Dict[str, Any], repo_root: str, script: str,
              reads: List[str], tests: List[str]) -> List[str]:
    """这道窄门禁的自动目标面(读集 ∪ 测试基线触及的生产文件)。"""
    universe: Set[str] = set(reads)
    for test_rel in tests:
        universe.update(gb.read_set(repo_root, test_rel))
    if universe:
        return sorted(universe)
    # 不读生产代码的门禁(比如测试顺序门禁)→ 目标面就是它的扫描面
    return sorted(s for s in gb.literal_paths(repo_root, script) if s != script)


def _reachable(target: str, universe: List[str]) -> bool:
    """target 有没有被 universe 覆盖。

    地板可以是文件(``web/backend/main.py``)也可以是目录(``tests``) ——
    目录算「被覆盖」的条件是: 目标面里有东西在它下面。
    """
    target = target.rstrip("/")
    if target.endswith(".py"):
        return target in universe
    return any(u == target or u.startswith(target + "/") for u in universe)


# ====================================================================
# 3. 全量检查
# ====================================================================

def check(registry: Dict[str, Any], repo_root: str,
          snapshot: Dict[str, Dict[str, List[str]]]) -> Dict[str, Any]:
    """检查登记册里所有窄门禁。"""
    errors: List[str] = []
    gates = targeted_gates(registry)

    # ---- 自检: 一道窄门禁都找不到 → 规则本身坏了 ----
    if not gates:
        errors.append(
            "登记册里一道窄门禁都没有 —— 判定规则坏掉了, "
            "所有窄门禁都会「因为查不到」而蒙混过关"
        )

    results = [check_gate(gate, repo_root, snapshot) for gate in gates]

    # ---- 红线 4: 快照过期(快照里有登记册里已经不存在的门禁) ----
    known = {str(g.get("id")) for g in gates}
    for gid in sorted(snapshot):
        if gid not in known:
            errors.append(
                f"快照里有登记册里已经不存在的门禁: {gid} —— "
                f"登记册改了但快照没更新(要么把门禁加回来, 要么 --write 刷新)"
            )

    for res in results:
        errors.extend(res["errors"])

    return {
        "gates": results,
        "errors": errors,
        "narrow_gate_count": len(gates),
    }


# ====================================================================
# 4. 输出
# ====================================================================

def print_report(report: Dict[str, Any]) -> None:
    print("窄门禁基线完整性门禁 (ADR-0022) —「窄门禁的视野不许是手写的」")
    print("=" * 68)
    for gate in report["gates"]:
        _print_gate(gate)
    if report["errors"]:
        print("\n❌ 校验失败(fail-closed):")
        for err in report["errors"]:
            print(f"  - {err}")
        return
    print(f"\n✅ {report['narrow_gate_count']} 道窄门禁的分母都是自动数出来的: "
          f"有测试在跑它、地板够得到、读集没变窄。")


def _print_gate(gate: Dict[str, Any]) -> None:
    flag = "❌" if gate["errors"] else "✅"
    print(f"\n{flag} {gate['id']}")
    print(f"   门禁实现: {gate['script']}")
    reads = gate.get("read_set") or []
    print(f"   真实读集: {len(reads)} 个生产文件(自动数出)")
    tests = gate.get("baseline_tests") or []
    print(f"   测试基线: {', '.join(tests) if tests else '(无) ← 没人跑它'}")
    floor = gate.get("floor") or []
    print(f"   地板(scope_freeze): {', '.join(floor) if floor else '(没写)'}")
    for err in gate["errors"]:
        print(f"   → {err}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="窄门禁基线完整性门禁: 分母必须是自动数出来的")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--write", action="store_true",
                        help="按当前代码刷新读集快照(config/gate_read_set.json)")
    args = parser.parse_args()

    registry = load_registry()

    if args.write:
        snapshot = gb.build_snapshot(_REPO_ROOT, registry)
        path = os.path.join(_REPO_ROOT, gb.SNAPSHOT_REL)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(snapshot, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        print(f"已刷新读集快照: {gb.SNAPSHOT_REL}")
        return 0

    report = check(registry, _REPO_ROOT, gb.load_snapshot(_REPO_ROOT))

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1 if report["errors"] else 0

    print_report(report)
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
