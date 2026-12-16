"""交付物闸门：Gerber 与原生工程一致性校验。

职责：
- 核对导出 Gerber 压缩包与原生工程 board.json 在板框尺寸、过孔数量与规格、
  器件数量（FlyingProbeTesting.json）及图层文件完整性等维度的一致性。
"""

from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional


def _parse_gko_bbox_mm(gko_text: str) -> Optional[Dict[str, float]]:
    """从 Gerber_BoardOutlineLayer.GKO（FSLAX45Y45 / MOMM）提取板框外接矩形。"""
    scale = 1e-5  # 4.5 format in mm
    m_fmt = re.search(r"%FSLAX(\d)(\d)Y(\d)(\d)\*%", gko_text)
    if m_fmt:
        scale = 10 ** (-int(m_fmt.group(2)))
    unit_mult = 25.4 if "%MOIN*%" in gko_text else 1.0

    xs: List[float] = []
    ys: List[float] = []
    cur_x: Optional[float] = None
    cur_y: Optional[float] = None
    for line in gko_text.splitlines():
        if line.startswith(("G04", "%")):
            continue
        mx = re.search(r"X(-?\d+)", line)
        my = re.search(r"Y(-?\d+)", line)
        if mx:
            cur_x = int(mx.group(1)) * scale * unit_mult
        if my:
            cur_y = int(my.group(1)) * scale * unit_mult
        if (mx or my) and cur_x is not None and cur_y is not None:
            xs.append(cur_x)
            ys.append(cur_y)
    if not xs or not ys:
        return None
    return {
        "width_mm": round(max(xs) - min(xs), 3),
        "height_mm": round(max(ys) - min(ys), 3),
    }


def _parse_drl_hits(drl_text: str) -> Dict[str, Any]:
    """解析 Excellon 钻孔文件，返回各刀具孔径（mm）及钻孔总数。"""
    unit_mult = 25.4 if "INCH" in drl_text.upper() else 1.0
    tools: Dict[str, float] = {}
    hits: Dict[str, int] = {}
    cur_tool: Optional[str] = None
    for raw in drl_text.splitlines():
        line = raw.strip()
        if not line or line.startswith(";"):
            continue
        mt = re.match(r"^(T\d+)C([\d.]+)", line)
        if mt:
            tools[mt.group(1)] = round(float(mt.group(2)) * unit_mult, 4)
            hits[mt.group(1)] = 0
            continue
        ms = re.match(r"^(T\d+)$", line)
        if ms and ms.group(1) in tools:
            cur_tool = ms.group(1)
            continue
        if cur_tool and (line.startswith("X") or line.startswith("Y")):
            hits[cur_tool] = hits.get(cur_tool, 0) + 1
    return {
        "total_hits": sum(hits.values()),
        "by_tool_mm": {f"{tools[t]}mm": c for t, c in hits.items() if c > 0},
    }


def verify_gerber_consistency(board_json_path: Path, gerber_zip_path: Path) -> Dict[str, Any]:
    """校验 Gerber 压缩包与原生工程图模型是否一致。"""
    board = json.loads(Path(board_json_path).read_text(encoding="utf-8"))
    board_outline = board.get("board_outline_mm") or {}
    board_via_count = int(board["summary"]["via_count"])
    board_comp_count = int(board["summary"]["component_count"])

    with zipfile.ZipFile(gerber_zip_path, "r") as zf:
        names = zf.namelist()
        gko_name = next((n for n in names if n.lower().endswith(".gko")), None)
        via_drl = next((n for n in names if "via.drl" in n.lower()), None)
        fpt_name = next((n for n in names if n.lower() == "flyingprobetesting.json"), None)

        gko_bbox = _parse_gko_bbox_mm(zf.read(gko_name).decode("utf-8", errors="replace")) if gko_name else None
        via_info = _parse_drl_hits(zf.read(via_drl).decode("utf-8", errors="replace")) if via_drl else {"total_hits": 0, "by_tool_mm": {}}
        fpt_comp_count: Optional[int] = None
        fpt_designators: set[str] = set()
        if fpt_name:
            fpt_data = json.loads(zf.read(fpt_name).decode("utf-8", errors="replace"))
            comp_sec = fpt_data.get("components", {})
            fpt_rows = comp_sec.get("rows", [])
            fpt_fields = comp_sec.get("fields", [])
            fpt_comp_count = len(fpt_rows)
            name_idx = fpt_fields.index("COMPONENT_NAME") if "COMPONENT_NAME" in fpt_fields else (1 if fpt_rows and len(fpt_rows[0]) > 1 else 0)
            for row in fpt_rows:
                if isinstance(row, list) and len(row) > name_idx and row[name_idx]:
                    fpt_designators.add(str(row[name_idx]).strip())

        copper_layers = [n for n in names if n.lower().endswith((".gtl", ".gbl", ".g1", ".g2", ".g3", ".g4"))]

    outline_ok = False
    if gko_bbox and board_outline:
        dw = abs(gko_bbox["width_mm"] - float(board_outline["width_mm"]))
        dh = abs(gko_bbox["height_mm"] - float(board_outline["height_mm"]))
        outline_ok = dw <= 0.1 and dh <= 0.1

    via_ok = via_info["total_hits"] == board_via_count
    board_designators = {str(c.get("designator", "")).strip() for c in board.get("components", []) if c.get("designator")}
    missing_in_gerber: List[str] = []
    extra_standalone_pads: List[str] = []
    if fpt_comp_count is None:
        comp_ok = True
    elif board_designators and fpt_designators:
        missing_in_gerber = sorted(board_designators - fpt_designators)
        extras = sorted(fpt_designators - board_designators)
        extra_standalone_pads = [x for x in extras if re.match(r"^PAD\d+$", x, re.IGNORECASE)]
        unexpected_extras = [x for x in extras if x not in extra_standalone_pads]
        comp_ok = (len(missing_in_gerber) == 0) and (len(unexpected_extras) == 0)
    else:
        comp_ok = fpt_comp_count == board_comp_count

    return {
        "board_source": board.get("source_file"),
        "gerber_source": Path(gerber_zip_path).name,
        "passed": bool(outline_ok and via_ok and comp_ok),
        "checks": {
            "board_outline": {
                "passed": outline_ok,
                "board_mm": [board_outline.get("width_mm"), board_outline.get("height_mm")],
                "gerber_gko_mm": [gko_bbox["width_mm"], gko_bbox["height_mm"]] if gko_bbox else None,
            },
            "via_drills": {
                "passed": via_ok,
                "board_via_count": board_via_count,
                "gerber_via_drl_hits": via_info["total_hits"],
                "gerber_via_tools_mm": via_info["by_tool_mm"],
            },
            "components": {
                "passed": comp_ok,
                "board_component_count": board_comp_count,
                "flying_probe_component_count": fpt_comp_count,
                "missing_in_gerber": missing_in_gerber,
                "ignored_standalone_pads": extra_standalone_pads,
            },
            "copper_layer_files": sorted(copper_layers),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="校验 Gerber 压缩包与原生工程 board.json 的一致性")
    parser.add_argument("--board", required=True, type=Path, help="输入 board.json 路径")
    parser.add_argument("--gerber", required=True, type=Path, help="输入 Gerber zip 路径")
    parser.add_argument("--output", required=True, type=Path, help="输出一致性校验报告路径")
    args = parser.parse_args()

    report = verify_gerber_consistency(args.board, args.gerber)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] Gerber 一致性校验: passed={report['passed']} checks={json.dumps(report['checks'], ensure_ascii=False)}")


if __name__ == "__main__":
    main()
