"""原生工程包（.epro2 / .epru / .eprj3）解析器。

格式依据：
- .epro2 为 zip 包，内含逐行 JSON 数据库（*.epru）、project2.json 与 3D 预览 webp。
- .epru 每行格式为 ``HEADER||BODY|\n``，由 ``HEADER.type`` 标识记录类型。
- 工程内部坐标、线宽与过孔单位均为 mil（1 mil = 0.0254 mm）。
- 陷阱：RULE 记录键写着 ``"unit":"mm"``，但数值实际为 mil，解析时统一按 mil->mm 换算。
"""

from __future__ import annotations

import argparse
import json
import math
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

MIL_TO_MM = 0.0254


def _iter_epru_lines(input_path: Path) -> Tuple[str, List[str], Dict[str, Any]]:
    """读取 .epro2 / .epru / .epcb2 / .eprj3 / .zip 内的文本记录行与项目元信息。"""
    meta: Dict[str, Any] = {}
    if input_path.suffix.lower() in (".eprj3", ".eprj2", ".eprj") and input_path.is_file():
        pcb_dir = input_path.parent / "pcb"
        epcb_candidates = sorted(pcb_dir.glob("*.epcb*")) if pcb_dir.is_dir() else []
        if not epcb_candidates:
            epcb_candidates = sorted(input_path.parent.rglob("*.epcb*"))
        if epcb_candidates:
            target_file = epcb_candidates[0]
            try:
                meta = json.loads(input_path.read_text(encoding="utf-8", errors="replace"))
            except Exception:
                meta = {}
            raw = target_file.read_text(encoding="utf-8", errors="replace")
            return target_file.name, raw.splitlines(), meta
    if zipfile.is_zipfile(input_path):
        with zipfile.ZipFile(input_path, "r") as zf:
            names = zf.namelist()
            if "project2.json" in names:
                meta = json.loads(zf.read("project2.json").decode("utf-8", errors="replace"))
            epru_candidates = [n for n in names if n.lower().endswith(".epru")]
            if not epru_candidates:
                epru_candidates = [n for n in names if n.lower().endswith((".epcb2", ".epcb"))]
            if not epru_candidates:
                raise ValueError(f"压缩包中未找到 .epru 或 .epcb2 文件: {input_path}")
            target = epru_candidates[0]
            raw = zf.read(target).decode("utf-8", errors="replace")
            return target, raw.splitlines(), meta
    raw = input_path.read_text(encoding="utf-8", errors="replace")
    return input_path.name, raw.splitlines(), meta


def _extract_poly_points_mm(path_tokens: List[Any]) -> List[List[float]]:
    """从 POLY/POUR/REGION.path（支持单层或嵌套多环列表）中提取首环顶点列表（单位 mm）。"""
    if not path_tokens:
        return []
    tokens = path_tokens[0] if isinstance(path_tokens[0], list) else path_tokens
    pts: List[List[float]] = []
    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        if isinstance(tok, (int, float)) and i + 1 < n and isinstance(tokens[i + 1], (int, float)):
            pts.append([round(float(tok) * MIL_TO_MM, 4), round(float(tokens[i + 1]) * MIL_TO_MM, 4)])
            i += 2
        elif tok == "ARC" and i + 3 < n:
            if isinstance(tokens[i + 2], (int, float)) and isinstance(tokens[i + 3], (int, float)):
                pts.append([round(float(tokens[i + 2]) * MIL_TO_MM, 4), round(float(tokens[i + 3]) * MIL_TO_MM, 4)])
            i += 4
        else:
            i += 1
    return pts


def _polygon_area_mm2(pts: List[List[float]]) -> float:
    """使用鞋带公式（Shoelace Formula）计算简单多边形面积（单位 mm²）。"""
    if len(pts) < 3:
        return 0.0
    area2 = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        area2 += x1 * y2 - x2 * y1
    return round(abs(area2) * 0.5, 4)


def _rotate_2d(x: float, y: float, angle_deg: float) -> Tuple[float, float]:
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    return x * ca - y * sa, x * sa + y * ca


def _extract_poly_bbox_mm(path_tokens: List[Any]) -> Optional[Dict[str, float]]:
    """从 POLY.path 中提取所有坐标点的外接矩形（单位 mm），兼容 ['R', x, y, w, h, rot, r] 矩形图元。"""
    if not path_tokens:
        return None
    tokens = path_tokens[0] if isinstance(path_tokens[0], list) else path_tokens
    if len(tokens) >= 5 and tokens[0] == "R" and all(isinstance(v, (int, float)) for v in tokens[1:5]):
        x0 = float(tokens[1]) * MIL_TO_MM
        y0 = float(tokens[2]) * MIL_TO_MM
        w = float(tokens[3]) * MIL_TO_MM
        h = float(tokens[4]) * MIL_TO_MM
        rot = float(tokens[5]) if len(tokens) >= 6 and isinstance(tokens[5], (int, float)) else 0.0
        # 嘉立创 R 矩形以 (x0, y0) 为左上角，向 +X 宽 w、向 -Y 高 h
        corners_local = [(0.0, 0.0), (w, 0.0), (w, -h), (0.0, -h)]
        xs_r: List[float] = []
        ys_r: List[float] = []
        for lx, ly in corners_local:
            rx, ry = _rotate_2d(lx, ly, rot)
            xs_r.append(x0 + rx)
            ys_r.append(y0 + ry)
        min_x, max_x = min(xs_r), max(xs_r)
        min_y, max_y = min(ys_r), max(ys_r)
        return {
            "min_x_mm": round(min_x, 4),
            "min_y_mm": round(min_y, 4),
            "max_x_mm": round(max_x, 4),
            "max_y_mm": round(max_y, 4),
            "width_mm": round(max_x - min_x, 4),
            "height_mm": round(max_y - min_y, 4),
        }

    xs: List[float] = []
    ys: List[float] = []
    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        if isinstance(tok, (int, float)) and i + 1 < n and isinstance(tokens[i + 1], (int, float)):
            xs.append(float(tok) * MIL_TO_MM)
            ys.append(float(tokens[i + 1]) * MIL_TO_MM)
            i += 2
        elif tok == "ARC" and i + 3 < n:
            # ["ARC", angle, endX, endY]
            if isinstance(tokens[i + 2], (int, float)) and isinstance(tokens[i + 3], (int, float)):
                xs.append(float(tokens[i + 2]) * MIL_TO_MM)
                ys.append(float(tokens[i + 3]) * MIL_TO_MM)
            i += 4
        else:
            i += 1
    if not xs or not ys:
        return None
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    return {
        "min_x_mm": round(min_x, 4),
        "min_y_mm": round(min_y, 4),
        "max_x_mm": round(max_x, 4),
        "max_y_mm": round(max_y, 4),
        "width_mm": round(max_x - min_x, 4),
        "height_mm": round(max_y - min_y, 4),
    }


def _convert_rule_values_from_mil(obj: Any) -> Any:
    """将 RULE 中实际以 mil 存储的数值递归换算为 mm。"""
    if isinstance(obj, bool) or obj is None:
        return obj
    if isinstance(obj, (int, float)):
        return round(float(obj) * MIL_TO_MM, 4)
    if isinstance(obj, list):
        return [_convert_rule_values_from_mil(x) for x in obj]
    if isinstance(obj, dict):
        out: Dict[str, Any] = {}
        for k, v in obj.items():
            if k in ("layerId", "isOpen", "isForAll", "ruleName", "unit", "netName"):
                out[k] = v
            else:
                out[k] = _convert_rule_values_from_mil(v)
        return out
    return obj


def parse_epru(input_path: Path) -> Dict[str, Any]:
    """解析 .epro2 / .epru / .eprj3 工程文件为标准化板级图模型（board.json）。"""
    input_path = Path(input_path)
    source_name, raw_lines, project_meta = _iter_epru_lines(input_path)

    docs: List[Dict[str, Any]] = []
    cur_doc: Optional[Dict[str, Any]] = None
    parse_errors = 0
    total_records = 0

    for line in raw_lines:
        if not line.strip():
            continue
        total_records += 1
        parts = line.split("||", 1)
        if len(parts) != 2:
            parse_errors += 1
            continue
        h_str, rest = parts
        b_str = rest[:-1] if rest.endswith("|") else rest
        try:
            header = json.loads(h_str)
            body = json.loads(b_str) if b_str else {}
        except json.JSONDecodeError:
            parse_errors += 1
            continue

        rtype = header.get("type")
        if rtype == "DOCHEAD":
            cur_doc = {"head": body, "records": []}
            docs.append(cur_doc)
        elif cur_doc is not None:
            cur_doc["records"].append((header, body))

    pcb_docs = [d for d in docs if d["head"].get("docType") == "PCB"]
    if not pcb_docs:
        raise ValueError(f"工程中未找到 PCB 文档: {input_path}")
    pcb = pcb_docs[0]
    fp_map = {
        str(d["head"].get("uuid", "")): d
        for d in docs
        if d["head"].get("docType") == "FOOTPRINT" and d["head"].get("uuid")
    }

    # 先提取 COMPONENT 的 ATTR（位号 Designator / 封装 UUID）与 PAD_NET 映射
    comp_attr_map: Dict[str, Dict[str, Any]] = {}
    pad_net_map: Dict[Tuple[str, str], str] = {}
    for header, body in pcb["records"]:
        rt = header.get("type")
        if rt == "ATTR":
            pid = body.get("parentId")
            key = body.get("key")
            if pid and key:
                comp_attr_map.setdefault(str(pid), {})[str(key)] = body.get("value")
        elif rt == "PAD_NET":
            try:
                arr = json.loads(header.get("id", ""))
                if isinstance(arr, list) and len(arr) >= 3:
                    pad_net_map[(str(arr[1]), str(arr[2]))] = str(body.get("padNet", "") or "")
            except Exception:
                pass

    layers: Dict[int, Dict[str, Any]] = {}
    components: List[Dict[str, Any]] = []
    pads: List[Dict[str, Any]] = []
    lines: List[Dict[str, Any]] = []
    vias: List[Dict[str, Any]] = []
    pours: List[Dict[str, Any]] = []
    regions: List[Dict[str, Any]] = []
    nets: Dict[str, Dict[str, Any]] = {}
    rules: List[Dict[str, Any]] = []
    board_outline: Optional[Dict[str, float]] = None
    record_counts: Counter[str] = Counter()

    for header, body in pcb["records"]:
        rtype = header.get("type", "UNKNOWN")
        record_counts[rtype] += 1

        if rtype == "LAYER":
            lid = body.get("layerId")
            if lid is None:
                raw_lid = header.get("id", "")
                try:
                    parsed_lid = json.loads(raw_lid) if isinstance(raw_lid, str) else raw_lid
                    if isinstance(parsed_lid, list) and len(parsed_lid) >= 2:
                        lid = int(parsed_lid[1])
                except Exception:
                    lid = None
            if lid is not None and body.get("use", False):
                layers[int(lid)] = {
                    "layer_id": int(lid),
                    "layer_type": body.get("layerType", ""),
                    "layer_name": body.get("layerName", ""),
                }
        elif rtype == "COMPONENT":
            cid = str(header.get("id", ""))
            attrs = body.get("attrs", {}) if isinstance(body.get("attrs"), dict) else {}
            extra_attrs = comp_attr_map.get(cid, {})
            designator = str(extra_attrs.get("Designator") or attrs.get("Designator", "") or "")
            fp_uuid = str(extra_attrs.get("Footprint") or "")
            cx_mil = float(body.get("x", 0.0))
            cy_mil = float(body.get("y", 0.0))
            cang = float(body.get("angle", 0.0))
            clayer = int(body.get("layerId") or 1)
            components.append({
                "id": cid,
                "designator": designator,
                "name": attrs.get("Name", ""),
                "footprint_uuid": fp_uuid,
                "layer_id": clayer,
                "x_mm": round(cx_mil * MIL_TO_MM, 4),
                "y_mm": round(cy_mil * MIL_TO_MM, 4),
                "angle_deg": cang,
            })
            # 展开该器件封装内的所有焊盘（嘉立创底层采用局部 Y 轴镜像后逆时针旋转）
            fp_doc = fp_map.get(fp_uuid)
            if fp_doc:
                for fh, fb in fp_doc["records"]:
                    if fh.get("type") != "PAD":
                        continue
                    pnum = str(fb.get("num", ""))
                    px_mil = float(fb.get("centerX", 0.0))
                    py_mil = float(fb.get("centerY", 0.0))
                    if clayer == 2:
                        py_mil = -py_mil
                    rx, ry = _rotate_2d(px_mil, py_mil, cang)
                    gx_mm = round((cx_mil + rx) * MIL_TO_MM, 4)
                    gy_mm = round((cy_mil + ry) * MIL_TO_MM, 4)
                    dp = fb.get("defaultPad") if isinstance(fb.get("defaultPad"), dict) else {}
                    hole = fb.get("hole") if isinstance(fb.get("hole"), dict) else {}
                    hole_w_mm = round(float(hole.get("width", 0.0)) * MIL_TO_MM, 4)
                    hole_h_mm = round(float(hole.get("height", 0.0)) * MIL_TO_MM, 4)
                    pad_ang = float(fb.get("padAngle", 0.0))
                    eff_ang = round((cang + (-pad_ang if clayer == 2 else pad_ang)) % 180.0, 2)
                    pad_layer = int(fb.get("layerId", clayer))
                    if pad_layer in (1, 2):
                        pad_layer = clayer
                    pads.append({
                        "component_id": cid,
                        "designator": designator,
                        "pad_num": pnum,
                        "net": pad_net_map.get((cid, pnum), str(fb.get("netName", "") or "")),
                        "layer_id": pad_layer,
                        "pad_type": "THT" if (hole_w_mm > 0 or hole_h_mm > 0) else "SMD",
                        "x_mm": gx_mm,
                        "y_mm": gy_mm,
                        "width_mm": round(float(dp.get("width", 0.0)) * MIL_TO_MM, 4),
                        "height_mm": round(float(dp.get("height", 0.0)) * MIL_TO_MM, 4),
                        "hole_mm": max(hole_w_mm, hole_h_mm),
                        "angle_deg": eff_ang,
                    })
        elif rtype == "PAD":
            dp = body.get("defaultPad") if isinstance(body.get("defaultPad"), dict) else {}
            hole = body.get("hole") if isinstance(body.get("hole"), dict) else {}
            hole_w_mm = round(float(hole.get("width", 0.0)) * MIL_TO_MM, 4)
            hole_h_mm = round(float(hole.get("height", 0.0)) * MIL_TO_MM, 4)
            pads.append({
                "component_id": "",
                "designator": "BOARD",
                "pad_num": str(body.get("num", header.get("id", ""))),
                "net": str(body.get("netName", "") or ""),
                "layer_id": int(body.get("layerId", 1)),
                "pad_type": "THT" if (hole_w_mm > 0 or hole_h_mm > 0) else "SMD",
                "x_mm": round(float(body.get("centerX", 0.0)) * MIL_TO_MM, 4),
                "y_mm": round(float(body.get("centerY", 0.0)) * MIL_TO_MM, 4),
                "width_mm": round(float(dp.get("width", 0.0)) * MIL_TO_MM, 4),
                "height_mm": round(float(dp.get("height", 0.0)) * MIL_TO_MM, 4),
                "hole_mm": max(hole_w_mm, hole_h_mm),
                "angle_deg": round(float(body.get("padAngle", 0.0)) % 180.0, 2),
            })
        elif rtype == "POUR":
            path_tokens = body.get("path", [])
            pts = _extract_poly_points_mm(path_tokens) if isinstance(path_tokens, list) else []
            bbox = _extract_poly_bbox_mm(path_tokens[0] if (pts and isinstance(path_tokens[0], list)) else path_tokens) if isinstance(path_tokens, list) else None
            pours.append({
                "id": str(header.get("id", "")),
                "name": str(body.get("name", "") or ""),
                "net": str(body.get("netName", "") or ""),
                "layer_id": int(body.get("layerId", 0)),
                "area_mm2": _polygon_area_mm2(pts),
                "bbox_mm": bbox,
                "points_mm": pts,
            })
        elif rtype == "REGION":
            path_tokens = body.get("path", [])
            pts = _extract_poly_points_mm(path_tokens) if isinstance(path_tokens, list) else []
            bbox = _extract_poly_bbox_mm(path_tokens[0] if (pts and isinstance(path_tokens[0], list)) else path_tokens) if isinstance(path_tokens, list) else None
            regions.append({
                "id": str(header.get("id", "")),
                "name": str(body.get("name", "") or ""),
                "region_type": str(body.get("regionType", "") or ""),
                "prohibit_types": list(body.get("prohibitType") or []),
                "layer_id": int(body.get("layerId", 0)),
                "area_mm2": _polygon_area_mm2(pts),
                "bbox_mm": bbox,
                "points_mm": pts,
            })
        elif rtype == "LINE":
            sx = float(body.get("startX", 0.0)) * MIL_TO_MM
            sy = float(body.get("startY", 0.0)) * MIL_TO_MM
            ex = float(body.get("endX", 0.0)) * MIL_TO_MM
            ey = float(body.get("endY", 0.0)) * MIL_TO_MM
            dx, dy = ex - sx, ey - sy
            length = math.hypot(dx, dy)
            angle = math.degrees(math.atan2(dy, dx)) % 180.0
            lines.append({
                "id": header.get("id", ""),
                "net": body.get("netName", ""),
                "layer_id": int(body.get("layerId", 0)),
                "start_mm": [round(sx, 4), round(sy, 4)],
                "end_mm": [round(ex, 4), round(ey, 4)],
                "width_mm": round(float(body.get("width", 0.0)) * MIL_TO_MM, 4),
                "length_mm": round(length, 4),
                "angle_deg": round(angle, 2),
            })
        elif rtype == "VIA":
            vias.append({
                "id": header.get("id", ""),
                "net": body.get("netName", ""),
                "x_mm": round(float(body.get("centerX", 0.0)) * MIL_TO_MM, 4),
                "y_mm": round(float(body.get("centerY", 0.0)) * MIL_TO_MM, 4),
                "hole_mm": round(float(body.get("holeDiameter", 0.0)) * MIL_TO_MM, 4),
                "diameter_mm": round(float(body.get("viaDiameter", 0.0)) * MIL_TO_MM, 4),
                "via_type": body.get("viaType", ""),
            })
        elif rtype == "NET":
            # header.id is typically '["NET","GND"]'
            raw_id = header.get("id", "")
            net_name = ""
            try:
                parsed_id = json.loads(raw_id)
                if isinstance(parsed_id, list) and len(parsed_id) >= 2:
                    net_name = str(parsed_id[1])
            except Exception:
                net_name = str(raw_id)
            if net_name:
                nets[net_name] = {
                    "net": net_name,
                    "differential_name": body.get("differentialName"),
                    "is_positive_net": bool(body.get("isPositiveNet", False)),
                    "equal_length_group": body.get("equalLengthGroupName"),
                }
        elif rtype == "POLY" and body.get("layerId") == 11 and board_outline is None:
            path_tokens = body.get("path", [])
            if isinstance(path_tokens, list):
                board_outline = _extract_poly_bbox_mm(path_tokens)
        elif rtype == "RULE":
            ctx = body.get("ruleContext", {})
            declared_unit = ctx.get("unit") if isinstance(ctx, dict) else None
            converted_ctx = _convert_rule_values_from_mil(ctx) if isinstance(ctx, dict) else ctx
            rules.append({
                "id": header.get("id", ""),
                "state": body.get("ruleState", ""),
                "declared_unit": declared_unit,
                "actual_storage_unit": "mil",
                "unit_trap_corrected": declared_unit == "mm",
                "context_mm": converted_ctx,
            })

    active_nets = sorted({ln["net"] for ln in lines if ln["net"]} | {v["net"] for v in vias if v["net"]})

    return {
        "schema_version": "1.0",
        "source_file": str(input_path.name),
        "epru_entry": source_name,
        "project_meta": project_meta,
        "parse_stats": {
            "total_records": total_records,
            "parse_errors": parse_errors,
            "document_count": len(docs),
            "pcb_record_counts": dict(record_counts),
        },
        "board_outline_mm": board_outline,
        "layers": sorted(layers.values(), key=lambda x: x["layer_id"]),
        "summary": {
            "component_count": len(components),
            "pad_count": len(pads),
            "smd_pad_count": sum(1 for pd in pads if pd["pad_type"] == "SMD"),
            "defined_net_count": len(nets),
            "routed_net_count": len(active_nets),
            "line_count": len(lines),
            "total_track_length_mm": round(sum(ln["length_mm"] for ln in lines), 2),
            "via_count": len(vias),
            "teardrop_count": record_counts.get("TEARDROP", 0),
            "pour_count": record_counts.get("POUR", 0),
            "poured_count": record_counts.get("POURED", 0),
            "region_count": len(regions),
            "fill_count": record_counts.get("FILL", 0),
        },
        "nets": list(nets.values()),
        "components": components,
        "pads": pads,
        "lines": lines,
        "vias": vias,
        "pours": pours,
        "regions": regions,
        "rules": rules,
    }


def export_board_json(board: Dict[str, Any], output_path: Path) -> None:
    """将板级图模型序列化写入 board.json。"""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="解析嘉立创EDA .epro2/.epru 工程为 board.json")
    parser.add_argument("--input", required=True, type=Path, help="输入工程路径 (.epro2 / .epru)")
    parser.add_argument("--output", required=True, type=Path, help="输出 board.json 路径")
    args = parser.parse_args()

    board = parse_epru(args.input)
    export_board_json(board, args.output)
    s = board["summary"]
    o = board["board_outline_mm"] or {}
    print(
        f"[OK] 解析完成: records={board['parse_stats']['total_records']} "
        f"errors={board['parse_stats']['parse_errors']} "
        f"outline={o.get('width_mm')}x{o.get('height_mm')}mm "
        f"comps={s['component_count']} lines={s['line_count']} vias={s['via_count']}"
    )


if __name__ == "__main__":
    main()
