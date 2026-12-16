"""嘉立创EDA专业版 CLI（lceda-pro 4.1.128+）官方接口封装。

官方依据（https://prodocs.lceda.cn/cn/api/guide/cli.html & cli-for-ai.md）：
- 会话生命周期：``open --path <file> --headless true`` 返回 ``value.sessionId``；
  操作完毕后使用 ``session close --session <id> --destroy`` 清理（不关闭用户可见窗口）。
- 激活 PCB 画布：无头打开工程后需先等待 ``eda.dmt_Project.getCurrentProjectInfo()`` 就绪，
  再调用 ``eda.dmt_EditorControl.openDocument(pcbUuid)`` 激活画布，避免触发
  「指定的主题消息在对应的画布内没有相关订阅」。
- 代码执行：``invoke --session <id> --code-file <path>``（规避 Windows 32 KB 命令行限制）。
- 铺铜重建：``await eda.pcb_PrimitivePour.rebuildAllCopperRegions()``。
- PCB DRC：``await eda.pcb_Drc.check(true, false, false)`` 与 ``await eda.pcb_Drc.checkDetailed()``。
- Windows PowerShell 陷阱：必须先设置 ``[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)``
  并通过 ``| Out-String`` 捕获 UTF-8 stdout，同时以二进制 bytes 解码避免 GBK/UTF-8 编码冲突；
  ``open --path`` 仅支持 ``.eprj / .eprj2 / .eprj3 / .elib``（不含 ``.epro2``）。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

SUPPORTED_OPEN_EXTS = {".eprj", ".eprj2", ".eprj3", ".elib"}


def extract_first_pcb_uuid(project_path: Path) -> Optional[str]:
    """从 .eprj3 入口 JSON 的 profile.pcbs 中提取首个 PCB UUID 作为回退值。"""
    p = Path(project_path)
    if not p.is_file() or p.suffix.lower() != ".eprj3":
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        pcbs = data.get("profile", {}).get("pcbs", {})
        if isinstance(pcbs, dict) and pcbs:
            first_key = next(iter(pcbs.keys()))
            entry = pcbs.get(first_key)
            if isinstance(entry, dict) and entry.get("uuid"):
                return str(entry["uuid"])
            return str(first_key)
    except (OSError, ValueError, TypeError):
        return None
    return None


def build_repour_and_drc_js(fallback_pcb_uuid: Optional[str] = None, wait_ms: int = 4000) -> str:
    """生成官方无头覆铜重建 + 严格 DRC 校验 JS 脚本。"""
    fallback_literal = json.dumps(fallback_pcb_uuid) if fallback_pcb_uuid else "null"
    return f"""
let p = null;
for (let i = 0; i < 20; i++) {{
  p = await eda.dmt_Project.getCurrentProjectInfo();
  if (p && p.data && p.data.length > 0) break;
  await new Promise(r => setTimeout(r, 500));
}}
const pcbRef = p && p.data && p.data[0] ? p.data[0].pcb : null;
const pcbUuid = (pcbRef && typeof pcbRef === "object") ? pcbRef.uuid : (pcbRef || {fallback_literal});
if (!pcbUuid) {{
  throw new Error("未能在当前工程中找到可用的 pcbUuid");
}}
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
await new Promise(r => setTimeout(r, {int(wait_ms)}));
let repourOk = null;
let repourErr = null;
try {{
  const repour = await eda.pcb_PrimitivePour.rebuildAllCopperRegions();
  repourOk = Array.isArray(repour) ? repour.length : repour;
}} catch (e) {{
  repourErr = String(e && e.message ? e.message : e);
}}
const passed = await eda.pcb_Drc.check(true, false, false);
const detail = passed ? null : await eda.pcb_Drc.checkDetailed();
return {{ projectUuid: p ? p.uuid : null, pcbUuid, tabId, repourOk, repourErr, passed, detail }};
""".strip()


JS_REPOUR_AND_DRC = build_repour_and_drc_js()


def _run_lceda_cmd(cli_path: Path, cli_args: List[str], timeout_sec: int = 120) -> Dict[str, Any]:
    """跨平台调用 lceda-pro CLI；Windows 下强制 PowerShell UTF-8 输出并用 bytes 安全解码。"""
    cli_str = str(cli_path)
    if os.name == "nt":
        quoted_args = " ".join(f'"{a}"' if (" " in a or "{" in a or ";" in a) else a for a in cli_args)
        ps_cmd = (
            f'[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false); '
            f'& "{cli_str}" {quoted_args} | Out-String'
        )
        cmd = ["powershell", "-NoProfile", "-Command", ps_cmd]
    else:
        cmd = [cli_str, *cli_args]

    proc = subprocess.run(cmd, capture_output=True, timeout=timeout_sec)
    stdout = proc.stdout.decode("utf-8", errors="replace").strip()
    stderr = proc.stderr.decode("utf-8", errors="replace").strip()
    parsed: Any = None
    if stdout:
        try:
            parsed = json.loads(stdout)
        except json.JSONDecodeError:
            parsed = None
    ok_flag = bool(isinstance(parsed, dict) and parsed.get("ok") is True)
    return {
        "returncode": proc.returncode,
        "ok": ok_flag,
        "stdout": stdout,
        "stderr": stderr,
        "json": parsed,
    }


def check_cli_health(cli_path: Path) -> Dict[str, Any]:
    """调用 ``lceda-pro doctor`` 检查本机 CLI 桥接连接、版本与结果通道。"""
    return _run_lceda_cmd(Path(cli_path), ["doctor"])


def list_sessions(cli_path: Path) -> Dict[str, Any]:
    """调用 ``lceda-pro session list`` 列出当前存活会话。"""
    return _run_lceda_cmd(Path(cli_path), ["session", "list"])


def search_doc_api(cli_path: Path, keyword: str) -> Dict[str, Any]:
    """离线查询官方 API（``lceda-pro doc api --search <keyword>``），无需启动编辑器。"""
    return _run_lceda_cmd(Path(cli_path), ["doc", "api", "--search", keyword])


def open_project(cli_path: Path, project_path: Path, headless: bool = True) -> Dict[str, Any]:
    """打开 .eprj3 等受支持格式的工程；显式拦截不受支持的 .epro2 扩展名与不存在的文件。"""
    p = Path(project_path)
    ext = p.suffix.lower()
    if ext not in SUPPORTED_OPEN_EXTS:
        raise ValueError(
            f"lceda-pro open --path 不支持 {ext}（仅支持 {sorted(SUPPORTED_OPEN_EXTS)}）。"
            f"请先切换半离线/全离线模式导入本地工程，使用其 .eprj3 入口文件。"
        )
    if not p.exists():
        raise FileNotFoundError(f"工程入口文件不存在: {p}")
    args = ["open", "--path", p.as_posix()]
    if headless:
        args.extend(["--headless", "true"])
    return _run_lceda_cmd(Path(cli_path), args)


def invoke_js(
    cli_path: Path,
    session_id: str,
    js_code: str,
    args_obj: Optional[Dict[str, Any]] = None,
    timeout_ms: int = 90000,
) -> Dict[str, Any]:
    """通过 ``lceda-pro invoke --session <id> --code-file <tmp.js>`` 执行异步 JS。

    使用临时脚本文件传入，避免 Windows 32 KB 命令行长度限制与引号转义问题。
    """
    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
        tf.write(js_code)
        code_file = Path(tf.name)
    try:
        cli_args = [
            "invoke",
            "--session", session_id,
            "--code-file", code_file.as_posix(),
            "--timeout", str(timeout_ms),
        ]
        if args_obj is not None:
            cli_args.extend(["--args", json.dumps(args_obj, ensure_ascii=False)])
        return _run_lceda_cmd(Path(cli_path), cli_args, timeout_sec=max(120, timeout_ms // 1000 + 30))
    finally:
        if code_file.exists():
            code_file.unlink()


def close_session(cli_path: Path, session_id: str, destroy: bool = True) -> Dict[str, Any]:
    """关闭由 CLI 启动的会话；headless/批量任务默认附加 ``--destroy`` 防止进程泄漏。"""
    args = ["session", "close", "--session", session_id]
    if destroy:
        args.append("--destroy")
    return _run_lceda_cmd(Path(cli_path), args)


def run_drc_and_repour(
    cli_path: Path,
    project_path: Path,
    headless: bool = True,
    wait_ms: int = 4000,
) -> Dict[str, Any]:
    """官方标准闭环：打开 .eprj3 -> 激活 PCB 画布 -> 重建全部覆铜 -> 执行严格 PCB DRC -> 清理会话。"""
    proj = Path(project_path)
    opened = open_project(cli_path, proj, headless=headless)
    if not opened["ok"]:
        return {"ok": False, "stage": "open", "detail": opened}

    session_id = str((opened.get("json") or {}).get("value", {}).get("sessionId", ""))
    if not session_id:
        return {"ok": False, "stage": "open", "detail": "未返回有效的 value.sessionId"}

    fallback_pcb = extract_first_pcb_uuid(proj)
    js_code = build_repour_and_drc_js(fallback_pcb_uuid=fallback_pcb, wait_ms=wait_ms)
    try:
        result = invoke_js(cli_path, session_id, js_code)
        return {"ok": result["ok"], "session_id": session_id, "result": result}
    finally:
        close_session(cli_path, session_id, destroy=headless)


def detect_default_cli() -> str:
    """自动优先从系统 PATH 中查找 lceda-pro，再回退常见安装路径。"""
    found = shutil.which("lceda-pro")
    if found:
        return found
    if os.name == "nt":
        for cand in (r"D:\lceda-pro\lceda-pro.exe", r"D:\app\lceda-pro\lceda-pro.exe", r"C:\Program Files\LCEDA-Pro\lceda-pro.exe"):
            if Path(cand).exists():
                return cand
        return r"D:\lceda-pro\lceda-pro.exe"
    return "lceda-pro"


def main() -> None:
    default_cli = detect_default_cli()
    parser = argparse.ArgumentParser(description="嘉立创EDA专业版官方 lceda-pro CLI 桥接工具")
    parser.add_argument("--cli", default=default_cli, help="lceda-pro 可执行文件路径")
    parser.add_argument("--doctor", action="store_true", help="检查本机 lceda-pro CLI 连通性与版本")
    parser.add_argument("--drc", default=None, help="对指定 .eprj3 工程执行无头覆铜重建与严格 DRC")
    parser.add_argument("--doc-search", default=None, help="离线搜索官方 API 文档关键词")
    parser.add_argument("--wait-ms", type=int, default=4000, help="打开 PCB 画布后的等待就绪毫秒数（默认 4000）")
    parser.add_argument("--output", default=None, help="将 JSON 结果保存到指定文件")
    args = parser.parse_args()

    cli_path = Path(args.cli)
    if args.doctor:
        res = check_cli_health(cli_path)
    elif args.doc_search:
        res = search_doc_api(cli_path, args.doc_search)
    elif args.drc:
        res = run_drc_and_repour(cli_path, Path(args.drc), headless=True, wait_ms=args.wait_ms)
    else:
        parser.error("请至少指定 --doctor、--drc <工程.eprj3> 或 --doc-search <关键词> 之一。")
        return

    text = json.dumps(res, ensure_ascii=False, indent=2)
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"[OK] 已写入 {out_path} (ok={res.get('ok')})")
    else:
        print(text)


if __name__ == "__main__":
    main()
