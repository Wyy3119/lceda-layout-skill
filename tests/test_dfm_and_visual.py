"""二次开发新增功能单元测试：覆盖 .epcb2 解析、DFM-01/RT-34/PW-10/RT-23 与 2D 可视化报告。"""

import csv
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import auto_cleaner
import epru_reader
import gerber_gate
import route_score
import visual_report


class TestExtendedDfmAndVisualReport(unittest.TestCase):
    def test_epcb2_real_board_via_in_pad_exact_match_ground_truth(self):
        """在真实 6 层 FOC 板 FOC_LL_Board2.zip 上验证 .epcb2 解析与 DFM-01 盘中孔 100% 精确召回。"""
        zip_path = ROOT / "cases/case4_foc_board2/input/FOC_LL_Board2.zip"
        gt_csv = ROOT / "cases/case4_foc_board2/expected/via-in-pad-review.csv"
        board = epru_reader.parse_epru(zip_path)
        self.assertEqual(board["parse_stats"]["parse_errors"], 0)
        self.assertEqual(board["summary"]["component_count"], 133)
        self.assertEqual(board["summary"]["pad_count"], 491)
        self.assertGreater(board["summary"]["pour_count"], 0)
        self.assertGreater(board["summary"]["region_count"], 0)

        rules = route_score.load_rules_yaml(ROOT / "rules/lceda-rules.yaml")
        audit = route_score.evaluate_board(board, rules)
        m = audit["metrics"]

        gt_rows = list(csv.DictReader(gt_csv.read_text(encoding="utf-8-sig").splitlines()))
        gt_set = {(r["位号"], r["焊盘号"], r["过孔 ID"]) for r in gt_rows}
        det_set = {
            (v["designator"], v["pad_num"], v["via_id"])
            for v in audit["violations_sample"]["via_in_pad"]
        }
        self.assertEqual(m["via_in_pad_count"], len(gt_set))
        self.assertEqual(det_set, gt_set)

    def test_synthetic_dfm01_rt34_pw10_rt23_rules(self):
        """构造包含 4 类典型缺陷的合成板，验证 DFM-01 / RT-34 / PW-10 / RT-23 全部精确触发。"""
        rules = route_score.load_rules_yaml(ROOT / "rules/lceda-rules.yaml")
        synthetic_board = {
            "source_file": "synthetic_dfm.epcb2",
            "board_outline_mm": {"min_x_mm": 0.0, "min_y_mm": 0.0, "max_x_mm": 50.0, "max_y_mm": 40.0, "width_mm": 50.0, "height_mm": 40.0},
            "layers": [{"layer_id": 1, "layer_name": "TopLayer"}],
            "components": [],
            "pads": [
                {"component_id": "u1", "designator": "U1", "pad_num": "1", "net": "NET_A", "layer_id": 1, "pad_type": "SMD", "x_mm": 10.0, "y_mm": 10.0, "width_mm": 1.0, "height_mm": 1.0, "hole_mm": 0.0, "angle_deg": 0.0},
                {"component_id": "u1", "designator": "U1", "pad_num": "2", "net": "NET_A", "layer_id": 1, "pad_type": "SMD", "x_mm": 20.0, "y_mm": 10.0, "width_mm": 1.0, "height_mm": 1.0, "hole_mm": 0.0, "angle_deg": 0.0},
            ],
            "vias": [
                # 落在 U1.1 焊盘中心 (10,10) 的盘中孔 -> 触发 DFM-01
                {"id": "v1", "net": "NET_A", "x_mm": 10.0, "y_mm": 10.0, "hole_mm": 0.3, "diameter_mm": 0.6},
            ],
            "lines": [
                # 从 U1.2 (20,10) 引出到 (25,10) 悬空未连接任何焊盘/过孔 -> 触发 RT-34
                {"id": "l_stub", "net": "NET_A", "layer_id": 1, "start_mm": [20.0, 10.0], "end_mm": [25.0, 10.0], "width_mm": 0.25, "length_mm": 5.0, "angle_deg": 0.0},
                # 同网同层间距 0.3mm (< 2*0.25mm) 重叠 4mm 的并行冗余双线 -> 触发 RT-23
                {"id": "l_par1", "net": "NET_B", "layer_id": 1, "start_mm": [5.0, 30.0], "end_mm": [15.0, 30.0], "width_mm": 0.25, "length_mm": 10.0, "angle_deg": 0.0},
                {"id": "l_par2", "net": "NET_B", "layer_id": 1, "start_mm": [7.0, 30.3], "end_mm": [13.0, 30.3], "width_mm": 0.25, "length_mm": 6.0, "angle_deg": 0.0},
            ],
            "pours": [
                # SW 开关节点铺铜 12x10 = 120 mm² > 100 mm² -> 触发 PW-10
                {"id": "pr_sw", "name": "BUCK_SW_POUR", "net": "BUCK_SW", "layer_id": 1, "area_mm2": 120.0, "points_mm": [[0, 0], [12, 0], [12, 10], [0, 10]]},
            ],
        }
        audit = route_score.evaluate_board(synthetic_board, rules)
        m = audit["metrics"]
        self.assertEqual(m["via_in_pad_count"], 1)
        self.assertGreaterEqual(m["dangling_stub_count"], 1)
        self.assertEqual(m["sw_pour_oversize_count"], 1)
        self.assertEqual(m["parallel_redundant_count"], 1)

    def test_visual_html_report_generation_end_to_end(self):
        """验证 visual_report.py 一键从真实工程包输出交互式 2D SVG/HTML 审板报告。"""
        zip_path = ROOT / "cases/case4_foc_board2/input/FOC_LL_Board2.zip"
        rules_path = ROOT / "rules/lceda-rules.yaml"
        with tempfile.TemporaryDirectory() as td:
            out_html = Path(td) / "report.html"
            res = visual_report.generate_report_from_project(zip_path, rules_path, out_html)
            self.assertTrue(out_html.exists())
            content = out_html.read_text(encoding="utf-8")
            self.assertIn("<svg id=\"pcbSvg\"", content)
            self.assertIn("DFM-01", content)
            self.assertEqual(res["audit"]["metrics"]["via_in_pad_count"], 27)

    def test_gerber_gate_ignores_standalone_mounting_pads(self):
        """验证 gerber_gate.py 修复：独立安装孔焊盘 PAD1..PAD4 不再导致器件数误报失败。"""
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            board_json = td_p / "board.json"
            board_json.write_text(json.dumps({
                "source_file": "demo.epro2",
                "board_outline_mm": {"width_mm": 50.0, "height_mm": 40.0},
                "summary": {"via_count": 1, "component_count": 2},
                "components": [{"designator": "U1"}, {"designator": "R1"}],
            }), encoding="utf-8")

            gerber_zip = td_p / "gerber.zip"
            with zipfile.ZipFile(gerber_zip, "w") as zf:
                zf.writestr("Gerber_BoardOutlineLayer.GKO", "%FSLAX45Y45*%\n%MOMM*%\nX0Y0D02*\nX5000000Y4000000D01*\n")
                zf.writestr("Drill_PTH_Through_Via.DRL", "M48\nMETRIC\nT1C0.3048\n%\nT1\nX10Y10\n")
                zf.writestr("Gerber_TopLayer.GTL", "G04 top*\n")
                zf.writestr("FlyingProbeTesting.json", json.dumps({
                    "components": {
                        "fields": ["COMPONENT_NO", "COMPONENT_NAME"],
                        "rows": [[1, "U1"], [2, "R1"], [3, "PAD1"], [4, "PAD2"]],
                    }
                }))

            res = gerber_gate.verify_gerber_consistency(board_json, gerber_zip)
            self.assertTrue(res["passed"])
            self.assertEqual(res["checks"]["components"]["missing_in_gerber"], [])
            self.assertEqual(res["checks"]["components"]["ignored_standalone_pads"], ["PAD1", "PAD2"])

    def test_auto_cleaner_removes_stub_and_duplicate_without_breaking_connectivity(self):
        """验证 auto_cleaner.py 可安全清理悬空微短线头与重叠冗余线，且不误删正常走线。"""
        board = {
            "pads": [
                {"designator": "U1", "pad_num": "1", "net": "SIG", "layer_id": 1, "pad_type": "SMD", "x_mm": 0.0, "y_mm": 0.0, "width_mm": 1.0, "height_mm": 1.0, "angle_deg": 0.0},
                {"designator": "U2", "pad_num": "1", "net": "SIG", "layer_id": 1, "pad_type": "SMD", "x_mm": 10.0, "y_mm": 0.0, "width_mm": 1.0, "height_mm": 1.0, "angle_deg": 0.0},
            ],
            "vias": [],
            "pours": [],
        }
        # 单位 mil: 5mm = 196.85 mil, 10mm = 393.70 mil
        line_records = [
            {"id": "l_main1", "body": {"netName": "SIG", "layerId": 1, "width": 10.0, "startX": 0.0, "startY": 0.0, "endX": 196.85, "endY": 0.0}},
            {"id": "l_main2", "body": {"netName": "SIG", "layerId": 1, "width": 10.0, "startX": 196.85, "startY": 0.0, "endX": 393.7, "endY": 0.0}},
            # 从中间节点 (5mm, 0) 向外伸出 0.2mm (7.87 mil) 的悬空微短死端（远离两端焊盘）
            {"id": "l_stub", "body": {"netName": "SIG", "layerId": 1, "width": 10.0, "startX": 196.85, "startY": 0.0, "endX": 196.85, "endY": 7.87}},
            # 物理重叠在主干上的短冗余双线（perp=1 mil < 0.75*10）
            {"id": "l_dup", "body": {"netName": "SIG", "layerId": 1, "width": 10.0, "startX": 50.0, "startY": 1.0, "endX": 150.0, "endY": 1.0}},
        ]
        deleted, _, stats = auto_cleaner._clean_pcb_line_records(line_records, board)
        self.assertIn("l_stub", deleted)
        self.assertIn("l_dup", deleted)
        self.assertNotIn("l_main1", deleted)
        self.assertEqual(stats["stubs_removed"], 1)
        self.assertEqual(stats["collinear_merged"], 1)
        self.assertEqual(stats["parallel_removed"], 1)

    def test_epru_reader_rect_outline_and_layer_header_id(self):
        """验证 POLY ['R', x, y, w, h, rot, r] 矩形板框与 header=['LAYER', id] 兼容解析。"""
        bbox = epru_reader._extract_poly_bbox_mm(["R", 10, -35, 3070.8661, 2027.5591, 0, 137.7953])
        self.assertIsNotNone(bbox)
        self.assertAlmostEqual(bbox["width_mm"], 78.0, places=2)
        self.assertAlmostEqual(bbox["height_mm"], 51.5, places=2)
        self.assertAlmostEqual(bbox["max_y_mm"], -0.889, places=3)
        self.assertAlmostEqual(bbox["min_y_mm"], -52.389, places=3)


if __name__ == "__main__":
    unittest.main()
