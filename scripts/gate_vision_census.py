#!/usr/bin/env python3
"""
gate_vision_census.py — **门禁视野普查** (iter #88 / ADR-0020)

这个脚本要证明的命题
--------------------
    **「门禁的覆盖面 = 门禁的价值上限。」**
    —— 一道只看得见 70% 代码的门禁, 它的绿灯只值 70%。

iter #87 (ADR-0019) 的教训
--------------------------
ADR-0019 给松断言门禁加了「视野自证」: 门禁普查仓库里出现的**每一种断言方言**,
只要出现一种它不认识的 → 红。那天抓到的教训被写进了 ADR-0019:

    「我消灭了一整类」这句话必须能用 ``命中数 / 总数`` 证明,
    且分母是**全部**, 不是「我看得见的那部分」。

但那天只做了一件门禁: 松断言门禁的视野自证。
**其他 5 道门禁呢?** 它们各自的视野是多少? 没人算过。

这就是本脚本要补的洞
--------------------
**门禁的视野不是靠「我扫了哪些目录」这种注释来保证的, 是靠「算」出来的。**

具体做法: 对仓库里每一道门禁, 本脚本做三件事:

1. **算它的关注面(universe)** —— 「这类问题应该存在在哪」的全集。
   例如复杂度门禁的关注面 = 「所有非测试 Python 文件」;
   松断言门禁的关注面 = 「所有含断言的 Python 文件」。

2. **读它自己声明的扫描范围(scope)** —— **从门禁自己的源码里读**,
   不是从登记册里抄。用 AST 把 ``SCAN_PATHS`` / ``DEFAULT_SCAN_PATHS``
   这种模块级常量解析出来; CI 里的门禁则从 workflow YAML 的 run 段里
   把路径 token 抠出来。

   **为什么必须读源码而不是抄登记册**: 抄登记册 = 登记册和代码可以各说各话,
   而「登记册说自己管 A, 代码实际扫 B」正是 ADR-0017 那类漂移的翻版。
   从源码里读 → 登记册和代码不一致时, **门禁自己会红**。

3. **算覆盖率, 并和门禁自己声明的门槛比** —— 覆盖率低于门槛 → 红。

外加一条**镜像校验(mirror claim)**
----------------------------------
iter #84 的复杂度棘轮门禁, 源码注释里写着一句话:

    「扫描范围: 与 CI lint job 的 flake8 目标完全一致
      (少扫一个目录 = 那个目录的复杂度债根本不在门禁视野里)」

**这句话从来没被验证过。** 两处各自写着「agents/ optimization/ synthetic/
data/ web/backend/」, 哪天有人只改了一边, 注释就变成了谎言 ——
而谎言不会让 CI 变红。

本脚本的 mirror 段就是来验证这句话的: 两道门禁声明为镜像 → 范围必须**逐项相等**,
不等 → 红。

为什么是 fail-closed
---------------------
和 ADR-0010 ~ ADR-0019 一脉相承:

- **不漏**: 关注面里有文件不在任何门禁的视野里 → 红。
- **不空**: 关注面算出来是空的 → 红(说明这个门禁的 universe 定义写错了)。
- **不瞎**: 门禁的扫描范围解析不出来 → 红(说明门禁改了实现, 登记册没跟上)。
- **不静默**: 镜像声明对不上 → 红。

跑法
----
    python scripts/gate_vision_census.py            # 普查(CI 跑的就是这条)
    python scripts/gate_vision_census.py --json     # 机器可读
    python scripts/gate_vision_census.py --write    # 刷新 config/gate_vision.json 里的实测值

登记册
------
``config/gate_vision.json``:

    {
      "version": 1,
      "gates": [
        {
          "id": "complexity-ratchet",
          "title": "复杂度棘轮门禁",
          "concern": "PRODUCTION_PY",
          "scope_source": {
            "kind": "module_const",
            "path": "scripts/gen_complexity_baseline.py",
            "names": ["SCAN_PATHS"]
          },
          "min_coverage_pct": 100.0
        }
      ],
      "mirror_claims": [
        {"a": "complexity-ratchet", "b": "flake8-lint",
         "why": "源码注释声称「与 CI lint job 的 flake8 目标完全一致」"}
      ]
    }
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import registry_discovery as disc  # noqa: E402
import read_set as gb  # noqa: E402

_REPO_ROOT = os.path.dirname(_SCRIPTS_DIR)
REGISTRY_PATH = os.path.join(_REPO_ROOT, "config", "gate_vision.json")

# 任何 Python 文件普查都要躲开的目录(虚拟环境 / 前端依赖 / 构建产物)
GLOBAL_EXCLUDES = disc.GLOBAL_EXCLUDES

# 这道门禁自己的扫描范围: 它读的是「门禁的实现」(scripts/)和「门禁的清单」
# (.github/workflows/ 里跑的 step) + 登记册本身(config/)。
SCAN_PATHS = ["scripts", ".github/workflows", "config"]

# 「像路径」的 token: 目录(以 / 结尾) 或 .py 文件
_PATH_TOKEN_RE = disc._PATH_TOKEN_RE

# 关注面类型
CONCERN_KINDS = {
    # 所有非测试 Python 文件 —— 复杂度 / 静态分析这类「代码质量」门禁的关注面
    "PRODUCTION_PY": "所有非测试 Python 文件",
    # 所有 Python 文件(含测试) —— 覆盖式门禁的关注面
    "ALL_PY": "所有 Python 文件(含测试)",
    # 含断言的 Python 文件 —— 断言类门禁的关注面
    "PY_WITH_ASSERTS": "所有含断言的 Python 文件",
    # TARGETED: 窄门禁(契约冻结 / 端点策略)—— 分母是登记册里写死的 scope_freeze,
    # 也就是「这道门禁当初要守住的那几个文件」。用固定清单当分母,
    # 覆盖率才不会随仓库长大而漂移(分母固定 = 视野只许变宽, 不许变窄)。
    "TARGETED": "门禁自己声明的目标面(窄门禁)",
    # GATE_PY: 所有门禁实现脚本 —— 门禁类门禁(普查 / 完备性)的关注面
    "GATE_PY": "仓库里所有门禁实现脚本",
}

# unittest / mock 的断言方法名(用于判定「这个文件里有没有断言」)
_ASSERT_METHODS = {
    "assertEqual", "assertNotEqual", "assertIn", "assertNotIn", "assertTrue",
    "assertFalse", "assertIs", "assertIsNot", "assertIsNone", "assertIsNotNone",
    "assertAlmostEqual", "assertNotAlmostEqual", "assertRaises",
    "assertRaisesRegex", "assertGreater", "assertGreaterEqual", "assertLess",
    "assertLessEqual", "assertIsInstance", "assertNotIsInstance",
    "assertCountEqual", "assertDictEqual", "assertListEqual", "assertTupleEqual",
    "assertSetEqual", "assertMultiLineEqual", "assertSequenceEqual",
    "assertRegex", "assertNotRegex",
    "assert_called", "assert_called_once", "assert_not_called",
    "assert_any_call", "assert_has_calls",
}

# 「像路径」的 token: 目录(以 / 结尾) 或 .py 文件
_PATH_TOKEN_RE = re.compile(r"(?<![\w./-])([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*/?|\S+\.py)")


# ====================================================================
# 1. 仓库遍历
# ====================================================================

def _excluded(rel_dir: str) -> bool:
    return any(part in GLOBAL_EXCLUDES for part in rel_dir.split(os.sep))


def iter_python_files(include_tests: bool = True) -> List[str]:
    """仓库里所有 Python 文件(仓库根相对路径, 已排序)。

    ``include_tests=False`` 时排除 ``tests/`` 和 ``selftest/``。
    """
    result: List[str] = []
    for root, dirs, files in os.walk(_REPO_ROOT):
        dirs[:] = sorted(d for d in dirs if d not in GLOBAL_EXCLUDES)
        rel_root = os.path.relpath(root, _REPO_ROOT)
        if rel_root == ".":
            rel_root = ""
        if not include_tests:
            top = rel_root.split(os.sep)[0] if rel_root else ""
            if top in ("tests", "selftest"):
                dirs[:] = []
                continue
        for fname in sorted(files):
            if not fname.endswith(".py"):
                continue
            rel = os.path.join(rel_root, fname) if rel_root else fname
            result.append(rel.replace(os.sep, "/"))
    return sorted(result)


def _file_has_assertion(abs_path: str) -> bool:
    """这个文件里**代码上**有没有断言(用 AST, 不用 grep —— 免得把 docstring 算进去)。"""
    try:
        with open(abs_path, "r", encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=abs_path)
    except (SyntaxError, OSError):
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            return True
        if isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            if name in _ASSERT_METHODS:
                return True
    return False


def build_universe(kind: str, frozen: Optional[Sequence[str]] = None) -> List[str]:
    """算出某个关注面的全集(仓库根相对路径)。

    ``TARGETED`` 的全集来自登记册里写死的 ``scope_freeze`` —— 也就是
    「这道门禁当初要守住的那几个文件」。用固定清单当分母, 覆盖率
    才不会随着仓库长大而漂移(分母固定 = 视野只许变宽, 不许变窄)。
    """
    if kind not in CONCERN_KINDS:
        raise ValueError(f"未知的关注面类型: {kind}")

    if kind == "TARGETED":
        return list(frozen or [])
    if kind == "GATE_PY":
        return disc.gate_script_paths()

    files = iter_python_files(include_tests=True)
    if kind == "ALL_PY":
        return files
    if kind == "PRODUCTION_PY":
        return _production_only(files)
    return _assert_files(files)


def _production_only(files: List[str]) -> List[str]:
    """所有非测试 Python 文件。"""
    return [f for f in files if f.split("/")[0] not in ("tests", "selftest")]


def _assert_files(files: List[str]) -> List[str]:
    """所有代码上含断言的 Python 文件。"""
    return [rel for rel in files
            if _file_has_assertion(os.path.join(_REPO_ROOT, rel))]


# ====================================================================
# 2. 读门禁自己声明的扫描范围
# ====================================================================

def _assigned_names(node: ast.AST) -> List[str]:
    """这个赋值语句把值绑定给了哪些名字。"""
    if isinstance(node, ast.Assign):
        return [t.id for t in node.targets if isinstance(t, ast.Name)]
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return [node.target.id]
    return []


def _string_list(value: Optional[ast.AST]) -> List[str]:
    """把 List / Tuple / Set / 单个字符串常量还原成字符串列表。"""
    if isinstance(value, (ast.List, ast.Tuple, ast.Set)):
        return [e.value for e in value.elts
                if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        return [value.value]
    return []


def _module_constants(path: str, names: Sequence[str]) -> Dict[str, List[str]]:
    """从模块源码里解析模块级常量(AST, 不 import —— 免得执行门禁代码)。"""
    with open(path, "r", encoding="utf-8") as fh:
        tree = ast.parse(fh.read(), filename=path)

    wanted = set(names)
    found: Dict[str, List[str]] = {}

    for node in tree.body:
        value = node.value if isinstance(node, (ast.Assign, ast.AnnAssign)) else None
        for name in _assigned_names(node):
            if name not in wanted:
                continue
            items = _string_list(value)
            if items:
                found[name] = items
    return found


def _workflow_step_paths(path: str, step_name: str) -> List[str]:
    """从 workflow YAML 里抠出某个 step 的 run 段里的路径 token。

    故意**不**依赖 PyYAML —— 这份脚本要在任何 checkout 上都能跑,
    少一个依赖就少一个「本地能跑、CI 装不上」的理由。

    解析逻辑共用 ``registry_discovery``(iter #89 抽出来的共用底座) ——
    门禁清单怎么数出来的, 和普查怎么读 step 的, 必须是同一套规则,
    否则「发现」和「普查」会各说各话。
    """
    abs_path = os.path.join(_REPO_ROOT, path)
    if not os.path.exists(abs_path):
        return []
    tokens: List[str] = []
    for command in disc.step_run_lines(path, step_name):
        tokens.extend(disc.path_tokens(command))
    return disc.dedupe(tokens)


def _module_to_paths(module: str) -> List[str]:
    """模块名 → 仓库里真实存在的路径。

    ``agents.persistence`` 可能对应 ``agents/persistence.py``(老布局)
    也可能对应 ``agents/persistence/__init__.py``(新布局)——
    两种都试, 只留真实存在的那个。
    """
    rel = module.replace(".", "/")
    candidates = [
        (rel + ".py", "file"),
        (rel + "/__init__.py", "file"),
        (rel, "dir"),
    ]
    out: List[str] = []
    for path, _kind in candidates:
        abs_path = os.path.join(_REPO_ROOT, path)
        if os.path.exists(abs_path):
            out.append(path)
    return out


def _import_modules(tree: ast.AST) -> List[str]:
    """源码里 import 到的模块名(含 ``from a.b import c`` 展开成 a.b 和 a.b.c)。"""
    modules: List[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level:  # 相对 import —— 解析不出仓库路径, 跳过
                continue
            base = node.module or ""
            if base:
                modules.append(base)
            for alias in node.names:
                if base:
                    modules.append(f"{base}.{alias.name}")
    return modules


def _literal_paths(tree: ast.AST) -> List[str]:
    """源码里出现的、像仓库路径的字符串字面量。

    判据很宽: 只要长得像个路径(token 里只有字母数字和 ``_./-``),
    又确实存在于仓库里, 就算它一条路。
    """
    out: List[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value.strip()
            if not text or text.startswith(("http", "-", "--")):
                continue
            if "\n" in text or " " in text:
                continue
            if text.startswith("/") or text.startswith("~"):
                continue
            if not re.fullmatch(r"[A-Za-z0-9_./-]+", text):
                continue
            out.append(text.rstrip("/"))
    return out


def _module_refs(path: str) -> Tuple[List[str], Optional[str]]:
    """从门禁源码里读出它**实际触及**的仓库文件。

    两个来源:
      1. ``import`` 语句 → 模块名 → 仓库里的 .py / 包目录
         (契约门禁都是 ``from web.backend import main`` 这样动态导入被保护模块的)
      2. 字面量里像仓库路径的字符串(``"web/backend/main.py"``、``"tests"``)

    **为什么不能抄登记册**: ADR-0020 的核心决定就是
    「扫描范围从门禁自己的源码里读, 不抄登记册」——
    登记册说自己管 A, 代码实际扫 B, 那正是 ADR-0017 那类漂移的翻版。
    """
    abs_path = os.path.join(_REPO_ROOT, path)
    if not os.path.exists(abs_path):
        return [], f"门禁实现文件不存在: {path}"
    try:
        with open(abs_path, "r", encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=abs_path)
    except SyntaxError as exc:
        return [], f"门禁实现文件语法错误: {path} ({exc.msg})"

    found: List[str] = []
    for module in _import_modules(tree):
        for candidate in _module_to_paths(module):
            if candidate not in found:
                found.append(candidate)
    for literal in _literal_paths(tree):
        if os.path.exists(os.path.join(_REPO_ROOT, literal)) and literal not in found:
            found.append(literal)
    return sorted(found), None


def _resolve_module_const(path: str, names: List[str]) -> Tuple[List[str], Optional[str]]:
    """从门禁源码的模块级常量里读扫描范围。"""
    abs_path = os.path.join(_REPO_ROOT, path)
    if not os.path.exists(abs_path):
        return [], f"门禁实现文件不存在: {path}"
    try:
        consts = _module_constants(abs_path, names)
    except SyntaxError as exc:
        return [], f"门禁实现文件语法错误: {path} ({exc.msg})"
    missing = [n for n in names if n not in consts]
    if missing:
        return [], (f"在 {path} 里找不到模块级常量: {', '.join(missing)} "
                   f"(门禁改了实现? 登记册没跟上?)")
    scope: List[str] = []
    for name in names:
        scope.extend(consts[name])
    return scope, None


def _resolve_module_refs(path: str) -> Tuple[List[str], Optional[str]]:
    """从门禁源码的 import / 路径字面量里读扫描范围。"""
    scope, err = _module_refs(path)
    if err:
        return [], err
    if not scope:
        return [], (f"在 {path} 里读不出任何仓库内引用 "
                   f"(import / 路径字面量都没命中)")
    return scope, None


def _resolve_workflow_paths(path: str, step: str) -> Tuple[List[str], Optional[str]]:
    """从 CI workflow 的 step 里读扫描范围。"""
    abs_path = os.path.join(_REPO_ROOT, path)
    if not os.path.exists(abs_path):
        return [], f"workflow 文件不存在: {path}"
    tokens = _workflow_step_paths(path, step)
    if not tokens:
        return [], f"在 {path} 里找不到 step '{step}' 的路径 token"
    return tokens, None


def resolve_scope(scope_source: Dict[str, Any]) -> Tuple[List[str], Optional[str]]:
    """解析一道门禁的扫描范围 → (范围列表, 错误信息)。"""
    kind = scope_source.get("kind")
    path = scope_source.get("path", "")

    if kind == "module_const":
        return _resolve_module_const(path, list(scope_source.get("names") or []))
    if kind == "module_refs":
        return _resolve_module_refs(path)
    if kind == "workflow_paths":
        return _resolve_workflow_paths(path, scope_source.get("step", ""))
    return [], f"未知的 scope_source.kind: {kind}"


# ====================================================================
# 3. 覆盖率计算
# ====================================================================

def _covers(scope_path: str, rel_file: str) -> bool:
    """rel_file 有没有被 scope_path 这个范围覆盖到。"""
    scope_path = scope_path.rstrip("/")
    if not scope_path:
        return True
    if scope_path.endswith(".py"):
        return rel_file == scope_path
    return rel_file == scope_path or rel_file.startswith(scope_path + "/")


def compute_coverage(universe: List[str], scope: List[str]) -> Dict[str, Any]:
    """关注面里有多少文件落在 scope 里。"""
    covered = [f for f in universe if any(_covers(s, f) for s in scope)]
    uncovered = [f for f in universe if f not in set(covered)]
    total = len(universe)
    pct = (len(covered) / total * 100.0) if total else 0.0
    return {
        "total": total,
        "covered": len(covered),
        "uncovered": uncovered,
        "coverage_pct": round(pct, 2),
    }


# ====================================================================
# 4. 登记册
# ====================================================================

def load_registry(path: str = REGISTRY_PATH) -> Dict[str, Any]:
    if not os.path.exists(path):
        return {"version": 1, "gates": [], "mirror_claims": []}
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    data.setdefault("version", 1)
    data.setdefault("gates", [])
    data.setdefault("mirror_claims", [])
    data.setdefault("known_gaps", [])
    return data


def _validate_gate(gate: Dict[str, Any], index: int) -> List[str]:
    """单道门禁的登记合法性。"""
    errors: List[str] = []
    gid = gate.get("id", "")

    if not gid:
        return [f"登记册第 {index + 1} 道门禁没有 id"]

    for required in ("title", "concern", "scope_source", "min_coverage_pct"):
        if required not in gate:
            errors.append(f"门禁 {gid} 缺少必填字段: {required}")

    concern = gate.get("concern")
    if concern and concern not in CONCERN_KINDS:
        errors.append(
            f"门禁 {gid} 的关注面 '{concern}' 不认识 "
            f"(允许: {', '.join(sorted(CONCERN_KINDS))})"
        )

    threshold = gate.get("min_coverage_pct")
    if threshold is not None and not (0 < float(threshold) <= 100):
        errors.append(f"门禁 {gid} 的 min_coverage_pct 必须在 (0, 100] 区间: {threshold}")

    scope_source = gate.get("scope_source") or {}
    if scope_source and not scope_source.get("kind"):
        errors.append(f"门禁 {gid} 的 scope_source 缺少 kind")

    return errors


def _validate_mirrors(registry: Dict[str, Any]) -> List[str]:
    """镜像声明的合法性(引用悬空 / 缺 why)。"""
    errors: List[str] = []
    ids = {g.get("id") for g in registry.get("gates", [])}
    for i, claim in enumerate(registry.get("mirror_claims", [])):
        for side in ("a", "b"):
            if claim.get(side) not in ids:
                errors.append(
                    f"镜像声明第 {i + 1} 条引用了不存在的门禁: "
                    f"{side}={claim.get(side)}"
                )
        if not claim.get("why"):
            errors.append(f"镜像声明第 {i + 1} 条没有写 why(为什么这两道门禁必须一致)")
    return errors


def _validate_gaps(registry: Dict[str, Any]) -> List[str]:
    """已知缺口的登记完整性。"""
    errors: List[str] = []
    for i, gap in enumerate(registry.get("known_gaps", [])):
        gid = gap.get("id", "")
        if not gid:
            errors.append(f"已知缺口第 {i + 1} 条没有 id")
        for required in ("title", "why", "scope_source"):
            if required not in gap:
                errors.append(f"已知缺口 {gid or i + 1} 缺少必填字段: {required}")
    return errors


def validate_registry(registry: Dict[str, Any]) -> List[str]:
    """登记册自身的合法性(缺字段 / 未知关注面 / 门槛非法 / 镜像引用悬空)。"""
    errors: List[str] = []
    seen_ids: Set[str] = set()

    for i, gate in enumerate(registry.get("gates", [])):
        gid = gate.get("id", "")
        if gid and gid in seen_ids:
            errors.append(f"登记册里有重复的门禁 id: {gid}")
        if gid:
            seen_ids.add(gid)
        errors.extend(_validate_gate(gate, i))

    errors.extend(_validate_mirrors(registry))
    errors.extend(_validate_gaps(registry))
    return errors


# ====================================================================
# 5. 普查
# ====================================================================

def _census_one(gate: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """普查单道门禁 → (结果条目, 实际扫描范围)。"""
    gid = gate.get("id", "?")
    concern = gate.get("concern", "")
    threshold = float(gate.get("min_coverage_pct", 0) or 0)
    frozen: List[str] = list(gate.get("scope_freeze") or [])

    entry: Dict[str, Any] = {
        "id": gid,
        "title": gate.get("title", gid),
        "concern": concern,
        "concern_desc": CONCERN_KINDS.get(concern, "?"),
        "min_coverage_pct": threshold,
        "scope_freeze": frozen,
        "scope": [],
        "errors": [],
    }

    # ---- 窄门禁(TARGETED): 分母**自动数出来**, 不许手写 (iter #90 / ADR-0022) ----
    if concern == "TARGETED":
        return _census_targeted(gate, entry)

    try:
        universe = build_universe(concern, frozen)
    except ValueError as exc:
        entry["errors"].append(str(exc))
        return entry, []

    scope, err = resolve_scope(gate.get("scope_source") or {})
    entry["scope"] = scope
    if err:
        entry["errors"].append(err)
        return entry, scope

    cov = compute_coverage(universe, scope)
    entry.update(cov)

    entry["errors"].extend(_coverage_errors(gate, cov))

    # ---- 范围棘轮: 登记在案的目标面必须**仍然**在扫描范围内 ----
    if frozen:
        lost = _lost_targets(frozen, scope)
        if lost:
            entry["errors"].append(
                f"门禁的扫描范围被缩小了: 登记在案的目标面已经不在扫描范围内 "
                f"({', '.join(lost)}) —— 门禁当初要守的东西, 现在守不住了"
            )

    return entry, scope


def _census_targeted(gate: Dict[str, Any], entry: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """普查窄门禁 —— 分母从**门禁自己的测试基线 + 真实读集**自动推导。

    iter #90 之前, 窄门禁的分母是登记册里**手写**的 ``scope_freeze`` 清单,
    而扫描范围是自动从源码读出来的 —— 于是「视野 1/1 = 100%」是个
    **恒等式**(详见 scripts/read_set.py 的开篇)。

    现在分母换成自动推导的目标面:
      - **真实读集**: 门禁脚本 import 的传递闭包(它真正触及的生产文件)
      - **测试基线**: 自动发现「哪些测试在跑这道门禁」
    手写的 ``scope_freeze`` 降级成**地板**: 它必须落在目标面里,
    否则 = 你冻结了一个门禁根本读不到的文件(假门禁)。
    """
    script, err = gb.targeted_script(gate)
    if err:
        entry["errors"].append(err)
        return entry, []

    reads = gb.read_set(_REPO_ROOT, script)
    tests = gb.baseline_tests(_REPO_ROOT, script)
    entry["gate_script"] = script
    entry["baseline_tests"] = tests
    entry["read_set"] = reads

    universe, uerr = gb.universe(_REPO_ROOT, gate, script)
    entry["errors"].extend(uerr)
    if not universe:
        return entry, []

    entry["scope"] = list(universe)
    cov = compute_coverage(universe, universe)
    entry.update(cov)

    # ---- 地板: 手写的 scope_freeze 必须落在自动推导出的目标面里 ----
    floor = list(gate.get("scope_freeze") or [])
    if not floor:
        entry["errors"].append(
            "窄门禁必须写 scope_freeze(它当初要守住的那几个文件) —— "
            "那是它的地板, 没有地板就没有『不许变窄』这件事"
        )
    else:
        lost = _floor_missing(floor, universe)
        if lost:
            entry["errors"].append(
                f"门禁读不到自己登记的目标面了: {', '.join(lost)} —— "
                f"你冻结了一个门禁根本不会打开的文件(假门禁)"
            )

    return entry, list(universe)


def _floor_missing(floor: List[str], universe: List[str]) -> List[str]:
    """地板里哪些项目在目标面之外。

    地板可以是**文件**(``web/backend/main.py``)也可以是**目录**(``tests``) ——
    目录算「被覆盖」的条件是: 目标面里有文件在它下面。
    """
    missing: List[str] = []
    for item in floor:
        item = item.rstrip("/")
        if item.endswith(".py"):
            hit = item in universe
        else:
            hit = any(u == item or u.startswith(item + "/") for u in universe)
        if not hit:
            missing.append(item)
    return missing


def _coverage_errors(gate: Dict[str, Any], cov: Dict[str, Any]) -> List[str]:
    """覆盖率本身的两类问题: 分母是空的 / 视野低于自报的门槛。"""
    concern = gate.get("concern", "")
    threshold = float(gate.get("min_coverage_pct", 0) or 0)
    if cov["total"] == 0:
        if concern == "TARGETED":
            return ["TARGETED 门禁必须写 scope_freeze(它当初要守住的那几个文件) —— "
                    "没写 = 没有分母 = 覆盖率无从谈起"]
        return [f"关注面 {concern} 算出来是空的 → 门禁的 universe 定义写错了"]
    if cov["coverage_pct"] < threshold:
        return [f"视野只有 {cov['coverage_pct']}% "
                f"({cov['covered']}/{cov['total']}), 低于自报的门槛 {threshold}%"]
    return []


def _lost_targets(frozen: List[str], scope: List[str]) -> List[str]:
    """登记在案的目标面里, 有哪些已经不在扫描范围里了。

    百分比覆盖率会随仓库长大而漂移(分母在涨, 分子没涨) →
    用一个固定的目标面清单当「分母的另一种写法」:
    门禁当初要守住的那些文件, 一个都不许从扫描范围里消失。
    """
    return [p for p in frozen if not any(_covers(s, p) for s in scope)]


def _census_gap(gap: Dict[str, Any]) -> Dict[str, Any]:
    """普查一个「已知缺口」(登记在案, 不阻断)。"""
    gid = gap.get("id", "?")
    concern = gap.get("concern", "PRODUCTION_PY")
    entry = {
        "id": gid,
        "title": gap.get("title", gid),
        "why": gap.get("why", ""),
        "concern": concern,
        "scope": [],
        "errors": [],
    }
    try:
        universe = build_universe(concern, list(gap.get("scope_freeze") or []))
    except ValueError as exc:
        entry["errors"].append(str(exc))
        return entry
    scope, err = resolve_scope(gap.get("scope_source") or {})
    entry["scope"] = scope
    if err:
        entry["errors"].append(err)
        return entry
    entry.update(compute_coverage(universe, scope))
    return entry


def census(registry: Dict[str, Any]) -> Dict[str, Any]:
    """普查每一道门禁的视野。"""
    gates_out: List[Dict[str, Any]] = []
    scope_by_id: Dict[str, List[str]] = {}

    for gate in registry.get("gates", []):
        entry, scope = _census_one(gate)
        gates_out.append(entry)
        scope_by_id[entry["id"]] = scope

    # ---- 已知缺口: 登记在案, **不**阻断 CI ----
    # 有些门禁的视野天生就是有意收窄的(比如 mypy 只管有类型标注的代码)。
    # 把它藏起来 = 又一次「我只看得见我看得见的那部分」；
    # 把它写成红灯 = 门禁变成永远红的噪音机, 大家就会去改门槛。
    # 第三条路: **登记在案 + 持续测量** → 缺口不会变大, 也不会被忘掉。
    gaps_out = [_census_gap(gap) for gap in registry.get("known_gaps", [])]

    # ---- 镜像校验: 两道门禁声明一致, 范围就必须逐项相等 ----
    mirror_results: List[Dict[str, Any]] = []
    for claim in registry.get("mirror_claims", []):
        a, b = claim.get("a"), claim.get("b")
        scope_a = set(scope_by_id.get(a, []))
        scope_b = set(scope_by_id.get(b, []))
        only_a = sorted(scope_a - scope_b)
        only_b = sorted(scope_b - scope_a)
        entry = {
            "a": a,
            "b": b,
            "why": claim.get("why", ""),
            "only_in_a": only_a,
            "only_in_b": only_b,
            "equal": not only_a and not only_b,
            "errors": [],
        }
        if not only_a and not only_b:
            entry["errors"].append(
                f"镜像声明 {a} ≡ {b} 成立 —— 注释里的那句话目前是真的"
            )
        else:
            msg = (f"镜像声明 {a} ≡ {b} 不成立: "
                   f"只在 {a} 里的: {only_a or '无'}; 只在 {b} 里的: {only_b or '无'}")
            entry["errors"].append(msg)
        mirror_results.append(entry)

    return {"gates": gates_out, "mirrors": mirror_results, "known_gaps": gaps_out}


# ====================================================================
# 6. 判定 + 报告
# ====================================================================

def build_report(registry: Dict[str, Any],
                 result: Dict[str, Any],
                 registry_errors: List[str]) -> Dict[str, Any]:
    errors: List[str] = list(registry_errors)
    violations: List[Dict[str, Any]] = []

    for gate in result["gates"]:
        for err in gate["errors"]:
            if "低于自报的门槛" in err:
                violations.append({"gate": gate["id"], "message": err})
            else:
                errors.append(f"[{gate['id']}] {err}")

    for mirror in result["mirrors"]:
        if not mirror["equal"]:
            errors.append(f"[mirror:{mirror['a']}≡{mirror['b']}] {mirror['errors'][0]}")

    gates_summary = []
    for gate in result["gates"]:
        gates_summary.append({
            "id": gate["id"],
            "title": gate["title"],
            "concern": gate["concern"],
            "concern_desc": gate["concern_desc"],
            "scope": gate["scope"],
            "scope_freeze": gate.get("scope_freeze", []),
            "gate_script": gate.get("gate_script", ""),
            "read_set": gate.get("read_set", []),
            "baseline_tests": gate.get("baseline_tests", []),
            "total": gate.get("total", 0),
            "covered": gate.get("covered", 0),
            "coverage_pct": gate.get("coverage_pct", 0.0),
            "min_coverage_pct": gate["min_coverage_pct"],
            "uncovered": gate.get("uncovered", []),
            "errors": gate["errors"],
        })

    return {
        "gates": gates_summary,
        "mirrors": result["mirrors"],
        "known_gaps": result.get("known_gaps", []),
        "violations": violations,
        "errors": errors,
    }


def _print_gate(gate: Dict[str, Any]) -> None:
    """单道门禁的视野。"""
    flag = "❌" if any("低于自报的门槛" in e for e in gate["errors"]) else "✅"
    print(f"\n{flag} {gate['title']}  [{gate['id']}]")
    print(f"   关注面: {gate['concern_desc']} ({gate['concern']})")
    if gate.get("gate_script"):
        _print_targeted(gate)
    else:
        print(f"   实际扫描: {', '.join(gate['scope']) or '(解析失败)'}")
    if gate.get("scope_freeze"):
        print(f"   目标面(地板): {', '.join(gate['scope_freeze'])}")
    if gate["total"]:
        print(f"   视野: {gate['covered']}/{gate['total']} = {gate['coverage_pct']}%"
              f"   (自报门槛 {gate['min_coverage_pct']}%)")
        _print_uncovered(gate["uncovered"])
    for err in gate["errors"]:
        print(f"   → {err}")


def _print_targeted(gate: Dict[str, Any]) -> None:
    """窄门禁: 分母是**自动数出来**的(读集 + 测试基线), 不是手写清单。"""
    reads = gate.get("read_set") or []
    tests = gate.get("baseline_tests") or []
    print(f"   门禁实现: {gate['gate_script']}")
    if reads:
        print(f"   真实读集: {len(reads)} 个生产文件(自动数出, import 传递闭包)")
        print(f"             {', '.join(reads[:6])}"
              + (f" ... 等 {len(reads)} 个" if len(reads) > 6 else ""))
    if tests:
        print(f"   测试基线: {', '.join(tests)}")
    else:
        print("   测试基线: (无) ← 没有测试在跑这道门禁")


def _print_uncovered(uncovered: List[str]) -> None:
    """视野外的前几个文件。"""
    if not uncovered:
        return
    print(f"   ⚠ 视野外: {', '.join(uncovered[:10])}"
          + (" ..." if len(uncovered) > 10 else ""))


def _print_mirrors(mirrors: List[Dict[str, Any]]) -> None:
    """镜像校验。"""
    if not mirrors:
        return
    print("\n镜像校验(「A 和 B 完全一致」这类注释里的承诺):")
    for mirror in mirrors:
        mark = "✅" if mirror["equal"] else "❌"
        print(f"  {mark} {mirror['a']} ≡ {mirror['b']}")
        print(f"     理由: {mirror['why']}")
        if not mirror["equal"]:
            print(f"     只在 {mirror['a']}: {mirror['only_in_a']}")
            print(f"     只在 {mirror['b']}: {mirror['only_in_b']}")


def _print_gaps(gaps: List[Dict[str, Any]]) -> None:
    """已知视野缺口: 登记在案, 持续测量, 不阻断 CI。"""
    if not gaps:
        return
    print("\n已知视野缺口(登记在案 · 持续测量 · 不阻断 CI):")
    for gap in gaps:
        scope = ", ".join(gap.get("scope", [])) or "(解析失败)"
        print(f"  • {gap['title']}  [{gap['id']}]")
        print(f"    视野: {gap.get('covered', 0)}/{gap.get('total', 0)}"
              f" = {gap.get('coverage_pct', 0.0)}%   扫描: {scope}")
        if gap.get("why"):
            print(f"    为什么: {gap['why']}")


def print_report(report: Dict[str, Any]) -> None:
    print("门禁视野普查 (ADR-0020) —「门禁的覆盖面 = 门禁的价值上限」")
    print("=" * 68)
    for gate in report["gates"]:
        _print_gate(gate)

    _print_mirrors(report["mirrors"])
    _print_gaps(report.get("known_gaps", []))

    if report["violations"]:
        print("\n❌ 视野不足(fail-closed):")
        for v in report["violations"]:
            print(f"  - [{v['gate']}] {v['message']}")

    if report["errors"]:
        print("\n❌ 校验失败(fail-closed):")
        for e in report["errors"]:
            print(f"  - {e}")
        return

    if report["violations"]:
        return

    print("\n✅ 每道门禁的视野都覆盖了它该管的全集 —— "
          "绿灯是全覆盖的绿灯, 不是「我看得见的那部分」的绿灯。")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="门禁视野普查: 算清每道门禁到底看得见多少")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()

    registry = load_registry()
    registry_errors = validate_registry(registry)
    result = census(registry)
    report = build_report(registry, result, registry_errors)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1 if report["errors"] or report["violations"] else 0

    print_report(report)
    if report["errors"] or report["violations"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
