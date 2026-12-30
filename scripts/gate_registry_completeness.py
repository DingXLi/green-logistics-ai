#!/usr/bin/env python3
"""
gate_registry_completeness.py — **门禁登记完备性门禁** (iter #89 / ADR-0021)

这个门禁要证明的命题
--------------------
    **「每道门禁都被普查过」这句话, 本身也必须可验证。**

iter #88 (ADR-0020) 造了「门禁视野普查」, 最后打印:

    ✅ 每道门禁的视野都覆盖了它该管的全集

但那天仓库里实际有 **13 道门禁**, 普查只算了 **3 道** ——
因为普查只认 ``config/gate_vision.json`` 里登记过的门禁。
**登记册里没写的那 9 道门禁, 普查根本不知道它们存在。**

这就是 ADR-0019 那条教训的原样复发:

    「我消灭了一整类」必须能用 ``命中数 / 总数`` 证明,
    且分母是**全部**, 不是「我看得见的那部分」。

它和 ADR-0020 是同一个洞的两层
-----------------------------
- ADR-0020: 「一道门禁的视野可能不够」→ 普查每道门禁的视野。
- ADR-0021(今天): 「**普查本身可能漏掉门禁**」→ 门禁清单必须和登记册对得上。

**普查的说服力来自它的分母。分母是登记册, 登记册就只是另一份「我看得见的那部分」。**
所以今天把分母换成**从 CI 和 scripts/ 自动发现出来的**清单 ——
发现规则写在代码里, 不抄任何登记册。

四条红线(fail-closed)
----------------------
1. **没登记** —— 自动发现到的门禁, 登记册里没有 → 红
   (「这道门禁从来没被算过视野」)
2. **没声明** —— 登记册里的门禁没写自己是怎么被发现的 → 红
3. **登记过期** —— 登记册声称的门禁(某个 step / 某个脚本)已经不存在了 → 红
4. **孤儿门禁** —— ``scripts/`` 下长得像门禁, 但没有任何 CI step 调用它 → 红
   (写了门禁脚本却忘了接进 workflow = 这道门禁根本不存在)

再加一条**自检**: 自动发现的门禁数为 0 → 红
(发现规则本身坏掉了, 全部门禁都会被「普查通过」蒙混过去)

跑法
----
    python scripts/gate_registry_completeness.py
    python scripts/gate_registry_completeness.py --json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import registry_discovery as disc  # noqa: E402

_REPO_ROOT = disc._REPO_ROOT
# 登记册路径: 默认在仓库根的 config/ 下; 测试时可以用 GATE_REGISTRY_PATH 指到别处
REGISTRY_PATH = os.environ.get("GATE_REGISTRY_PATH") or os.path.join(
    _REPO_ROOT, "config", "gate_vision.json"
)

# 这道门禁自己的扫描范围: 自动发现靠的是 scripts/ 下的脚本 + .github/workflows/
# 里的 step, 核对靠的是 config/ 里的登记册。
SCAN_PATHS = ["scripts", ".github/workflows", "config"]


def load_registry(path: str = REGISTRY_PATH) -> Dict[str, Any]:
    """读登记册。"""
    if not os.path.exists(path):
        return {"version": 1, "gates": [], "mirror_claims": [], "known_gaps": []}
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    data.setdefault("version", 1)
    data.setdefault("gates", [])
    data.setdefault("mirror_claims", [])
    data.setdefault("known_gaps", [])
    return data


def _claims(entry: Dict[str, Any]) -> List[Dict[str, Any]]:
    """登记项的 discovery 声明(统一成 list)。"""
    raw = entry.get("discovery")
    if raw is None:
        return []
    if isinstance(raw, dict):
        return [raw]
    if isinstance(raw, list):
        return [c for c in raw if isinstance(c, dict)]
    return []


def _claim_exists(claim: Dict[str, Any]) -> Tuple[bool, str]:
    """这条 discovery 声明指向的东西真的存在吗?"""
    kind = claim.get("kind", "")
    path = claim.get("path", "")
    if not path:
        return False, "discovery 没有写 path"
    # 仓库根用 disc._REPO_ROOT 现取 —— 测试时它会被指到临时仓库
    root = disc._REPO_ROOT
    if kind == "workflow_step":
        abs_path = os.path.join(root, path)
        if not os.path.exists(abs_path):
            return False, f"workflow 文件不存在: {path}"
        step = claim.get("step", "")
        if not step:
            return False, "workflow_step 声明没有写 step 名"
        if step not in disc.step_names(path):
            return False, f"{path} 里已经没有 step「{step}」了(登记过期)"
        return True, ""
    if kind == "script":
        abs_path = os.path.join(root, path)
        if not os.path.exists(abs_path):
            return False, f"门禁实现文件不存在: {path}"
        return True, ""
    return False, f"未知的 discovery.kind: {kind}"


def _all_workflow_script_refs() -> Set[str]:
    """所有 workflow step 里引用到的脚本(不只是门禁 step)。"""
    refs: Set[str] = set()
    for wf in disc.workflow_files():
        for name in disc.step_names(wf):
            for ref in disc.step_script_refs(wf, name):
                refs.add(ref)
    return refs


def _registry_side(entries: List[Dict[str, Any]]) -> Tuple[Dict[str, List[str]], List[str]]:
    """登记册这一侧: 每条登记都要说清「我是怎么被发现的」。

    → (已认领的发现项 → 认领它的登记 id, 错误列表)
    """
    errors: List[str] = []
    claimed: Dict[str, List[str]] = {}

    for entry in entries:
        eid = entry.get("id", "?")
        claims = _claims(entry)
        if not claims:
            errors.append(
                f"登记项 {eid} 没有写 discovery —— "
                f"「我是怎么被发现的」说不清 = 这条登记无法核对"
            )
            continue
        for claim in claims:
            ok, why = _claim_exists(claim)
            if not ok:
                errors.append(f"登记项 {eid} 的 discovery 指向不存在的东西: {why}")
                continue
            key = disc.discovery_key_from_claim(claim)
            claimed.setdefault(key, []).append(eid)

    return claimed, errors


def _describe_unregistered(item: Dict[str, str]) -> str:
    """没登记的门禁, 人话描述。"""
    if item["kind"] == "workflow_step":
        return (f"CI step「{item['step']}」({item['path']}) 是一道门禁, "
                f"但登记册里没有它 —— 这道门禁从来没被算过视野")
    return (f"脚本 {item['path']} 是一道门禁的实现, "
            f"但登记册里没有它 —— 这道门禁从来没被算过视野")


def _find_orphans(discovered_scripts: List[Dict[str, str]]) -> List[str]:
    """孤儿门禁: 长得像门禁, 但没有任何 CI step 调用它。"""
    workflow_refs = _all_workflow_script_refs()
    orphans: List[str] = []
    for item in discovered_scripts:
        path = item["path"]
        if path in workflow_refs:
            continue
        orphans.append(path)
    return orphans


def check(registry: Dict[str, Any]) -> Dict[str, Any]:
    """跑完整检查 → 报告。"""
    errors: List[str] = []
    violations: List[str] = []

    entries: List[Dict[str, Any]] = []
    entries.extend(registry.get("gates", []))
    entries.extend(registry.get("known_gaps", []))

    claimed, registry_errors = _registry_side(entries)
    errors.extend(registry_errors)

    # ---- 发现这一侧: 自动数出门禁, 和登记册对账 ----
    discovered_steps = disc.discover_gate_steps()
    # 脚本这一侧用 gate_script_paths(): 它 = 「文件名像门禁的脚本」∪「被某个门禁
    # step 调用到的脚本」。只按文件名数会漏掉 gen_complexity_baseline.py ——
    # 名字里没有门禁关键词, 但它就是复杂度棘轮门禁的实现。
    discovered_scripts = [
        {"kind": "script", "path": path, "title": os.path.basename(path)}
        for path in disc.gate_script_paths()
    ]

    discovered: List[Dict[str, str]] = list(discovered_steps) + list(discovered_scripts)

    if not discovered:
        errors.append(
            "自动发现到的门禁数是 0 —— 发现规则本身坏了 "
            "(所有门禁都会在「普查通过」里蒙混过关)"
        )

    unregistered = [item for item in discovered
                    if disc.discovery_key(item) not in claimed]
    violations.extend(_describe_unregistered(item) for item in unregistered)

    orphans = _find_orphans(discovered_scripts)
    for path in orphans:
        violations.append(
            f"孤儿门禁: {path} 长得像门禁, 但没有任何 CI step 调用它 —— "
            f"这道门禁根本不在 CI 里跑"
        )

    return {
        "registry_entries": len(entries),
        "gates": len(registry.get("gates", [])),
        "known_gaps": len(registry.get("known_gaps", [])),
        "discovered_steps": len(discovered_steps),
        "discovered_scripts": len(discovered_scripts),
        "discovered_total": len(discovered),
        "claimed_total": len(claimed),
        "unregistered": unregistered,
        "orphans": orphans,
        "violations": violations,
        "errors": errors,
    }


def print_report(report: Dict[str, Any]) -> None:
    print("门禁登记完备性 (ADR-0021) —「每道门禁都被普查过」必须可验证")
    print("=" * 68)
    print(f"登记册条目: {report['registry_entries']} "
          f"(门禁 {report['gates']} + 已知缺口 {report['known_gaps']})")
    print(f"自动发现:   {report['discovered_total']} "
          f"(CI step {report['discovered_steps']} + 脚本 {report['discovered_scripts']})")
    print(f"已认领:     {report['claimed_total']}")

    if report["violations"]:
        print("\n❌ 完备性违规(fail-closed):")
        for v in report["violations"]:
            print(f"  - {v}")

    if report["errors"]:
        print("\n❌ 校验失败(fail-closed):")
        for e in report["errors"]:
            print(f"  - {e}")
        return

    if report["violations"]:
        return

    print("\n✅ 每道门禁都在登记册里, 每条登记都指得出它是怎么被发现的 —— "
          "普查的分母是「自动发现出来的全部」, 不是「我登记过的那部分」。")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="门禁登记完备性: 自动发现的门禁必须都在登记册里")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()

    registry = load_registry()
    report = check(registry)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1 if report["errors"] or report["violations"] else 0

    print_report(report)
    if report["errors"] or report["violations"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
