#!/usr/bin/env python3
"""
registry_discovery.py — **门禁发现** (iter #89 / ADR-0021 的共用底座)

这个模块回答一个问题:

    **仓库里到底有几道门禁?**

为什么要单独一个模块
------------------
iter #88 的门禁视野普查(ADR-0020)有一个它自己看不见的洞:

    它只普查 ``config/gate_vision.json`` 里**登记过的**门禁 ——
    登记册里没写的那 9 道门禁, 普查根本不知道它们存在。

也就是说: 普查最后那句「每道门禁的视野都覆盖了它该管的全集」,
在 iter #88 那天是**假的** —— 当时仓库里实际有 13 道门禁, 普查只算了 3 道。

这跟 ADR-0019 那天的教训一模一样:

    「我消灭了一整类」这句话必须能用 ``命中数 / 总数`` 证明,
    且分母是**全部**, 不是「我看得见的那部分」。

所以 iter #89 把「发现」和「登记」拆开:

    - **发现(discovery)** —— 这个模块: 从 CI workflow 的 step 和
      ``scripts/`` 下的脚本里, 自动数出门禁清单。**它不读登记册**,
      所以登记册漏登记一道门禁, 这道门禁照样会被数出来。
    - **登记(registry)** —— ``config/gate_vision.json``: 每道门禁的
      关注面 / 扫描范围来源 / 门槛 / 发现方式。

两道清单必须**对得上**, 对不上就红。

发现规则(白名单式, 宁可多报也不漏报)
--------------------------------------
**CI step**: 名字里含 ``gate`` / ``contract`` / ``lint`` / ``ratchet`` /
``census`` / ``policy`` / ``shape`` / ``scan`` / ``completeness`` /
``type-check``, 且**不含** ``selftest``(自测不是门禁本身)。

**脚本**: ``scripts/`` 下的文件名(stem)含上面同一批关键词。

另外还做一件事: **孤儿门禁**检测 ——
一个「长得像门禁」的脚本, 如果没有任何 CI step 调用它,
那它根本不在 CI 里跑 = 这道门禁不存在。
(写了门禁脚本却忘了接进 workflow, 是最常见也最丢人的一种漏洞。)
"""

from __future__ import annotations

import os
import re
from typing import Dict, List, Optional, Sequence, Set, Tuple

# 仓库根: 默认是本文件的上级目录; 测试时可以用 GATE_REPO_ROOT 指到假仓库
_REPO_ROOT = os.environ.get("GATE_REPO_ROOT") or os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

# 任何 Python 文件普查都要躲开的目录(虚拟环境 / 前端依赖 / 构建产物)
GLOBAL_EXCLUDES = {
    "venv", ".venv", "node_modules", ".git", "__pycache__",
    "build", "dist", ".mypy_cache", ".pytest_cache",
}

# 门禁关键词 —— 出现在 CI step 名 / 脚本文件名里就算「像门禁」
GATE_KEYWORDS: Tuple[str, ...] = (
    "gate",
    "contract",
    "lint",
    "ratchet",
    "census",
    "policy",
    "shape",
    "scan",
    "completeness",
    "type-check",
)

# 「自测」不是门禁本身 —— 门禁的自测是门禁的证据, 不是另一道门禁
SELFTEST_MARKERS: Tuple[str, ...] = ("selftest", "self-test", "self test")

# 「像路径」的 token: 目录(以 / 结尾) 或 .py 文件
_PATH_TOKEN_RE = re.compile(r"(?<![\w./-])([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*/?|\S+\.py)")


# ====================================================================
# 1. 是不是门禁?
# ====================================================================

def is_gate_step(step_name: str) -> bool:
    """这个 CI step 是不是一道门禁。"""
    lowered = step_name.lower()
    if any(marker in lowered for marker in SELFTEST_MARKERS):
        return False
    return any(keyword in lowered for keyword in GATE_KEYWORDS)


def is_gate_script(filename: str) -> bool:
    """这个脚本文件是不是一道门禁的实现。"""
    lowered = os.path.basename(filename).lower()
    if any(marker in lowered for marker in SELFTEST_MARKERS):
        return False
    stem = lowered.rsplit(".", 1)[0]
    return any(keyword in stem for keyword in GATE_KEYWORDS)


# ====================================================================
# 2. workflow 解析(不依赖 PyYAML —— 少一个依赖就少一个装不上的理由)
# ====================================================================

def workflow_files() -> List[str]:
    """仓库里所有 CI workflow 文件(仓库根相对路径)。"""
    root = os.path.join(_REPO_ROOT, ".github", "workflows")
    if not os.path.isdir(root):
        return []
    out = []
    for name in sorted(os.listdir(root)):
        if name.endswith((".yml", ".yaml")):
            out.append(f".github/workflows/{name}")
    return out


def find_step_block(lines: List[str], step_name: str) -> List[str]:
    """定位某个 step 的块(从 ``- name:`` 往后到下一个同级 step)。"""
    start = None
    for i, line in enumerate(lines):
        if line.strip().startswith("- name:") and step_name in line:
            start = i
            break
    if start is None:
        return []

    block: List[str] = []
    base_indent = len(lines[start]) - len(lines[start].lstrip())
    for line in lines[start + 1:]:
        stripped = line.strip()
        if not stripped:
            block.append("")
            continue
        indent = len(line) - len(line.lstrip())
        if stripped.startswith("- name:") and indent <= base_indent:
            break
        if indent == 0 and stripped and not stripped.startswith("#"):
            break
        block.append(line)
    return block


def run_lines(block: List[str]) -> List[str]:
    """取出 step 里 ``run:`` 段的命令行。"""
    commands: List[str] = []
    run_indent: Optional[int] = None

    for line in block:
        stripped = line.strip()
        if run_indent is None:
            if stripped.startswith("run:"):
                run_indent = len(line) - len(line.lstrip())
                first = stripped[len("run:"):].strip()
                if first and first != "|":
                    commands.append(first)
            continue
        if not stripped:
            continue
        indent = len(line) - len(line.lstrip())
        if indent <= run_indent:
            break
        commands.append(line)
    return commands


def path_tokens(text: str) -> List[str]:
    """从一行命令里抠出像路径的 token(目录或 .py 文件)。"""
    tokens: List[str] = []
    for match in _PATH_TOKEN_RE.finditer(text):
        token = match.group(1)
        if token.startswith("-"):
            continue
        if token.endswith("/") or token.endswith(".py") or token.endswith(".sh"):
            tokens.append(token.rstrip("/"))
    return tokens


def dedupe(items: Sequence[str]) -> List[str]:
    """去重, 保序。"""
    seen: Set[str] = set()
    ordered: List[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def step_names(path: str) -> List[str]:
    """一个 workflow 里所有 step 的名字。"""
    abs_path = os.path.join(_REPO_ROOT, path)
    if not os.path.exists(abs_path):
        return []
    with open(abs_path, "r", encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    names: List[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("- name:"):
            names.append(stripped[len("- name:"):].strip())
    return names


def step_block(path: str, step_name: str) -> List[str]:
    """某个 step 的块(原文行)。"""
    abs_path = os.path.join(_REPO_ROOT, path)
    if not os.path.exists(abs_path):
        return []
    with open(abs_path, "r", encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    return find_step_block(lines, step_name)


def step_run_lines(path: str, step_name: str) -> List[str]:
    """某个 step 的 ``run:`` 命令行。"""
    return run_lines(step_block(path, step_name))


def step_script_refs(path: str, step_name: str) -> List[str]:
    """某个 step 的 run 段里引用到的仓库内脚本路径。"""
    refs: List[str] = []
    for command in step_run_lines(path, step_name):
        for token in path_tokens(command):
            if token.startswith("scripts/") or token.startswith("selftest/"):
                refs.append(token)
    return dedupe(refs)


# ====================================================================
# 3. 发现
# ====================================================================

def discover_gate_steps() -> List[Dict[str, str]]:
    """发现所有「CI 里跑着的门禁 step」。"""
    found: List[Dict[str, str]] = []
    for wf in workflow_files():
        for name in step_names(wf):
            if not is_gate_step(name):
                continue
            found.append({
                "kind": "workflow_step",
                "path": wf,
                "step": name,
                "title": name,
            })
    return found


def discover_gate_scripts() -> List[Dict[str, str]]:
    """发现所有「长得像门禁实现」的脚本。"""
    scripts_dir = os.path.join(_REPO_ROOT, "scripts")
    if not os.path.isdir(scripts_dir):
        return []
    found: List[Dict[str, str]] = []
    for name in sorted(os.listdir(scripts_dir)):
        if name.startswith("."):
            continue
        if not os.path.isfile(os.path.join(scripts_dir, name)):
            continue
        if not name.endswith((".py", ".sh")):
            continue
        if not is_gate_script(name):
            continue
        found.append({
            "kind": "script",
            "path": f"scripts/{name}",
            "title": name,
        })
    return found


def gate_script_paths() -> List[str]:
    """仓库里所有门禁实现脚本的路径(仓库根相对路径)。

    两个来源的并集:
      1. 文件名像门禁的脚本
      2. **被某个门禁 step 调用到的**脚本
         (``gen_complexity_baseline.py`` 名字里没有门禁关键词,
         但它就是复杂度棘轮门禁的实现 —— 只按文件名数会漏掉它)
    """
    paths: List[str] = [item["path"] for item in discover_gate_scripts()]
    for step in discover_gate_steps():
        for ref in step_script_refs(step["path"], step["step"]):
            if ref not in paths:
                paths.append(ref)
    return sorted(paths)


def discovery_key(item: Dict[str, str]) -> str:
    """发现的唯一键(登记册用同一个键来认领)。"""
    if item.get("kind") == "workflow_step":
        return f"workflow_step:{item.get('path')}:{item.get('step')}"
    return f"script:{item.get('path')}"


def discovery_key_from_claim(claim: Dict[str, str]) -> str:
    """登记册里的一条 ``discovery`` 声明 → 同一个唯一键。"""
    kind = claim.get("kind", "")
    if kind == "workflow_step":
        return f"workflow_step:{claim.get('path', '')}:{claim.get('step', '')}"
    return f"script:{claim.get('path', '')}"
