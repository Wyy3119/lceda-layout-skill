"""自动化单元测试：覆盖独立原理图画图规范体检脚本 skills/lceda-sch-rules/scripts/check_sch_rules.py。"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "lceda-sch-rules" / "scripts"))

import check_sch_rules


def _rec(outer, inner):
    return f"{json.dumps(outer, ensure_ascii=False)}||{json.dumps(inner, ensure_ascii=False)}|"


def _build_minimal_esch2(
    *,
    include_a4=True,
    box_coords=(35, 540, 490, 785),
    box_color="#4A7EBB",
    title_offset=(12, -18),
    comp_mirror=False,
    ic_rot=0,
    expose_footprint=False,
    direct_netflag_on_pin=False,
    ground_sym_for_pgnd="Ground-PGND",
    netport_rot=0,
    pwr_wire_color="#D90000",
    pwr_wire_width=2,
    sig_wire_diagonal=False,
    sig_wire_green=False,
    off_grid_wire=False,
    cross_box_wire=False,
):
    lines = []
    # Symbols: A4 frame, 2-pin IC, Power-5V, Ground-PGND, Ground-GND, Netport-BI
    lines.append(_rec({"type": "DOCHEAD", "ticket": 1}, {"docType": "SYMBOL", "uuid": "sym_a4"}))
    lines.append(_rec({"type": "META", "ticket": 1, "id": "META"}, {"title": "Drawing-Symbol_A4", "docType": 20}))

    lines.append(_rec({"type": "DOCHEAD", "ticket": 1}, {"docType": "SYMBOL", "uuid": "sym_u1"}))
    lines.append(_rec({"type": "META", "ticket": 1, "id": "META"}, {"title": "DEMO_IC", "docType": 2}))
    lines.append(_rec({"type": "PIN", "ticket": 1, "id": "p1"}, {"partId": "", "x": -20, "y": 10}))
    lines.append(_rec({"type": "PIN", "ticket": 1, "id": "p2"}, {"partId": "", "x": -20, "y": -10}))
    lines.append(_rec({"type": "PIN", "ticket": 1, "id": "p3"}, {"partId": "", "x": 20, "y": 0}))

    for uid, title, dt in [
        ("sym_pwr", "Power-5V", 18),
        ("sym_pgnd", "Ground-PGND", 18),
        ("sym_gnd", "Ground-GND", 18),
        ("sym_port", "Netport-BI", 19),
    ]:
        lines.append(_rec({"type": "DOCHEAD", "ticket": 1}, {"docType": "SYMBOL", "uuid": uid}))
        lines.append(_rec({"type": "META", "ticket": 1, "id": "META"}, {"title": title, "docType": dt}))
        lines.append(_rec({"type": "PIN", "ticket": 1, "id": "p1"}, {"partId": "", "x": 0, "y": 0}))

    # SCH_PAGE
    lines.append(_rec({"type": "DOCHEAD", "ticket": 1}, {"docType": "SCH_PAGE", "uuid": "page1"}))
    lines.append(_rec({"type": "META", "ticket": 1, "id": "META"}, {"title": "1_PWR"}))

    if include_a4:
        lines.append(_rec({"type": "COMPONENT", "ticket": 1, "id": "c_a4"}, {"x": 0, "y": 0, "rotation": 0, "isMirror": False}))
        lines.append(_rec({"type": "ATTR", "ticket": 1, "id": "a_a4"}, {"parentId": "c_a4", "key": "Symbol", "value": "sym_a4"}))

    bx1, bx2, by1, by2 = box_coords
    lines.append(_rec(
        {"type": "RECT", "ticket": 1, "id": "r1"},
        {
            "dotX1": bx1, "dotX2": bx2, "dotY1": by2, "dotY2": by1,
            "strokeColor": box_color, "strokeStyle": "SHORT_DASH",
            "strokeWidth": 1, "fillColor": "none", "radiusX": 6, "radiusY": 6,
        },
    ))
    lines.append(_rec(
        {"type": "TEXT", "ticket": 1, "id": "t1"},
        {
            "x": bx1 + title_offset[0], "y": by2 + title_offset[1],
            "fontSize": 12, "fontWeight": True, "italic": False,
            "color": "#1F4E79", "align": "LEFT_BOTTOM", "value": "1. 演示模块 (DEMO)",
        },
    ))

    # IC U1 at (200, 620) -> pins at (180, 630), (180, 610), (220, 620)
    lines.append(_rec({"type": "COMPONENT", "ticket": 1, "id": "c_u1"}, {"x": 200, "y": 620, "rotation": ic_rot, "isMirror": comp_mirror}))
    lines.append(_rec({"type": "ATTR", "ticket": 1, "id": "a_u1_s"}, {"parentId": "c_u1", "key": "Symbol", "value": "sym_u1"}))
    lines.append(_rec({"type": "ATTR", "ticket": 1, "id": "a_u1_d"}, {"parentId": "c_u1", "key": "Designator", "value": "U1", "valueVisible": True}))
    lines.append(_rec({"type": "ATTR", "ticket": 1, "id": "a_u1_n"}, {"parentId": "c_u1", "key": "Name", "value": "DEMO_IC", "valueVisible": True}))
    lines.append(_rec({"type": "ATTR", "ticket": 1, "id": "a_u1_fp"}, {"parentId": "c_u1", "key": "Footprint", "value": "SOIC-8", "valueVisible": expose_footprint}))

    # Power 3V3 connected to pin 1 (180, 630) via wire to (165, 630) or directly on pin
    pwr_x = 180 if direct_netflag_on_pin else 165
    lines.append(_rec({"type": "COMPONENT", "ticket": 1, "id": "c_pwr"}, {"x": pwr_x, "y": 630, "rotation": 0, "isMirror": False}))
    lines.append(_rec({"type": "ATTR", "ticket": 1, "id": "a_pwr_s"}, {"parentId": "c_pwr", "key": "Symbol", "value": "sym_pwr"}))
    lines.append(_rec({"type": "ATTR", "ticket": 1, "id": "a_pwr_n"}, {"parentId": "c_pwr", "key": "Net", "value": "3V3"}))
    lines.append(_rec({"type": "WIRE", "ticket": 1, "id": "w_pwr"}, {"zIndex": 1}))
    lines.append(_rec({"type": "LINE", "ticket": 1, "id": "l_pwr"}, {
        "lineGroup": "w_pwr", "startX": 180, "startY": 630, "endX": 165, "endY": 630,
        "strokeColor": pwr_wire_color, "strokeWidth": pwr_wire_width,
    }))

    # Ground PGND connected to pin 2 (180, 610) via wire to (165, 610)
    gnd_sym_uid = "sym_pgnd" if ground_sym_for_pgnd == "Ground-PGND" else "sym_gnd"
    lines.append(_rec({"type": "COMPONENT", "ticket": 1, "id": "c_gnd"}, {"x": 165, "y": 610, "rotation": 0, "isMirror": False}))
    lines.append(_rec({"type": "ATTR", "ticket": 1, "id": "a_gnd_s"}, {"parentId": "c_gnd", "key": "Symbol", "value": gnd_sym_uid}))
    lines.append(_rec({"type": "ATTR", "ticket": 1, "id": "a_gnd_n"}, {"parentId": "c_gnd", "key": "Net", "value": "PGND"}))
    lines.append(_rec({"type": "WIRE", "ticket": 1, "id": "w_gnd"}, {"zIndex": 2}))
    lines.append(_rec({"type": "LINE", "ticket": 1, "id": "l_gnd"}, {
        "lineGroup": "w_gnd", "startX": 180, "startY": 610, "endX": 165, "endY": 610,
        "strokeColor": None, "strokeWidth": None,
    }))

    # Signal NetPort connected to pin 3 (220, 620)
    sig_end_x = 560 if cross_box_wire else (236 if off_grid_wire else 235)
    sig_end_y = 635 if sig_wire_diagonal else 620
    port_x = 235 if not cross_box_wire else 560
    lines.append(_rec({"type": "COMPONENT", "ticket": 1, "id": "c_port"}, {"x": port_x, "y": 620, "rotation": netport_rot, "isMirror": False}))
    lines.append(_rec({"type": "ATTR", "ticket": 1, "id": "a_port_s"}, {"parentId": "c_port", "key": "Symbol", "value": "sym_port"}))
    lines.append(_rec({"type": "ATTR", "ticket": 1, "id": "a_port_n"}, {"parentId": "c_port", "key": "Net", "value": "SIG_OUT"}))
    lines.append(_rec({"type": "WIRE", "ticket": 1, "id": "w_sig"}, {"zIndex": 3}))
    lines.append(_rec({"type": "LINE", "ticket": 1, "id": "l_sig"}, {
        "lineGroup": "w_sig", "startX": 220, "startY": 620, "endX": sig_end_x, "endY": sig_end_y,
        "strokeColor": "#008800" if sig_wire_green else None, "strokeWidth": 1 if sig_wire_green else None,
    }))

    return "\n".join(lines) + "\n"


class TestSchRulesChecker(unittest.TestCase):
    def _run_fixture(self, filename="1_PWR.esch2", **kwargs):
        content = _build_minimal_esch2(**kwargs)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / filename
            p.write_text(content, encoding="utf-8")
            _, issues = check_sch_rules.check_sheet(str(p))
            return issues

    def test_compliant_sheet_zero_issues(self):
        issues = self._run_fixture()
        self.assertEqual(issues, [])

    def test_detects_title_block_overlap_and_missing_a4(self):
        issues = self._run_fixture(include_a4=False, box_coords=(35, 540, 80, 475))
        rids = {rid for _, rid, _ in issues}
        self.assertIn("SCH-SH-01", rids)
        self.assertIn("SCH-SH-03", rids)

    def test_detects_direct_netflag_on_pin_and_wrong_ground_symbol(self):
        issues = self._run_fixture(direct_netflag_on_pin=True, ground_sym_for_pgnd="Ground-GND")
        rids = {rid for _, rid, _ in issues}
        self.assertIn("SCH-NF-01", rids)
        self.assertIn("SCH-NF-04", rids)

    def test_detects_mirror_ic_rot_and_redundant_visible_attr(self):
        issues = self._run_fixture(comp_mirror=True, ic_rot=90, expose_footprint=True)
        rids = {rid for _, rid, _ in issues}
        self.assertIn("SCH-PL-04", rids)
        self.assertIn("SCH-PL-05", rids)
        self.assertIn("SCH-LB-02", rids)

    def test_detects_wire_rules_and_box_escape(self):
        issues = self._run_fixture(
            pwr_wire_color=None,
            pwr_wire_width=1,
            sig_wire_diagonal=True,
            sig_wire_green=True,
            off_grid_wire=True,
            netport_rot=90,
        )
        rids = {rid for _, rid, _ in issues}
        self.assertIn("SCH-WR-01", rids)
        self.assertIn("SCH-WR-02", rids)
        self.assertIn("SCH-WR-03", rids)
        self.assertIn("SCH-PL-01", rids)
        self.assertIn("SCH-NF-07", rids)

        issues_oob = self._run_fixture(cross_box_wire=True)
        rids_oob = {rid for _, rid, _ in issues_oob}
        self.assertIn("SCH-BX-05", rids_oob)


if __name__ == "__main__":
    unittest.main()
