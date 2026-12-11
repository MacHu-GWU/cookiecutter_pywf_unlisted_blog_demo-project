# -*- coding: utf-8 -*-

"""
Mermaid 语法校验的 Python Runner.

解决在 Antigravity / Agent 环境下直接执行包含 NODE_PATH="$(mise where ...)" 复杂 Shell 字符串
导致触发安全弹窗和白名单无法泛化匹配的问题。
"""

import os
import subprocess
import sys
from pathlib import Path


def get_mise_pkg_path(pkg: str) -> str:
    try:
        res = subprocess.run(
            ["mise", "where", pkg],
            capture_output=True,
            text=True,
            check=True,
        )
        return res.stdout.strip()
    except Exception:
        # Fallback to standard mise data dir
        home = Path.home()
        candidates = list(
            (home / ".local/share/mise/installs").glob(f"{pkg.replace(':', '-')}/*")
        )
        if candidates:
            return str(sorted(candidates)[-1])
        return ""


def main() -> None:
    mermaid_path = get_mise_pkg_path("npm:mermaid")
    jsdom_path = get_mise_pkg_path("npm:jsdom")

    node_paths = []
    if mermaid_path:
        node_paths.append(f"{mermaid_path}/lib/node_modules")
    if jsdom_path:
        node_paths.append(f"{jsdom_path}/lib/node_modules")

    env = os.environ.copy()
    if node_paths:
        existing_node_path = env.get("NODE_PATH", "")
        combined = ":".join(node_paths)
        env["NODE_PATH"] = (
            f"{combined}:{existing_node_path}" if existing_node_path else combined
        )

    repo_root = Path(__file__).resolve().parent.parent.parent
    validate_mjs = repo_root / ".mise" / "mermaid" / "validate.mjs"

    cmd = ["node", str(validate_mjs)] + sys.argv[1:]
    res = subprocess.run(cmd, env=env, cwd=str(repo_root))
    sys.exit(res.returncode)


if __name__ == "__main__":
    main()
