#!/usr/bin/env python3
"""
read_set.py — 窄门禁的**测试基线**与**真实读集** (iter #90 / ADR-0022)

这个模块要拆掉一个**重言式**
---------------------------
iter #89 (ADR-0021) 留下一条教训:

    「一份『清单』的可信度, 取决于它的分母是不是**自动数出来**的。」

iter #89 把这条教训用在了**门禁登记册**上(登记册必须登记全部 13 道门禁,
分母改成从 CI + scripts/ 自动发现)。但同一条教训还有一处**没被用上**:

    **窄门禁的分母**。

改之前(ADR-0020 的普查实际输出):

    ✅ HTTP API 契约门禁  [http-api-contract]
       实际扫描: scripts/gen_http_contract.py, tests, web/backend/main.py
       视野: 1/1 = 100.0%   (自报门槛 100.0%)

那个 ``1/1`` 里的 **1** 是 ``config/gate_vision.json`` 里**手写**的
``scope_freeze`` 清单 —— 每道窄门禁写一个文件。而 scope(扫描范围)是
**自动从门禁源码里读出来的**(ADR-0020 的核心决定)。

于是:

    分子 = 「这 1 个手挑的文件落在扫描范围里」
    分母 = 「这 1 个手挑的文件」
    扫描范围 = 从同一个仓库读出来的

→ **这个 100% 不可能是别的数**。它不是度量, 是恒等式。
换句话说: **窄门禁的绿灯不证明任何事**。

更糟的是, 同一个文件里明确把窄门禁排除在棘轮之外:

    if frozen and concern != "TARGETED":   # ← 窄门禁被显式跳过

因为 TARGETED 的 universe 就是 frozen 自己, 而 frozen 又是照着 scope
手挑的 → ``_lost_targets`` 永远返回空 → 「视野只许变宽不许变窄」
这条承诺, 对**最容易被人悄悄收窄**的那批门禁, 一次都没生效过。

今天怎么修
----------
把窄门禁的分母换成**自动数出来的**两样东西:

1. **真实读集(read set)** —— 从门禁脚本的 import 出发算**传递闭包**:
   它真正触及到哪些生产文件(不只是它 import 的那一层)。
   例: ``from web.backend import main`` → ``web/backend/main.py`` →
   ``web/backend/routers/persistence.py`` → ``agents/*.py`` …
2. **测试基线(test baseline)** —— 自动发现「哪些测试文件在跑这道门禁」:
   ``tests/`` 与 ``selftest/`` 下引用了门禁脚本文件名的 ``.py`` 文件。

分母 = 读集 ∪ 测试基线触及的生产文件 —— **数出来的, 手改不动**。
手写的 ``scope_freeze`` 降级成**地板**(它必须落在读集里, 否则是假门禁),
棘轮(读集不许变窄)由 ``config/gate_read_set.json`` 快照兜住 ——
快照是**某一天**的读集, 所以比较的不是「自己和自己」, 而是一个**历史事实**。

两条自检(fail-closed)
----------------------
- 门禁脚本读不出任何生产文件 → 分母是空的 → 红
- 门禁脚本没有任何测试在跑它 → 没有测试基线 → 红
  (一道没人跑的门禁, 和不存在的门禁没有区别)

跑法
----
    python scripts/read_set.py   # 看一道门禁的读集与测试基线
"""

from __future__ import annotations

import ast
import os
from typing import Dict, List, Optional, Sequence, Set, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 测试基线只可能出现在这两个目录里
GATE_TEST_DIRS = ("tests", "selftest")

# 这些顶层目录不是「生产代码」—— 门禁/工具/文档自己不算被保护的对象
NON_PRODUCTION_TOP = (
    "tests", "selftest", "scripts", "config", "docs",
    "fde-interview-kit", ".github", "node_modules", "venv",
)


# ====================================================================
# 1. 路径小工具
# ====================================================================

def _abs(repo_root: str, rel: str) -> str:
    return os.path.join(repo_root, *rel.split("/"))


def _is_production(rel: str) -> bool:
    """这个仓库相对路径算不算「生产代码」(门禁要保护的对象)。"""
    if not rel.endswith(".py"):
        return False
    top = rel.split("/")[0]
    return top not in NON_PRODUCTION_TOP


def _package_dir(rel: str) -> str:
    """文件所在包的仓库相对目录(相对 import 要用)。"""
    if rel.endswith("/__init__.py"):
        return rel[: -len("/__init__.py")]
    parts = rel.split("/")[:-1]
    return "/".join(parts)


def _read_text(repo_root: str, rel: str) -> str:
    try:
        with open(_abs(repo_root, rel), "r", encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def _iter_py_files(repo_root: str, top: str) -> List[str]:
    """某个顶层目录下的所有 .py 文件(仓库相对, 跳过 __pycache__)。"""
    out: List[str] = []
    base = _abs(repo_root, top)
    if not os.path.isdir(base):
        return out
    for root, dirs, files in os.walk(base):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for fname in sorted(files):
            if not fname.endswith(".py"):
                continue
            rel = os.path.relpath(os.path.join(root, fname), repo_root)
            out.append(rel.replace(os.sep, "/"))
    return sorted(out)


# ====================================================================
# 2. import 解析
# ====================================================================

def _import_specs(tree: ast.AST) -> List[Tuple[int, str, List[str]]]:
    """一棵语法树里的所有 import → [(level, module, names)]。

    ``level > 0`` 表示相对 import (``from .foo import bar``)。
    """
    specs: List[Tuple[int, str, List[str]]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                specs.append((0, alias.name, []))
        elif isinstance(node, ast.ImportFrom):
            names = [alias.name for alias in node.names]
            specs.append((node.level or 0, node.module or "", names))
    return specs


def _file_specs(repo_root: str, rel: str) -> List[Tuple[int, str, List[str]]]:
    """读一个仓库文件, 取出它的 import 说明。"""
    try:
        with open(_abs(repo_root, rel), "r", encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=rel)
    except (SyntaxError, OSError):
        return []
    return _import_specs(tree)


def _resolve_rel(repo_root: str, rel: str) -> Optional[str]:
    """仓库相对模块路径 → .py 文件路径(找不到就是 None)。"""
    plain = _abs(repo_root, rel) + ".py"
    if os.path.isfile(plain):
        return rel + ".py"
    init = _abs(repo_root, rel) + "/__init__.py"
    if os.path.isfile(init):
        return rel + "/__init__.py"
    return None


def _dotted_to_rel(dotted: str) -> str:
    return dotted.replace(".", "/")


def _relative_base(base_dir: str, level: int) -> str:
    """相对 import 的起点目录: level=1 是当前包, level=2 是上一级 …"""
    parts = base_dir.split("/") if base_dir else []
    for _ in range(level - 1):
        parts = parts[:-1]
    return "/".join(parts)


def _candidates(repo_root: str, base_dir: str,
                level: int, module: str, names: Sequence[str]) -> List[str]:
    """一条 import 语句 → 它可能指向的仓库文件(只返回真实存在的)。"""
    targets: List[str] = []
    if level > 0:
        base = _relative_base(base_dir, level)
        prefix = base.replace("/", ".")
        if module:
            targets.append(f"{prefix}.{module}" if prefix else module)
        else:
            targets.append(prefix)
    else:
        if module:
            targets.append(module)
        for name in names:
            if name == "*":
                continue
            targets.append(f"{module}.{name}" if module else name)

    out: List[str] = []
    for target in targets:
        resolved = _resolve_rel(repo_root, _dotted_to_rel(target))
        if resolved and resolved not in out:
            out.append(resolved)
    return out


# ====================================================================
# 3. 真实读集 —— 门禁脚本的传递 import 闭包
# ====================================================================

def read_set(repo_root: str, gate_script_rel: str) -> List[str]:
    """门禁脚本**真正触及**到的生产文件(传递闭包)。

    只看直接 import 是不够的: ``from web.backend import main`` 看上去
    只碰一个文件, 但 ``main`` 又 import 了 routers / agents / data ——
    门禁真正跑起来的时候, 那些文件**全都在它的读取路径上**。
    """
    seen: Set[str] = set()
    queued: Set[str] = {gate_script_rel}
    queue: List[str] = [gate_script_rel]
    while queue:
        rel = queue.pop(0)
        if rel in seen:
            continue
        seen.add(rel)
        base_dir = _package_dir(rel)
        for level, module, names in _file_specs(repo_root, rel):
            for target in _candidates(repo_root, base_dir, level, module, names):
                if target in seen or target in queued:
                    continue
                queued.add(target)
                if _is_production(target):
                    queue.append(target)
    return sorted(f for f in seen if _is_production(f))


# ====================================================================
# 4. 测试基线 —— 哪些测试在跑这道门禁
# ====================================================================

def baseline_tests(repo_root: str, gate_script_rel: str) -> List[str]:
    """自动发现「哪些测试文件在跑这道门禁」。

    判据: ``tests/`` 与 ``selftest/`` 下**提到门禁脚本文件名**的 ``.py`` 文件。
    判据写在代码里, 不抄任何登记册 —— 否则就又变成「我看得见的那部分」。
    """
    stem = os.path.basename(gate_script_rel)
    if stem.endswith(".py"):
        stem = stem[:-3]
    hits: List[str] = []
    for top in GATE_TEST_DIRS:
        for rel in _iter_py_files(repo_root, top):
            if stem in _read_text(repo_root, rel):
                hits.append(rel)
    return sorted(hits)


# ====================================================================
# 5. 窄门禁的自动分母
# ====================================================================

def _literal_candidates(tree: ast.AST) -> List[str]:
    """语法树里像仓库路径的字符串字面量。"""
    out: List[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            continue
        literal = node.value.strip()
        if not literal or literal.startswith(("-", "/", ".")) or " " in literal:
            continue
        out.append(literal)
    return out


def literal_paths(repo_root: str, rel: str) -> List[str]:
    """脚本里**字面量**写着的仓库路径 → 展开成 .py 文件列表。

    有些门禁不 import 生产代码, 而是直接操作一批文件(比如
    「测试顺序无关性」门禁操作的是 ``tests/`` 语料)。
    它们的字面量路径就是它们的操作面 —— 同样从代码里读, 不抄登记册。

    **门禁自己的实现目录不算它操作的对象**: ``scripts/`` 出现在字面量里
    往往只是 PYTHONPATH 之类的细节, 不是它要看的东西。
    """
    try:
        with open(_abs(repo_root, rel), "r", encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=rel)
    except (SyntaxError, OSError):
        return []

    own_top = rel.split("/")[0]
    out: Set[str] = set()
    for literal in _literal_candidates(tree):
        full = _abs(repo_root, literal)
        if os.path.isdir(full):
            for sub in _iter_py_files(repo_root, literal):
                if sub.split("/")[0] != own_top:
                    out.add(sub)
        elif os.path.isfile(full) and literal.endswith(".py"):
            if literal.split("/")[0] != own_top:
                out.add(literal)
    return sorted(out)


def universe(repo_root: str, gate: Dict[str, object],
             script: str) -> Tuple[List[str], List[str]]:
    """窄门禁的**自动目标面** = 真实读集 ∪ 测试基线触及的生产文件。

    返回 ``(universe, errors)``; errors 非空 = 这道门禁的基线不可信。
    """
    errors: List[str] = []
    reads = read_set(repo_root, script)
    tests = baseline_tests(repo_root, script)

    # 红线 1: 没人跑这道门禁 = 这道门禁不存在
    if not tests:
        errors.append(
            f"{script} 没有任何测试在跑它 —— 没有测试基线的门禁, "
            f"和不存在的门禁没有区别"
        )

    if reads:
        touched: Set[str] = set(reads)
        for test_rel in tests:
            touched.update(read_set(repo_root, test_rel))
        return sorted(touched), errors

    # 不读生产代码的门禁 → 目标面 = 它字面量里操作的那些目录
    operated = literal_paths(repo_root, script)
    if not operated:
        errors.append(
            f"{script} 既读不出生产文件, 也找不到它操作的目录 —— "
            f"它的分母是空的, 覆盖率无从谈起"
        )
    return operated, errors


def baseline_universe(repo_root: str, gate_script_rel: str) -> Tuple[List[str], List[str]]:
    """窄门禁的**自动分母** = 真实读集 ∪ 测试基线触及的生产文件。

    返回 ``(universe, errors)``; errors 非空 = 这道门禁的分母不可信。
    """
    errors: List[str] = []
    reads = read_set(repo_root, gate_script_rel)
    if not reads:
        errors.append(
            f"{gate_script_rel} 读不出任何生产文件 —— 它的分母是空的, "
            f"覆盖率无从谈起"
        )

    tests = baseline_tests(repo_root, gate_script_rel)
    if not tests:
        errors.append(
            f"{gate_script_rel} 没有任何测试在跑它 —— 没有测试基线的门禁, "
            f"和不存在的门禁没有区别"
        )

    touched: Set[str] = set(reads)
    for test_rel in tests:
        touched.update(read_set(repo_root, test_rel))
    return sorted(touched), errors


def targeted_script(gate: Dict[str, object]) -> Tuple[str, Optional[str]]:
    """窄门禁的门禁实现脚本 —— 读集从它身上算。

    约定: 窄门禁的 ``scope_source`` 是 ``module_refs``, 它的 ``path``
    就是门禁实现脚本本身。
    """
    scope_source = gate.get("scope_source") or {}
    if not isinstance(scope_source, dict):
        return "", "scope_source 不是字典"
    kind = scope_source.get("kind")
    path = scope_source.get("path") or ""
    if kind != "module_refs":
        return "", (f"窄门禁的 scope_source.kind 必须是 module_refs "
                    f"(现在是 {kind}) —— 读集只能从门禁实现脚本身上算")
    if not path:
        return "", "窄门禁的 scope_source.path 是空的 —— 不知道从哪算读集"
    return str(path), None


# ====================================================================
# 6. 读集快照(棘轮)
# ====================================================================

SNAPSHOT_REL = "config/gate_read_set.json"


def load_snapshot(repo_root: str = REPO_ROOT) -> Dict[str, Dict[str, List[str]]]:
    """读集快照: {门禁 id: {"read_set": [...]}}。文件不存在 = 空快照。"""
    path = _abs(repo_root, SNAPSHOT_REL)
    if not os.path.exists(path):
        return {}
    import json
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    gates = data.get("gates") or {}
    out: Dict[str, Dict[str, List[str]]] = {}
    for gid, entry in gates.items():
        if isinstance(entry, dict):
            out[str(gid)] = {"read_set": list(entry.get("read_set") or [])}
    return out


def build_snapshot(repo_root: str, registry: Dict[str, object]) -> Dict[str, object]:
    """按当前代码生成一份读集快照(棘轮的「昨天」)。"""
    gates: Dict[str, object] = {}
    for gate in registry.get("gates") or []:
        if not isinstance(gate, dict):
            continue
        if gate.get("concern") != "TARGETED":
            continue
        script, err = targeted_script(gate)
        if err:
            continue
        target, _ = universe(repo_root, gate, script)
        gates[str(gate.get("id"))] = {
            "read_set": target,
            "gate_script": script,
            "baseline_tests": baseline_tests(repo_root, script),
        }
    return {
        "version": 1,
        "_why": (
            "ADR-0022 (iter #90): 窄门禁的分母不许手写。这份快照记下每道窄门禁"
            "在某个时点上的**真实目标面**——棘轮比的是「今天 vs 那天」, "
            "不是「今天 vs 自己」, 所以它才有牙齿。"
        ),
        "gates": gates,
    }
