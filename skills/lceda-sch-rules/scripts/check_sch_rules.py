#!/usr/bin/env python3
"""
EasyEDA Pro (.esch2) Schematic Drafting Standards Checker (lceda-sch-rules)

Audits one or more `.esch2` files (or a project directory containing `sch/*/*.esch2`)
against the quantitative `SCH-*` drafting rules defined in `lceda-sch-rules/SKILL.md`.

Usage:
    python check_sch_rules.py <path_to_project_dir_or_esch2>
"""

import collections
import glob
import json
import math
import os
import re
import sys

TITLE_BLOCK_X1 = 460.0
TITLE_BLOCK_Y2 = 190.0
SAFE_TITLE_CLEARANCE_Y = 230.0

POWER_NET_HINTS = (
    "3V3", "A3V3", "5V", "12V", "24V", "VBAT", "BUS_IN", "VBUS", "VCC", "VDD",
    "VDDA", "VREF", "VSYS", "VIN", "VOUT", "BUCK", "AVDD", "DVDD", "PVDD",
)

EXPECTED_RECT_COLOR = "#4A7EBB"
EXPECTED_RECT_STYLE = "SHORT_DASH"
EXPECTED_RECT_WIDTH = 1
EXPECTED_RECT_RADIUS = 6

EXPECTED_TITLE_COLOR = "#1F4E79"
EXPECTED_TITLE_SIZE = 12
EXPECTED_TITLE_OFFSET = (12.0, -18.0)

EXPECTED_PWR_WIRE_COLOR = "#D90000"
EXPECTED_PWR_WIRE_WIDTH = 2


def parse_v3_docs(path):
    docs = []
    cur_head = None
    cur_recs = None
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or "||" not in line:
                continue
            o_s, i_s = line.split("||", 1)
            if i_s.endswith("|"):
                i_s = i_s[:-1]
            o = json.loads(o_s)
            i = json.loads(i_s) if i_s else ""
            if o.get("type") == "DOCHEAD":
                cur_head = i
                cur_recs = {}
                docs.append((cur_head, cur_recs))
            else:
                k = (o.get("type"), o.get("id", o.get("type")))
                tk = o.get("ticket", 0)
                if k not in cur_recs or tk >= cur_recs[k][0]:
                    cur_recs[k] = (tk, i)
    return [
        (h, {k: v[1] for k, v in r.items() if v[1] != "" and v[1] is not None})
        for h, r in docs
    ]


def transform_point(px, py, cx, cy, rot_deg, mirror):
    rad = math.radians(rot_deg or 0)
    ca, sa = math.cos(rad), math.sin(rad)
    rx = px * ca - py * sa
    ry = px * sa + py * ca
    if mirror:
        rx = -rx
    return (round(rx + cx, 2), round(ry + cy, 2))


def point_on_seg(px, py, x1, y1, x2, y2, tol=0.6):
    if min(x1, x2) - tol <= px <= max(x1, x2) + tol and min(y1, y2) - tol <= py <= max(y1, y2) + tol:
        dx, dy = x2 - x1, y2 - y1
        if abs(dx) < 1e-6 and abs(dy) < 1e-6:
            return math.hypot(px - x1, py - y1) <= tol
        return abs(dy * px - dx * py + x2 * y1 - y2 * x1) / math.hypot(dx, dy) <= tol
    return False


def is_power_net(name):
    if not name:
        return False
    u = name.upper()
    if any(g in u for g in ("GND", "VSS")):
        return False
    if u.startswith("ADC_"):
        return False
    return any(tok in u for tok in POWER_NET_HINTS)


def check_sheet(path):
    sname = os.path.splitext(os.path.basename(path))[0]
    issues = []  # list of (severity, rule_id, message)
    docs = parse_v3_docs(path)

    symbols = {}
    sch = None
    for head, recs in docs:
        dt = head.get("docType")
        if dt == "SYMBOL":
            meta = recs.get(("META", "META"), {})
            pins = {}
            for (t, rid), d in recs.items():
                if t == "PIN":
                    pins[rid] = {
                        "x": d.get("x", 0),
                        "y": d.get("y", 0),
                        "partId": d.get("partId", ""),
                    }
            symbols[head["uuid"]] = {
                "title": meta.get("title", ""),
                "docType": meta.get("docType"),
                "pins": pins,
            }
        elif dt == "SCH_PAGE":
            sch = recs

    if sch is None:
        return sname, [("ERROR", "SCH-SH-00", "Missing SCH_PAGE document")]

    if not re.match(r"^\d+_[A-Z0-9_]+$", sname):
        issues.append(("WARN", "SCH-SH-04", f"Sheet name '{sname}' does not match '<Seq>_<UPPER_SNAKE>'"))

    comps = {}
    comp_attrs = collections.defaultdict(list)
    wires = {}
    wire_lines = collections.defaultdict(list)
    wire_attrs = collections.defaultdict(list)
    rects = []
    texts = []

    for (t, rid), d in sch.items():
        if t == "COMPONENT":
            comps[rid] = d
        elif t == "WIRE":
            wires[rid] = d
        elif t == "RECT":
            rects.append((rid, d))
        elif t == "TEXT":
            texts.append((rid, d))
    for (t, rid), d in sch.items():
        if t == "LINE":
            lg = d.get("lineGroup")
            if lg in wires:
                wire_lines[lg].append(d)
        elif t == "ATTR":
            pid = d.get("parentId", "")
            if pid in comps:
                comp_attrs[pid].append(d)
            elif pid in wires:
                wire_attrs[pid].append(d)

    # 1. Check A4 frame (SCH-SH-01)
    has_a4 = False
    for cid, c in comps.items():
        amap = {a["key"]: a for a in comp_attrs[cid] if a.get("key")}
        sym = symbols.get(amap.get("Symbol", {}).get("value", ""), {})
        if sym.get("docType") == 20:
            if "A4" in sym.get("title", "") and c.get("x") == 0 and c.get("y") == 0 and c.get("rotation", 0) == 0:
                has_a4 = True
            else:
                issues.append(("WARN", "SCH-SH-01", f"Non-standard sheet frame '{sym.get('title')}' at ({c.get('x')},{c.get('y')}) rot={c.get('rotation')}"))
    if not has_a4:
        issues.append(("ERROR", "SCH-SH-01", "Missing standard Drawing-Symbol_A4 frame at (0,0)"))

    # 2. Check module boxes (SCH-BX-01..05, SCH-SH-02, SCH-SH-03)
    boxes = []
    if not rects:
        issues.append(("ERROR", "SCH-BX-01", "No module partition RECT boxes found on sheet"))
    for rid, r in rects:
        x1, x2 = min(r.get("dotX1", 0), r.get("dotX2", 0)), max(r.get("dotX1", 0), r.get("dotX2", 0))
        y1, y2 = min(r.get("dotY1", 0), r.get("dotY2", 0)), max(r.get("dotY1", 0), r.get("dotY2", 0))
        boxes.append((x1, x2, y1, y2))
        if (r.get("strokeColor") or "").upper() != EXPECTED_RECT_COLOR or r.get("strokeStyle") != EXPECTED_RECT_STYLE or r.get("strokeWidth") != EXPECTED_RECT_WIDTH:
            issues.append(("ERROR", "SCH-BX-01", f"Box [{x1},{x2}]x[{y1},{y2}] style mismatch: color={r.get('strokeColor')} style={r.get('strokeStyle')} width={r.get('strokeWidth')}"))
        if r.get("fillColor") not in ("none", "", None) or r.get("radiusX") != EXPECTED_RECT_RADIUS or r.get("radiusY") != EXPECTED_RECT_RADIUS:
            issues.append(("WARN", "SCH-BX-02", f"Box [{x1},{x2}]x[{y1},{y2}] fill/radius mismatch: fill={r.get('fillColor')} r=({r.get('radiusX')},{r.get('radiusY')})"))
        if x1 < 30 or x2 > 1145 or y2 > 790:
            issues.append(("WARN", "SCH-SH-02", f"Box [{x1},{x2}]x[{y1},{y2}] exceeds safe A4 area [35..1140, <=785]"))
        if x2 > TITLE_BLOCK_X1 and y1 < TITLE_BLOCK_Y2:
            issues.append(("ERROR", "SCH-SH-03", f"Box [{x1},{x2}]x[{y1},{y2}] overlaps A4 title block (X>={TITLE_BLOCK_X1}, Y<={TITLE_BLOCK_Y2}) [SCH-AP-01]"))
        elif x2 > TITLE_BLOCK_X1 and y1 < SAFE_TITLE_CLEARANCE_Y:
            issues.append(("WARN", "SCH-SH-03", f"Box [{x1},{x2}]x[{y1},{y2}] clearance above title block < 40 (Y1={y1} < {SAFE_TITLE_CLEARANCE_Y})"))

    # 3. Check module titles (SCH-BX-06..08)
    for rid, tx in texts:
        val = tx.get("value", "").strip()
        if not val:
            continue
        x, y = tx.get("x", 0), tx.get("y", 0)
        if (tx.get("color") or "").upper() != EXPECTED_TITLE_COLOR or tx.get("fontSize") != EXPECTED_TITLE_SIZE or not tx.get("fontWeight"):
            issues.append(("WARN", "SCH-BX-06", f"Title '{val[:24]}' style mismatch: color={tx.get('color')} sz={tx.get('fontSize')} bold={tx.get('fontWeight')}"))
        matched = [b for b in boxes if b[0] <= x <= b[1] and b[2] <= y <= b[3]]
        if matched:
            b = matched[0]
            dx, dy = round(x - b[0], 1), round(y - b[3], 1)
            if (dx, dy) != EXPECTED_TITLE_OFFSET:
                issues.append(("WARN", "SCH-BX-07", f"Title '{val[:24]}' offset ({dx:+g},{dy:+g}) != (+12,-18)"))

    # 4. Check components, mirroring, rotation, attribute visibility, netflags
    part_pin_pts = set()
    nf_items = []
    part_count = 0
    bad_grid_pts = []
    nf_pin_map = collections.defaultdict(list)

    for cid, c in comps.items():
        amap = {a["key"]: a for a in comp_attrs[cid] if a.get("key")}
        sym = symbols.get(amap.get("Symbol", {}).get("value", ""), {})
        dt = sym.get("docType")
        if dt not in (2, 18, 19):
            continue
        cx, cy = c.get("x", 0), c.get("y", 0)
        rot = c.get("rotation", 0)
        mir = c.get("isMirror", False)

        if round(cx % 5, 2) != 0 or round(cy % 5, 2) != 0:
            bad_grid_pts.append((amap.get("Designator", {}).get("value") or amap.get("Net", {}).get("value") or cid, cx, cy))
        if mir:
            issues.append(("ERROR", "SCH-PL-04", f"Component/Symbol '{amap.get('Designator',{}).get('value') or sym.get('title')}' is mirrored (isMirror=true)"))

        in_any_box = any(b[0] <= cx <= b[1] and b[2] <= cy <= b[3] for b in boxes) if boxes else True

        if dt == 2:
            part_count += 1
            des = amap.get("Designator", {}).get("value", "")
            if not in_any_box:
                issues.append(("ERROR", "SCH-BX-05", f"Component '{des}' at ({cx},{cy}) is outside all module boxes"))
            if re.match(r"^U\d+", des) and rot != 0:
                issues.append(("ERROR", "SCH-PL-05", f"IC '{des}' rotation={rot}° (must be 0° upright)"))
            for a in comp_attrs[cid]:
                k = a.get("key")
                vv = a.get("valueVisible")
                if k in ("Designator", "Name") and not vv:
                    issues.append(("WARN", "SCH-LB-01", f"Component '{des}' has '{k}' hidden"))
                if k in ("Device", "Footprint", "Manufacturer Part", "Supplier Part", "Value", "Symbol", "LCSC Part Name") and vv:
                    issues.append(("ERROR", "SCH-LB-02", f"Component '{des}' exposes redundant attribute '{k}' on canvas"))
            for p in sym.get("pins", {}).values():
                if c.get("partId") and p["partId"] and p["partId"] != c.get("partId"):
                    continue
                wx, wy = transform_point(p["x"], p["y"], cx, cy, rot, mir)
                part_pin_pts.add((round(wx, 1), round(wy, 1)))

        elif dt in (18, 19):
            sym_t = sym.get("title", "")
            net_name = amap.get("Net", {}).get("value") or amap.get("Name", {}).get("value") or sym_t
            if not in_any_box:
                issues.append(("ERROR", "SCH-BX-05", f"NetFlag/Port '{net_name}' at ({cx},{cy}) is outside all module boxes [SCH-AP-02]"))
            if net_name and not re.match(r"^[A-Z0-9_]+$", net_name):
                issues.append(("WARN", "SCH-LB-07", f"Net '{net_name}' is not UPPER_SNAKE_CASE"))
            if net_name == "PGND" and sym_t != "Ground-PGND":
                issues.append(("ERROR", "SCH-NF-04", f"Net 'PGND' uses wrong ground symbol '{sym_t}' instead of 'Ground-PGND' [SCH-AP-07]"))
            elif net_name == "AGND" and sym_t != "Ground-AGND":
                issues.append(("ERROR", "SCH-NF-04", f"Net 'AGND' uses wrong ground symbol '{sym_t}' instead of 'Ground-AGND' [SCH-AP-07]"))
            elif net_name == "GND" and sym_t != "Ground-GND":
                issues.append(("ERROR", "SCH-NF-04", f"Net 'GND' uses wrong ground symbol '{sym_t}' instead of 'Ground-GND' [SCH-AP-07]"))
            if sym_t.startswith("Netport-") and rot in (90, 270):
                issues.append(("WARN", "SCH-NF-07", f"NetPort '{net_name}' at ({cx},{cy}) rotated {rot}° vertically (risk of text collision) [SCH-AP-03]"))
            p_coords = [transform_point(p["x"], p["y"], cx, cy, rot, mir) for p in sym.get("pins", {}).values()]
            nf_items.append((net_name, sym_t, cx, cy, rot, p_coords))
            for (wx, wy) in p_coords:
                nf_pin_map[(round(wx, 1), round(wy, 1))].append(net_name)

    # Direct NetFlag-on-Pin check (SCH-NF-01)
    for net_name, sym_t, cx, cy, rot, p_coords in nf_items:
        for (wx, wy) in p_coords:
            if (round(wx, 1), round(wy, 1)) in part_pin_pts:
                issues.append(("ERROR", "SCH-NF-01", f"NetFlag/Port '{net_name}' ({sym_t}) at ({cx},{cy}) is placed directly on a component pin"))

    # 5. Check wires: orthogonal, grid-5, bare NETLABEL, color/width, cross-box
    non_ortho = 0
    zero_len = 0
    manual_green = 0
    pwr_uncolored = set()
    wire_oob = 0

    for wid, segs in wire_lines.items():
        for a in wire_attrs[wid]:
            if a.get("key") == "NET" and a.get("value"):
                issues.append(("WARN", "SCH-NF-02", f"Wire {wid} has bare NETLABEL '{a.get('value')}' (prefer NetPort/Power/Ground symbol)"))
        touched_nets = set()
        for s in segs:
            x1, y1, x2, y2 = s.get("startX", 0), s.get("startY", 0), s.get("endX", 0), s.get("endY", 0)
            dx, dy = x2 - x1, y2 - y1
            if abs(dx) < 1e-4 and abs(dy) < 1e-4:
                zero_len += 1
                continue
            if abs(dx) > 0.05 and abs(dy) > 0.05:
                non_ortho += 1
            for val in (x1, y1, x2, y2):
                if round(val % 5, 2) != 0:
                    bad_grid_pts.append((f"WIRE:{wid}", x1, y1))
                    break
            if boxes:
                b1 = [idx for idx, b in enumerate(boxes) if b[0] <= x1 <= b[1] and b[2] <= y1 <= b[3]]
                b2 = [idx for idx, b in enumerate(boxes) if b[0] <= x2 <= b[1] and b[2] <= y2 <= b[3]]
                if not (b1 and b2 and (set(b1) & set(b2))):
                    wire_oob += 1
            for (nx, ny), nlist in nf_pin_map.items():
                if point_on_seg(nx, ny, x1, y1, x2, y2):
                    touched_nets.update(nlist)
            col = (s.get("strokeColor") or "").upper()
            if col == "#008800":
                manual_green += 1

        if any(is_power_net(n) for n in touched_nets):
            for s in segs:
                col = (s.get("strokeColor") or "").upper()
                sw = s.get("strokeWidth") or 1
                if col != EXPECTED_PWR_WIRE_COLOR or sw != EXPECTED_PWR_WIRE_WIDTH:
                    pwr_uncolored.update(n for n in touched_nets if is_power_net(n))

    if non_ortho:
        issues.append(("ERROR", "SCH-WR-03", f"{non_ortho} non-orthogonal wire segment(s) found"))
    if zero_len:
        issues.append(("WARN", "SCH-WR-09", f"{zero_len} zero-length wire segment(s) found"))
    if bad_grid_pts:
        issues.append(("ERROR", "SCH-PL-01", f"{len(bad_grid_pts)} element/wire point(s) off 5-unit grid (e.g. {bad_grid_pts[:3]}) [SCH-AP-02]"))
    if wire_oob:
        issues.append(("ERROR", "SCH-BX-05", f"{wire_oob} wire segment(s) escape outside or cross module boxes [SCH-AP-02]"))
    if manual_green:
        issues.append(("WARN", "SCH-WR-02", f"{manual_green} wire segment(s) use manual green '#008800' instead of default null [SCH-AP-05]"))
    if pwr_uncolored:
        issues.append(("WARN", "SCH-WR-01", f"Power net(s) missing '#D90000' width=2 styling: {sorted(pwr_uncolored)} [SCH-AP-04]"))
    if part_count > 55:
        issues.append(("WARN", "SCH-SH-05", f"High sheet density: {part_count} parts (recommended <= 50 per A4 sheet)"))

    return sname, issues


def collect_files(target):
    if os.path.isfile(target) and target.endswith(".esch2"):
        return [target]
    return sorted(glob.glob(os.path.join(target, "**", "*.esch2"), recursive=True))


def main():
    if len(sys.argv) < 2:
        print("Usage: python check_sch_rules.py <project_dir_or_esch2_file>")
        sys.exit(2)

    files = collect_files(sys.argv[1])
    if not files:
        print(f"No .esch2 files found under: {sys.argv[1]}")
        sys.exit(2)

    total_err = 0
    total_warn = 0
    for fpath in files:
        sname, issues = check_sheet(fpath)
        errs = [x for x in issues if x[0] == "ERROR"]
        warns = [x for x in issues if x[0] == "WARN"]
        total_err += len(errs)
        total_warn += len(warns)
        status = "PASS" if not errs else "FAIL"
        print(f"[{status}] {sname}: {len(errs)} ERROR(s), {len(warns)} WARN(s)")
        for sev, rid, msg in issues:
            print(f"  {sev:5s} [{rid}] {msg}")

    print("-" * 60)
    print(f"SUMMARY: {len(files)} sheet(s) checked | {total_err} ERROR(s), {total_warn} WARN(s)")
    sys.exit(1 if total_err > 0 else 0)


if __name__ == "__main__":
    main()
