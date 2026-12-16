"""§5.1 走线代价函数与逐图元规范评分实现。

输入：board.json + rules/lceda-rules.yaml
输出：audit.json（违规图元定位 + 分项走线代价得分）与 diff.json（修复前后对比）。
"""

from __future__ import annotations

import argparse
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Tuple


_SW_NET_RE = re.compile(r"(^|[_-])(SW|LX|PHASE|PH|BUCK_SW|DRV_SW)\d*($|[_-])", re.IGNORECASE)


def _point_in_polygon(px: float, py: float, pts: List[List[float]]) -> bool:
    """射线法判断点 (px, py) 是否落在多边形内部。"""
    if len(pts) < 3:
        return False
    inside = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def _dist_point_to_rotated_pad(px: float, py: float, pad: Dict[str, Any]) -> float:
    """计算点 (px, py) 到旋转矩形焊盘边界的最短欧氏距离（点在焊盘内返回 0.0）。"""
    dx = px - float(pad["x_mm"])
    dy = py - float(pad["y_mm"])
    rad = math.radians(-float(pad.get("angle_deg", 0.0)))
    ca, sa = math.cos(rad), math.sin(rad)
    lx = dx * ca - dy * sa
    ly = dx * sa + dy * ca
    hw = float(pad.get("width_mm", 0.0)) * 0.5
    hh = float(pad.get("height_mm", 0.0)) * 0.5
    cx = max(-hw, min(hw, lx))
    cy = max(-hh, min(hh, ly))
    return math.hypot(lx - cx, ly - cy)


def _pt_key(pt: List[float], decimals: int = 3) -> Tuple[float, float]:
    return (round(float(pt[0]), decimals), round(float(pt[1]), decimals))


def _is_standard_angle(angle_deg: float, tol_deg: float = 1.0) -> bool:
    """检查线段角度是否落在 0° / 45° / 90° / 135° / 180° 容差内。"""
    for target in (0.0, 45.0, 90.0, 135.0, 180.0):
        if abs(angle_deg - target) <= tol_deg:
            return True
    return False


def _is_diagonal_45(angle_deg: float, tol_deg: float = 1.0) -> bool:
    """检查线段是否为 45° 或 135° 斜线段。"""
    return abs(angle_deg - 45.0) <= tol_deg or abs(angle_deg - 135.0) <= tol_deg


def _point_to_segment_dist(
    px: float,
    py: float,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
) -> Tuple[float, float]:
    """返回点 (px, py) 到线段 (x1,y1)-(x2,y2) 的最近距离及投影比例 t∈[0,1]。"""
    dx, dy = x2 - x1, y2 - y1
    len2 = dx * dx + dy * dy
    if len2 < 1e-12:
        return math.hypot(px - x1, py - y1), 0.0
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / len2))
    proj_x = x1 + t * dx
    proj_y = y1 + t * dy
    return math.hypot(px - proj_x, py - proj_y), t


def _turn_angle_deg(v1: Tuple[float, float], v2: Tuple[float, float]) -> float:
    """计算连续两段同向向量之间的转角（0°=共线直行，45°=标准拐角，90°=直角，>90°=锐角折返）。"""
    m1 = math.hypot(*v1)
    m2 = math.hypot(*v2)
    if m1 < 1e-6 or m2 < 1e-6:
        return 0.0
    cos_v = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (m1 * m2)))
    return math.degrees(math.acos(cos_v))


def load_rules_yaml(rules_path: Path) -> Dict[str, Any]:
    """读取 rules/lceda-rules.yaml 判据文件（无第三方 YAML 依赖的轻量解析）。"""
    text = Path(rules_path).read_text(encoding="utf-8")
    rules: Dict[str, Dict[str, Any]] = {}
    cur: Dict[str, Any] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("- id:"):
            if cur.get("id"):
                rules[cur["id"]] = cur
            cur = {"id": line.split(":", 1)[1].strip().strip('"')}
        elif ":" in line and cur:
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip().strip('"')
            try:
                v_num: Any = float(v)
                if v_num.is_integer():
                    v_num = int(v_num)
                cur[k] = v_num
            except ValueError:
                cur[k] = v
    if cur.get("id"):
        rules[cur["id"]] = cur
    return {"rules": rules}


def evaluate_board(board: Dict[str, Any], rules: Dict[str, Any]) -> Dict[str, Any]:
    """对板级图模型逐图元运行判据与 §5.1 走线代价函数。"""
    rule_map = rules.get("rules", {})
    angle_tol = float(rule_map.get("RT-11", {}).get("阈值", 1.0))
    long_diag_thresh = float(rule_map.get("RT-11B", {}).get("阈值", 3.0))
    frag_thresh = float(rule_map.get("RT-26", {}).get("阈值", 0.5))
    noise_dist = float(rule_map.get("RT-25", {}).get("阈值", 2.0))
    passthrough_dist = float(rule_map.get("RT-33", {}).get("阈值", 0.35))
    return_via_max = float(rule_map.get("L18", {}).get("阈值", 1.0))
    sw_max_area_mm2 = float(rule_map.get("PW-10", {}).get("阈值", 100.0))
    parallel_w_factor = float(rule_map.get("RT-23", {}).get("阈值", 2.0))

    lines = board.get("lines", [])
    vias = board.get("vias", [])
    components = board.get("components", [])
    pads = board.get("pads", [])
    pours = board.get("pours", [])
    layer_names = {l["layer_id"]: l["layer_name"] for l in board.get("layers", [])}

    # 1. 线段级统计（方向、长斜拉线、碎片段、分层）
    non_45_segments: List[Dict[str, Any]] = []
    long_diagonal_segments: List[Dict[str, Any]] = []
    fragment_segments: List[Dict[str, Any]] = []
    layer_stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"count": 0, "length_mm": 0.0})
    total_length_mm = 0.0
    fragment_length_mm = 0.0

    # 按 (net, layer_id) 建图用于顶点转角与三通识别
    adj: Dict[Tuple[str, int], Dict[Tuple[float, float], List[Tuple[Tuple[float, float], Dict[str, Any]]]]] = defaultdict(lambda: defaultdict(list))

    for ln in lines:
        length = float(ln["length_mm"])
        angle_deg = float(ln["angle_deg"])
        total_length_mm += length
        lname = layer_names.get(ln["layer_id"], f"Layer_{ln['layer_id']}")
        layer_stats[lname]["count"] += 1
        layer_stats[lname]["length_mm"] = round(layer_stats[lname]["length_mm"] + length, 2)

        if not _is_standard_angle(angle_deg, tol_deg=angle_tol):
            non_45_segments.append({"id": ln["id"], "net": ln["net"], "angle_deg": angle_deg, "length_mm": length})
        elif _is_diagonal_45(angle_deg, tol_deg=angle_tol) and length > long_diag_thresh:
            long_diagonal_segments.append({
                "id": ln["id"],
                "net": ln["net"],
                "layer": lname,
                "angle_deg": angle_deg,
                "length_mm": round(length, 3),
            })

        if length < frag_thresh:
            fragment_length_mm += length
            fragment_segments.append({"id": ln["id"], "net": ln["net"], "layer": lname, "length_mm": length})

        p1 = _pt_key(ln["start_mm"])
        p2 = _pt_key(ln["end_mm"])
        if p1 != p2:
            key = (ln["net"], int(ln["layer_id"]))
            adj[key][p1].append((p2, ln))
            adj[key][p2].append((p1, ln))

    # 2. 顶点转角分析：严格区分度=2（连续折点）与度>=3（T形/星形节点）
    bends_45 = 0
    bends_90 = 0
    bends_acute_foldback: List[Dict[str, Any]] = []
    t_junction_nodes = 0
    noise_vertices = 0

    for (net, lid), graph in adj.items():
        lname = layer_names.get(lid, f"Layer_{lid}")
        for pt, neighbors in graph.items():
            deg = len(neighbors)
            if deg >= 3:
                t_junction_nodes += 1
                continue
            if deg == 2:
                (n1, ln1), (n2, ln2) = neighbors
                v1 = (pt[0] - n1[0], pt[1] - n1[1])
                v2 = (n2[0] - pt[0], n2[1] - pt[1])
                turn = _turn_angle_deg(v1, v2)
                if turn <= 1.5:
                    continue
                if abs(turn - 45.0) <= 2.0:
                    bends_45 += 1
                elif abs(turn - 90.0) <= 2.0:
                    bends_90 += 1
                elif turn > 92.0:
                    bends_acute_foldback.append({
                        "net": net,
                        "layer": lname,
                        "xy_mm": list(pt),
                        "turn_deg": round(turn, 2),
                        "seg_lengths_mm": [ln1["length_mm"], ln2["length_mm"]],
                    })
                if min(ln1["length_mm"], ln2["length_mm"]) < noise_dist:
                    noise_vertices += 1

    # 3. 同层穿器件中心内部走线检测（RT-33）
    # 排除极短线段（<0.8 mm）及端点紧邻器件中心的情况（0.15 < t < 0.85），聚焦真正横穿器件本体的走线
    component_passthroughs: List[Dict[str, Any]] = []
    seen_passthrough: set[Tuple[str, str]] = set()
    for comp in components:
        cx = float(comp["x_mm"])
        cy = float(comp["y_mm"])
        clayer = int(comp["layer_id"])
        cname = comp.get("name") or comp.get("designator") or comp.get("id", "")[:8]
        for ln in lines:
            if int(ln["layer_id"]) != clayer or float(ln["length_mm"]) < 0.8:
                continue
            dist, t = _point_to_segment_dist(
                cx,
                cy,
                float(ln["start_mm"][0]),
                float(ln["start_mm"][1]),
                float(ln["end_mm"][0]),
                float(ln["end_mm"][1]),
            )
            if dist <= passthrough_dist and 0.15 < t < 0.85:
                pair_key = (str(comp.get("id", cname)), str(ln["id"]))
                if pair_key in seen_passthrough:
                    continue
                seen_passthrough.add(pair_key)
                component_passthroughs.append({
                    "component": cname,
                    "component_id": comp.get("id"),
                    "layer": layer_names.get(clayer, f"Layer_{clayer}"),
                    "line_id": ln["id"],
                    "net": ln["net"],
                    "center_dist_mm": round(dist, 3),
                    "line_length_mm": round(float(ln["length_mm"]), 2),
                })

    # 4. 回流地孔距离检查（L18）：所有非地过孔到最近 GND/AGND/PGND 过孔的距离
    gnd_nets = {"GND", "AGND", "PGND", "DGND"}
    gnd_vias = [v for v in vias if v.get("net", "").upper() in gnd_nets]
    non_gnd_vias = [v for v in vias if v.get("net", "").upper() not in gnd_nets]
    vias_within_1mm = 0
    vias_over_1mm: List[Dict[str, Any]] = []
    for v in non_gnd_vias:
        if not gnd_vias:
            break
        min_d = min(math.hypot(v["x_mm"] - g["x_mm"], v["y_mm"] - g["y_mm"]) for g in gnd_vias)
        if min_d <= return_via_max:
            vias_within_1mm += 1
        else:
            vias_over_1mm.append({
                "id": v["id"],
                "net": v["net"],
                "xy_mm": [v["x_mm"], v["y_mm"]],
                "nearest_gnd_via_mm": round(min_d, 3),
            })

    # 5. AGND / PGND 分离统计
    net_seg_counts: Dict[str, int] = defaultdict(int)
    for ln in lines:
        net_seg_counts[ln["net"]] += 1

    # 5.1 DFM-01: 盘中孔检测（Via-in-Pad，仅核查未声明树脂塞孔时的 SMD 贴片焊盘）
    smd_pads = [pd for pd in pads if str(pd.get("pad_type", "SMD")).upper() == "SMD"]
    via_in_pad_violations: List[Dict[str, Any]] = []
    for v in vias:
        vx = float(v["x_mm"])
        vy = float(v["y_mm"])
        hole_r = float(v.get("hole_mm", 0.3)) * 0.5
        for pd in smd_pads:
            pw = float(pd.get("width_mm", 0.0))
            ph = float(pd.get("height_mm", 0.0))
            max_span = max(pw, ph) + hole_r + 0.5
            if abs(vx - float(pd["x_mm"])) > max_span or abs(vy - float(pd["y_mm"])) > max_span:
                continue
            if _dist_point_to_rotated_pad(vx, vy, pd) <= hole_r + 0.01:
                via_in_pad_violations.append({
                    "rule_id": "DFM-01",
                    "severity": "P0",
                    "designator": pd.get("designator", ""),
                    "pad_num": pd.get("pad_num", ""),
                    "net": v.get("net") or pd.get("net", ""),
                    "layer": layer_names.get(int(pd.get("layer_id", 1)), f"Layer_{pd.get('layer_id', 1)}"),
                    "via_id": v.get("id", ""),
                    "via_xy_mm": [round(vx, 4), round(vy, 4)],
                    "hole_mm": round(hole_r * 2.0, 4),
                    "pad_size_mm": [round(pw, 3), round(ph, 3)],
                })

    # 5.2 RT-34: 悬空死端线头检测（图论度=1且未落于焊盘、过孔或同网铺铜内的端点）
    dangling_stubs: List[Dict[str, Any]] = []
    if pads:
        pads_by_layer: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
        tht_pads: List[Dict[str, Any]] = []
        for pd in pads:
            if str(pd.get("pad_type", "")).upper() == "THT":
                tht_pads.append(pd)
            else:
                pads_by_layer[int(pd.get("layer_id", 1))].append(pd)
        pours_by_net_layer: Dict[Tuple[str, int], List[Dict[str, Any]]] = defaultdict(list)
        for pr in pours:
            pours_by_net_layer[(str(pr.get("net", "")), int(pr.get("layer_id", 0)))].append(pr)
        vias_by_net: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for v in vias:
            vias_by_net[str(v.get("net", ""))].append(v)

        for (net, lid), graph in adj.items():
            lname = layer_names.get(lid, f"Layer_{lid}")
            cand_pads = pads_by_layer.get(lid, []) + tht_pads
            cand_vias = vias_by_net.get(net, []) if net else vias
            cand_pours = pours_by_net_layer.get((net, lid), [])
            for pt, neighbors in graph.items():
                if len(neighbors) != 1:
                    continue
                px, py = pt
                anchored = False
                for v in cand_vias:
                    vr = max(float(v.get("diameter_mm", 0.6)) * 0.5, 0.25) + 0.15
                    if math.hypot(px - float(v["x_mm"]), py - float(v["y_mm"])) <= vr:
                        anchored = True
                        break
                if not anchored:
                    for pd in cand_pads:
                        if net and pd.get("net") and pd.get("net") != net:
                            continue
                        if _dist_point_to_rotated_pad(px, py, pd) <= 0.15:
                            anchored = True
                            break
                if not anchored:
                    for pr in cand_pours:
                        bb = pr.get("bbox_mm")
                        if bb and (bb["min_x_mm"] - 0.1 <= px <= bb["max_x_mm"] + 0.1 and bb["min_y_mm"] - 0.1 <= py <= bb["max_y_mm"] + 0.1):
                            if _point_in_polygon(px, py, pr.get("points_mm", [])):
                                anchored = True
                                break
                if not anchored:
                    _, ln = neighbors[0]
                    dangling_stubs.append({
                        "rule_id": "RT-34",
                        "severity": "P1",
                        "net": net,
                        "layer": lname,
                        "xy_mm": [px, py],
                        "line_id": ln["id"],
                        "length_mm": round(float(ln["length_mm"]), 3),
                    })

    # 5.3 PW-10: DC-DC 功率回路 SW 节点铜皮面积检测（上限 100 mm²）
    sw_pour_violations: List[Dict[str, Any]] = []
    sw_pours_measured: List[Dict[str, Any]] = []
    for pr in pours:
        net_s = str(pr.get("net", ""))
        name_s = str(pr.get("name", ""))
        if _SW_NET_RE.search(net_s) or _SW_NET_RE.search(name_s):
            area = round(float(pr.get("area_mm2", 0.0)), 2)
            entry = {
                "rule_id": "PW-10",
                "severity": "P1",
                "pour_id": pr.get("id", ""),
                "net": net_s,
                "name": name_s,
                "layer": layer_names.get(int(pr.get("layer_id", 0)), f"Layer_{pr.get('layer_id', 0)}"),
                "area_mm2": area,
                "limit_mm2": sw_max_area_mm2,
            }
            sw_pours_measured.append(entry)
            if area > sw_max_area_mm2:
                sw_pour_violations.append(entry)

    # 5.4 RT-23: 同网同层并行冗余走线检测（间距 < 2W 且重叠 >= 0.5 mm）
    parallel_redundant_traces: List[Dict[str, Any]] = []
    lines_by_net_layer: Dict[Tuple[str, int], List[Dict[str, Any]]] = defaultdict(list)
    for ln in lines:
        if ln.get("net") and float(ln["length_mm"]) >= 0.5:
            lines_by_net_layer[(str(ln["net"]), int(ln["layer_id"]))].append(ln)

    for (net, lid), segs in lines_by_net_layer.items():
        if len(segs) < 2:
            continue
        lname = layer_names.get(lid, f"Layer_{lid}")
        n_segs = len(segs)
        for i in range(n_segs):
            s1 = segs[i]
            x1, y1 = float(s1["start_mm"][0]), float(s1["start_mm"][1])
            x2, y2 = float(s1["end_mm"][0]), float(s1["end_mm"][1])
            l1 = float(s1["length_mm"])
            ux, uy = (x2 - x1) / l1, (y2 - y1) / l1
            a1 = float(s1["angle_deg"])
            w1 = max(float(s1.get("width_mm", 0.2)), 0.12)
            p1a, p1b = _pt_key(s1["start_mm"]), _pt_key(s1["end_mm"])
            for j in range(i + 1, n_segs):
                s2 = segs[j]
                a2 = float(s2["angle_deg"])
                ang_diff = abs(a1 - a2)
                if min(ang_diff, 180.0 - ang_diff) > 2.0:
                    continue
                p2a, p2b = _pt_key(s2["start_mm"]), _pt_key(s2["end_mm"])
                if p1a in (p2a, p2b) or p1b in (p2a, p2b):
                    continue
                sx2, sy2 = float(s2["start_mm"][0]), float(s2["start_mm"][1])
                ex2, ey2 = float(s2["end_mm"][0]), float(s2["end_mm"][1])
                # 计算 s2 端点在 s1 坐标系中的投影与法向距离
                perp = abs((sx2 - x1) * (-uy) + (sy2 - y1) * ux)
                max_sep = parallel_w_factor * max(w1, float(s2.get("width_mm", 0.2)))
                if perp <= 0.005 or perp >= max_sep:
                    continue
                t_a = (sx2 - x1) * ux + (sy2 - y1) * uy
                t_b = (ex2 - x1) * ux + (ey2 - y1) * uy
                lo, hi = (t_a, t_b) if t_a <= t_b else (t_b, t_a)
                overlap = min(l1, hi) - max(0.0, lo)
                if overlap >= 0.5:
                    parallel_redundant_traces.append({
                        "rule_id": "RT-23",
                        "severity": "P1",
                        "net": net,
                        "layer": lname,
                        "line_ids": [s1["id"], s2["id"]],
                        "perp_dist_mm": round(perp, 3),
                        "overlap_mm": round(overlap, 3),
                        "xy_mm": [round((x1 + x2) * 0.5, 3), round((y1 + y2) * 0.5, 3)],
                    })

    # 6. §5.1 加权走线代价分（含长斜拉线 RT-11B、穿器件 RT-33 及新增 DFM/EMI 规则）
    total_bends = bends_45 + bends_90 + len(bends_acute_foldback)
    fatal_angle_count = len(non_45_segments) + bends_90 + len(bends_acute_foldback)
    cost_breakdown = {
        "length_mm_x1": round(total_length_mm * 1.0, 2),
        "fatal_angles_x500": fatal_angle_count * 500,
        "bends_x50": total_bends * 50,
        "fragments_x200": len(fragment_segments) * 200,
        "noise_vertices_x300": noise_vertices * 300,
        "long_diagonals_x150": len(long_diagonal_segments) * 150,
        "component_passthroughs_x300": len(component_passthroughs) * 300,
        "via_in_pad_x400": len(via_in_pad_violations) * 400,
        "dangling_stubs_x350": len(dangling_stubs) * 350,
        "sw_pour_oversize_x500": len(sw_pour_violations) * 500,
        "parallel_redundant_x200": len(parallel_redundant_traces) * 200,
    }
    total_cost = round(sum(cost_breakdown.values()), 2)

    return {
        "source_file": board.get("source_file"),
        "metrics": {
            "total_lines": len(lines),
            "total_length_mm": round(total_length_mm, 2),
            "avg_segment_mm": round(total_length_mm / len(lines), 2) if lines else 0.0,
            "layer_distribution": dict(layer_stats),
            "non_45_segment_count": len(non_45_segments),
            "non_45_ratio_pct": round(100.0 * len(non_45_segments) / len(lines), 2) if lines else 0.0,
            "long_diagonal_gt_3mm_count": len(long_diagonal_segments),
            "component_passthrough_count": len(component_passthroughs),
            "fragment_lt_0_5mm_count": len(fragment_segments),
            "fragment_ratio_pct": round(100.0 * len(fragment_segments) / len(lines), 2) if lines else 0.0,
            "fragment_length_mm": round(fragment_length_mm, 2),
            "fragment_length_ratio_pct": round(100.0 * fragment_length_mm / total_length_mm, 2) if total_length_mm else 0.0,
            "bends_45_count": bends_45,
            "bends_90_count": bends_90,
            "bends_acute_foldback_count": len(bends_acute_foldback),
            "t_junction_node_count": t_junction_nodes,
            "noise_vertex_count": noise_vertices,
            "non_gnd_via_count": len(non_gnd_vias),
            "return_via_le_1mm_count": vias_within_1mm,
            "return_via_le_1mm_pct": round(100.0 * vias_within_1mm / len(non_gnd_vias), 2) if non_gnd_vias else 100.0,
            "agnd_segment_count": net_seg_counts.get("AGND", 0),
            "pgnd_segment_count": net_seg_counts.get("PGND", 0),
            "via_in_pad_count": len(via_in_pad_violations),
            "dangling_stub_count": len(dangling_stubs),
            "sw_pour_oversize_count": len(sw_pour_violations),
            "parallel_redundant_count": len(parallel_redundant_traces),
        },
        "cost_score": {
            "total": total_cost,
            "breakdown": cost_breakdown,
        },
        "violations_sample": {
            "non_45_segments": non_45_segments[:20],
            "long_diagonal_segments": long_diagonal_segments[:20],
            "component_passthroughs": component_passthroughs[:20],
            "acute_foldbacks": bends_acute_foldback[:20],
            "return_vias_over_1mm": vias_over_1mm[:20],
            "via_in_pad": via_in_pad_violations[:50],
            "dangling_stubs": dangling_stubs[:50],
            "sw_pour_oversize": sw_pour_violations[:20],
            "sw_pours_measured": sw_pours_measured[:20],
            "parallel_redundant_traces": parallel_redundant_traces[:30],
        },
    }


def compare_audits(before_audit: Dict[str, Any], after_audit: Dict[str, Any]) -> Dict[str, Any]:
    """对比修复前后的评分结果，产出 diff.json 并判定分数是否劣化。"""
    b_score = float(before_audit["cost_score"]["total"])
    a_score = float(after_audit["cost_score"]["total"])
    delta = round(a_score - b_score, 2)
    return {
        "before_total_cost": b_score,
        "after_total_cost": a_score,
        "delta_cost": delta,
        "improved": delta < 0,
        "rollback_required": delta > 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="对 board.json 运行规范判据与 §5.1 走线代价评分")
    parser.add_argument("--board", required=True, type=Path, help="输入 board.json 路径")
    parser.add_argument("--rules", required=True, type=Path, help="输入 lceda-rules.yaml 路径")
    parser.add_argument("--output", required=True, type=Path, help="输出 audit.json 路径")
    args = parser.parse_args()

    board = json.loads(args.board.read_text(encoding="utf-8"))
    rules = load_rules_yaml(args.rules)
    audit = evaluate_board(board, rules)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    m = audit["metrics"]
    print(
        f"[OK] 评分完成: lines={m['total_lines']} frags<0.5mm={m['fragment_lt_0_5mm_count']}({m['fragment_ratio_pct']}%) "
        f"non45={m['non_45_segment_count']} longDiag={m['long_diagonal_gt_3mm_count']} "
        f"passThrough={m['component_passthrough_count']} bends90={m['bends_90_count']} "
        f"foldbacks={m['bends_acute_foldback_count']} t_junc={m['t_junction_node_count']} "
        f"cost={audit['cost_score']['total']}"
    )


if __name__ == "__main__":
    main()
