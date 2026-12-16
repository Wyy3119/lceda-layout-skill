"""PCB 2D 可视化交互式审板报告生成器（纯 Python 标准库，零外部依赖）。

支持两种用法：
1. 一键直出：输入 .epro2 / .epcb2 / .eprj3 / .zip，自动串联 epru_reader + route_score 并输出 HTML 体检报告。
2. 已有 JSON：输入 board.json + audit.json 直接渲染 2D PCB 违例定位图与 P0/P1/P2 三级整改清单。
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import epru_reader
import route_score


def _compute_bounds(board: Dict[str, Any]) -> Tuple[float, float, float, float]:
    outline = board.get("board_outline_mm")
    if outline and outline.get("width_mm", 0) > 0 and outline.get("height_mm", 0) > 0:
        return (
            float(outline["min_x_mm"]),
            float(outline["min_y_mm"]),
            float(outline["max_x_mm"]),
            float(outline["max_y_mm"]),
        )
    xs: List[float] = []
    ys: List[float] = []
    for ln in board.get("lines", []):
        xs.extend([float(ln["start_mm"][0]), float(ln["end_mm"][0])])
        ys.extend([float(ln["start_mm"][1]), float(ln["end_mm"][1])])
    for v in board.get("vias", []):
        xs.append(float(v["x_mm"]))
        ys.append(float(v["y_mm"]))
    for c in board.get("components", []):
        xs.append(float(c["x_mm"]))
        ys.append(float(c["y_mm"]))
    if not xs or not ys:
        return (0.0, 0.0, 100.0, 100.0)
    return (min(xs), min(ys), max(xs), max(ys))


def _collect_triage_items(board: Dict[str, Any], audit: Dict[str, Any]) -> List[Dict[str, Any]]:
    """把 audit.json 中各类违例汇总为带精确坐标的 P0/P1/P2 三级整改清单。"""
    vs = audit.get("violations_sample", {})
    comp_xy = {
        str(c.get("id", "")): (float(c["x_mm"]), float(c["y_mm"]))
        for c in board.get("components", [])
    }
    line_mid = {
        str(ln.get("id", "")): (
            round((float(ln["start_mm"][0]) + float(ln["end_mm"][0])) * 0.5, 3),
            round((float(ln["start_mm"][1]) + float(ln["end_mm"][1])) * 0.5, 3),
        )
        for ln in board.get("lines", [])
    }

    items: List[Dict[str, Any]] = []
    idx = 0

    for v in vs.get("via_in_pad", []):
        idx += 1
        items.append({
            "id": f"V{idx}",
            "severity": "P0",
            "rule": "DFM-01",
            "title": f"盘中孔 Via-in-Pad ({v.get('designator', '?')}.{v.get('pad_num', '?')})",
            "net": v.get("net", ""),
            "layer": v.get("layer", ""),
            "xy_mm": v.get("via_xy_mm"),
            "advice": f"孔径 {v.get('hole_mm')}mm 落入贴片焊盘 {v.get('pad_size_mm')}mm 内，非树脂塞孔易漏锡虚焊，建议移出焊盘外侧打孔。",
        })

    for v in vs.get("dangling_stubs", []):
        idx += 1
        items.append({
            "id": f"V{idx}",
            "severity": "P1",
            "rule": "RT-34",
            "title": "悬空死端线头 (Dangling Stub)",
            "net": v.get("net", ""),
            "layer": v.get("layer", ""),
            "xy_mm": v.get("xy_mm"),
            "advice": f"线段长度 {v.get('length_mm')}mm 末端未接焊盘/过孔/铺铜，高频下形成天线效应，建议清理死端线头。",
        })

    for v in vs.get("sw_pour_oversize", []):
        idx += 1
        items.append({
            "id": f"V{idx}",
            "severity": "P1",
            "rule": "PW-10",
            "title": f"DC-DC SW 铜皮超限 ({v.get('area_mm2')} mm²)",
            "net": v.get("net", ""),
            "layer": v.get("layer", ""),
            "xy_mm": None,
            "advice": f"SW 开关节点铺铜面积超过 {v.get('limit_mm2')} mm² 上限，易恶化辐射 EMI，建议收敛 SW 铜皮尺寸。",
        })

    for v in vs.get("parallel_redundant_traces", []):
        idx += 1
        items.append({
            "id": f"V{idx}",
            "severity": "P1",
            "rule": "RT-23",
            "title": "同网同层并行冗余走线",
            "net": v.get("net", ""),
            "layer": v.get("layer", ""),
            "xy_mm": v.get("xy_mm"),
            "advice": f"相邻间距 {v.get('perp_dist_mm')}mm、重叠 {v.get('overlap_mm')}mm，建议合并为单条规整走线或直接铺铜。",
        })

    for v in vs.get("component_passthroughs", []):
        idx += 1
        xy = comp_xy.get(str(v.get("component_id", ""))) or line_mid.get(str(v.get("line_id", "")))
        items.append({
            "id": f"V{idx}",
            "severity": "P2",
            "rule": "RT-33",
            "title": f"走线横穿器件中心 ({v.get('component', '?')})",
            "net": v.get("net", ""),
            "layer": v.get("layer", ""),
            "xy_mm": [round(xy[0], 3), round(xy[1], 3)] if xy else None,
            "advice": f"走线距器件中心仅 {v.get('center_dist_mm')}mm，建议从贴片器件外侧绕行以提升 DFM 工艺裕量。",
        })

    for v in vs.get("long_diagonal_segments", []):
        idx += 1
        xy = line_mid.get(str(v.get("id", "")))
        items.append({
            "id": f"V{idx}",
            "severity": "P2",
            "rule": "RT-11B",
            "title": f"长距离 45° 斜拉线 ({v.get('length_mm')} mm)",
            "net": v.get("net", ""),
            "layer": v.get("layer", ""),
            "xy_mm": [round(xy[0], 3), round(xy[1], 3)] if xy else None,
            "advice": "超过 3.0mm 的长斜线不利于规整布线与差分并行，建议改为横平竖直主干 + 短 45° 转角。",
        })

    for v in vs.get("return_vias_over_1mm", []):
        idx += 1
        items.append({
            "id": f"V{idx}",
            "severity": "P1",
            "rule": "L18",
            "title": f"换层回流地孔过远 ({v.get('nearest_gnd_via_mm')} mm)",
            "net": v.get("net", ""),
            "layer": "Via",
            "xy_mm": v.get("xy_mm"),
            "advice": "距最近 GND 过孔超过 1.0mm，高速/时钟信号换层建议就近补打回流地孔缩短回流路径。",
        })

    return items


def build_svg_markup(board: Dict[str, Any], triage_items: List[Dict[str, Any]]) -> str:
    min_x, min_y, max_x, max_y = _compute_bounds(board)
    bw = max(max_x - min_x, 1.0)
    bh = max(max_y - min_y, 1.0)
    pad = max(bw, bh) * 0.06
    vb_x = min_x - pad
    vb_w = bw + 2 * pad
    vb_h = bh + 2 * pad

    # 嘉立创 PCB 坐标系 Y 向上，SVG Y 向下：使用 ty(y) = max_y - y + min_y 翻转
    def ty(y: float) -> float:
        return round(max_y + min_y - y, 3)

    vb_y = min_y - pad

    parts: List[str] = [
        f'<svg id="pcbSvg" viewBox="{vb_x:.2f} {vb_y:.2f} {vb_w:.2f} {vb_h:.2f}" xmlns="http://www.w3.org/2000/svg">',
        f'<rect x="{min_x:.3f}" y="{ty(max_y):.3f}" width="{bw:.3f}" height="{bh:.3f}" fill="#0a1622" stroke="#eab308" stroke-width="{max(bw, bh)*0.004:.3f}" rx="0.8" />',
    ]

    # 铺铜（POUR）半透明轮廓
    parts.append('<g id="layer-pours" opacity="0.22">')
    for pr in board.get("pours", []):
        pts = pr.get("points_mm", [])
        if len(pts) >= 3:
            pts_str = " ".join(f"{p[0]:.2f},{ty(p[1]):.2f}" for p in pts)
            col = "#ef4444" if pr.get("layer_id") == 1 else "#38bdf8"
            parts.append(f'<polygon points="{pts_str}" fill="{col}" stroke="{col}" stroke-width="0.12" />')
    parts.append("</g>")

    # 走线按层分组
    layer_colors = {1: "#f87171", 2: "#38bdf8", 3: "#a78bfa", 4: "#fbbf24", 5: "#34d399", 6: "#f472b6"}
    for group_id, cond in [
        ("layer-inner", lambda lid: lid not in (1, 2)),
        ("layer-bottom", lambda lid: lid == 2),
        ("layer-top", lambda lid: lid == 1),
    ]:
        parts.append(f'<g id="{group_id}" stroke-linecap="round">')
        for ln in board.get("lines", []):
            lid = int(ln.get("layer_id", 1))
            if not cond(lid):
                continue
            col = layer_colors.get(lid, "#94a3b8")
            w = max(float(ln.get("width_mm", 0.2)), 0.14)
            x1, y1 = float(ln["start_mm"][0]), ty(float(ln["start_mm"][1]))
            x2, y2 = float(ln["end_mm"][0]), ty(float(ln["end_mm"][1]))
            parts.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{col}" stroke-width="{w:.2f}" opacity="0.82" />')
        parts.append("</g>")

    # 焊盘（SMD/THT）
    parts.append('<g id="layer-pads">')
    for pd in board.get("pads", []):
        px = float(pd["x_mm"])
        py = ty(float(pd["y_mm"]))
        pw = max(float(pd.get("width_mm", 0.4)), 0.15)
        ph = max(float(pd.get("height_mm", 0.4)), 0.15)
        ang = -float(pd.get("angle_deg", 0.0))
        col = "#fca5a5" if int(pd.get("layer_id", 1)) == 1 else "#7dd3fc"
        if pd.get("pad_type") == "THT":
            col = "#fde047"
        parts.append(
            f'<rect x="{px - pw/2:.2f}" y="{py - ph/2:.2f}" width="{pw:.2f}" height="{ph:.2f}" '
            f'fill="{col}" opacity="0.72" transform="rotate({ang:.1f} {px:.2f} {py:.2f})">'
            f'<title>{html.escape(str(pd.get("designator","")))}.{html.escape(str(pd.get("pad_num","")))} ({html.escape(str(pd.get("net","")))})</title></rect>'
        )
    parts.append("</g>")

    # 过孔
    parts.append('<g id="layer-vias">')
    for v in board.get("vias", []):
        vx = float(v["x_mm"])
        vy = ty(float(v["y_mm"]))
        r_out = max(float(v.get("diameter_mm", 0.6)) * 0.5, 0.22)
        r_in = max(float(v.get("hole_mm", 0.3)) * 0.5, 0.10)
        parts.append(f'<circle cx="{vx:.2f}" cy="{vy:.2f}" r="{r_out:.2f}" fill="#cbd5e1" opacity="0.75" />')
        parts.append(f'<circle cx="{vx:.2f}" cy="{vy:.2f}" r="{r_in:.2f}" fill="#0a1622" />')
    parts.append("</g>")

    # 违例高亮标记
    marker_r = max(bw, bh) * 0.016
    sev_color = {"P0": "#ef4444", "P1": "#f59e0b", "P2": "#38bdf8"}
    parts.append('<g id="layer-violations">')
    for item in triage_items:
        xy = item.get("xy_mm")
        if not xy:
            continue
        mx = float(xy[0])
        my = ty(float(xy[1]))
        col = sev_color.get(item["severity"], "#f59e0b")
        tip = f"[{item['severity']} {item['rule']}] {item['title']} | Net:{item['net']} | ({xy[0]}, {xy[1]})mm"
        parts.append(
            f'<g class="v-marker" data-vid="{item["id"]}">'
            f'<circle cx="{mx:.2f}" cy="{my:.2f}" r="{marker_r:.2f}" fill="{col}" fill-opacity="0.28" stroke="{col}" stroke-width="{marker_r*0.28:.2f}">'
            f'<title>{html.escape(tip)}</title></circle>'
            f'<circle cx="{mx:.2f}" cy="{my:.2f}" r="{marker_r*0.32:.2f}" fill="{col}" />'
            f'</g>'
        )
    parts.append("</g></svg>")
    return "\n".join(parts)


def render_html_report(board: Dict[str, Any], audit: Dict[str, Any], title: Optional[str] = None) -> str:
    m = audit.get("metrics", {})
    s = board.get("summary", {})
    o = board.get("board_outline_mm") or {}
    triage_items = _collect_triage_items(board, audit)
    svg_markup = build_svg_markup(board, triage_items)

    p0_cnt = sum(1 for x in triage_items if x["severity"] == "P0")
    p1_cnt = sum(1 for x in triage_items if x["severity"] == "P1")
    p2_cnt = sum(1 for x in triage_items if x["severity"] == "P2")

    rows_html: List[str] = []
    for item in triage_items:
        xy = item.get("xy_mm")
        xy_str = f"({xy[0]:.2f}, {xy[1]:.2f})" if xy else "--"
        rows_html.append(
            f'<tr class="sev-row" data-vid="{item["id"]}">'
            f'<td><span class="tag {item["severity"].lower()}">{item["severity"]}</span></td>'
            f'<td><code>{html.escape(item["rule"])}</code></td>'
            f'<td><strong>{html.escape(item["title"])}</strong><div class="advice">{html.escape(item["advice"])}</div></td>'
            f'<td><code>{html.escape(str(item["net"] or "-"))}</code></td>'
            f'<td>{html.escape(str(item["layer"] or "-"))}</td>'
            f'<td><code>{xy_str}</code></td>'
            f'</tr>'
        )
    if not rows_html:
        rows_html.append('<tr><td colspan="6" style="text-align:center;color:#34d399;padding:24px;">未检测到违例项，当前板卡通过全部机检判据！</td></tr>')

    page_title = title or f"PCB 自动化审板体检报告 - {board.get('source_file', 'Unknown')}"
    size_txt = f"{o.get('width_mm', '?')} × {o.get('height_mm', '?')} mm" if o else "未识别板框"

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{html.escape(page_title)}</title>
<style>
  :root {{ --bg:#0b1120; --panel:#111a2e; --border:#233252; --text:#e2e8f0; --muted:#94a3b8; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif; background:var(--bg); color:var(--text); }}
  header {{ padding:16px 24px; background:#0f172a; border-bottom:1px solid var(--border); display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; }}
  h1 {{ margin:0; font-size:19px; }}
  .sub {{ margin:3px 0 0; font-size:12.5px; color:var(--muted); }}
  .wrap {{ max-width:1540px; margin:0 auto; padding:16px 24px; display:flex; flex-direction:column; gap:16px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:10px; }}
  .kpi {{ background:var(--panel); border:1px solid var(--border); border-radius:10px; padding:12px 14px; }}
  .kpi span {{ display:block; font-size:12px; color:var(--muted); }}
  .kpi strong {{ font-size:21px; font-family:Consolas,monospace; }}
  .kpi.p0 strong {{ color:#f87171; }}
  .kpi.p1 strong {{ color:#fbbf24; }}
  .kpi.p2 strong {{ color:#38bdf8; }}
  .grid {{ display:grid; grid-template-columns:1.2fr 1fr; gap:16px; }}
  @media (max-width:1100px) {{ .grid {{ grid-template-columns:1fr; }} }}
  .panel {{ background:var(--panel); border:1px solid var(--border); border-radius:10px; padding:14px; }}
  .panel-head {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px; }}
  .panel-head h2 {{ margin:0; font-size:15px; }}
  .toggles {{ display:flex; flex-wrap:wrap; gap:8px; font-size:12px; color:var(--muted); }}
  .toggles label {{ cursor:pointer; display:flex; align-items:center; gap:4px; }}
  .svg-box {{ background:#060c16; border:1px solid #1e293b; border-radius:8px; height:520px; overflow:hidden; position:relative; cursor:grab; }}
  .svg-box svg {{ width:100%; height:100%; transform-origin:center center; transition:transform 0.06s linear; }}
  .v-marker.active circle:first-child {{ stroke:#ffffff; stroke-width:0.8; fill-opacity:0.75; }}
  .table-wrap {{ max-height:520px; overflow-y:auto; }}
  table {{ width:100%; border-collapse:collapse; font-size:12.5px; }}
  th, td {{ text-align:left; padding:8px; border-bottom:1px solid #1e293b; vertical-align:top; }}
  th {{ position:sticky; top:0; background:#142038; color:#cbd5e1; }}
  tr.sev-row {{ cursor:pointer; }}
  tr.sev-row:hover {{ background:#192744; }}
  .advice {{ color:var(--muted); font-size:11.5px; margin-top:3px; }}
  .tag {{ display:inline-block; padding:2px 7px; border-radius:4px; font-weight:700; font-size:11px; }}
  .tag.p0 {{ background:rgba(239,68,68,0.2); color:#f87171; }}
  .tag.p1 {{ background:rgba(245,158,11,0.2); color:#fbbf24; }}
  .tag.p2 {{ background:rgba(56,189,248,0.2); color:#38bdf8; }}
  .btn {{ background:#1e293b; color:#e2e8f0; border:1px solid var(--border); border-radius:6px; padding:4px 10px; font-size:12px; cursor:pointer; }}
  .btn:hover {{ background:#2c3e5e; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>🔍 {html.escape(page_title)}</h1>
    <p class="sub">板框尺寸：{html.escape(size_txt)} ｜ 器件：{s.get('component_count', 0)} ｜ 焊盘：{s.get('pad_count', 0)} ｜ 走线：{m.get('total_lines', 0)} ({m.get('total_length_mm', 0)} mm) ｜ 过孔：{s.get('via_count', 0)}</p>
  </div>
  <div style="font-size:12.5px;color:#94a3b8;">走线代价总分：<strong style="color:#f8fafc;font-size:16px;">{audit.get('cost_score', {}).get('total', 0)}</strong></div>
</header>
<div class="wrap">
  <div class="kpis">
    <div class="kpi p0"><span>P0 盘中孔 (DFM-01)</span><strong>{m.get('via_in_pad_count', 0)}</strong></div>
    <div class="kpi p1"><span>P1 悬空死端 (RT-34)</span><strong>{m.get('dangling_stub_count', 0)}</strong></div>
    <div class="kpi p1"><span>P1 SW铜皮超限 (PW-10)</span><strong>{m.get('sw_pour_oversize_count', 0)}</strong></div>
    <div class="kpi p1"><span>P1 并行冗余线 (RT-23)</span><strong>{m.get('parallel_redundant_count', 0)}</strong></div>
    <div class="kpi p1"><span>P1 回流孔 &le;1mm 占比</span><strong>{m.get('return_via_le_1mm_pct', 100)}%</strong></div>
    <div class="kpi p2"><span>P2 穿器件中心 (RT-33)</span><strong>{m.get('component_passthrough_count', 0)}</strong></div>
    <div class="kpi p2"><span>P2 长斜线 &gt;3mm (RT-11B)</span><strong>{m.get('long_diagonal_gt_3mm_count', 0)}</strong></div>
  </div>
  <div class="grid">
    <div class="panel">
      <div class="panel-head">
        <h2>🗺️ 2D PCB 违例定位图（滚轮缩放 / 拖拽平移）</h2>
        <div class="toggles">
          <label><input type="checkbox" checked data-target="layer-top" />顶层</label>
          <label><input type="checkbox" checked data-target="layer-bottom" />底层</label>
          <label><input type="checkbox" checked data-target="layer-inner" />内层</label>
          <label><input type="checkbox" checked data-target="layer-pads" />焊盘</label>
          <label><input type="checkbox" checked data-target="layer-vias" />过孔</label>
          <label><input type="checkbox" checked data-target="layer-pours" />铺铜</label>
          <label><input type="checkbox" checked data-target="layer-violations" />违例</label>
          <button class="btn" id="btnResetView">重置视图</button>
        </div>
      </div>
      <div class="svg-box" id="svgBox">{svg_markup}</div>
    </div>
    <div class="panel">
      <div class="panel-head">
        <h2>📋 P0 / P1 / P2 三级整改清单（点击行高亮定位）</h2>
        <span style="font-size:12px;color:#94a3b8;">P0: {p0_cnt} ｜ P1: {p1_cnt} ｜ P2: {p2_cnt}</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>级别</th><th>规则</th><th>问题与整改建议</th><th>网络</th><th>层</th><th>坐标(mm)</th></tr></thead>
          <tbody>{"".join(rows_html)}</tbody>
        </table>
      </div>
    </div>
  </div>
</div>
<script>
  const svg = document.getElementById('pcbSvg');
  const box = document.getElementById('svgBox');
  let scale = 1, tx = 0, ty = 0, dragging = false, sx = 0, sy = 0;
  function applyTransform() {{ svg.style.transform = `translate(${{tx}}px, ${{ty}}px) scale(${{scale}})`; }}
  box.addEventListener('wheel', (e) => {{
    e.preventDefault();
    const f = e.deltaY < 0 ? 1.18 : 0.85;
    scale = Math.min(12, Math.max(0.5, scale * f));
    applyTransform();
  }}, {{ passive: false }});
  box.addEventListener('mousedown', (e) => {{ dragging = true; sx = e.clientX - tx; sy = e.clientY - ty; }});
  window.addEventListener('mouseup', () => dragging = false);
  window.addEventListener('mousemove', (e) => {{ if (!dragging) return; tx = e.clientX - sx; ty = e.clientY - sy; applyTransform(); }});
  document.getElementById('btnResetView').addEventListener('click', () => {{ scale = 1; tx = 0; ty = 0; applyTransform(); }});
  document.querySelectorAll('.toggles input[data-target]').forEach((cb) => {{
    cb.addEventListener('change', () => {{
      const g = document.getElementById(cb.dataset.target);
      if (g) g.style.display = cb.checked ? '' : 'none';
    }});
  }});
  document.querySelectorAll('tr.sev-row').forEach((row) => {{
    row.addEventListener('click', () => {{
      document.querySelectorAll('.v-marker.active').forEach((m) => m.classList.remove('active'));
      const m = document.querySelector(`.v-marker[data-vid="${{row.dataset.vid}}"]`);
      if (m) m.classList.add('active');
    }});
  }});
</script>
</body>
</html>
"""


def generate_report_from_project(
    input_path: Path,
    rules_path: Path,
    output_html: Path,
    output_audit: Optional[Path] = None,
) -> Dict[str, Any]:
    board = epru_reader.parse_epru(input_path)
    rules = route_score.load_rules_yaml(rules_path)
    audit = route_score.evaluate_board(board, rules)
    html_text = render_html_report(board, audit)
    output_html.parent.mkdir(parents=True, exist_ok=True)
    output_html.write_text(html_text, encoding="utf-8")
    if output_audit is not None:
        output_audit.parent.mkdir(parents=True, exist_ok=True)
        output_audit.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"board": board, "audit": audit, "output_html": str(output_html)}


def main() -> None:
    default_rules = Path(__file__).resolve().parents[1] / "rules/lceda-rules.yaml"
    parser = argparse.ArgumentParser(description="生成嘉立创 EDA PCB 2D 可视化交互式审板 HTML 报告")
    parser.add_argument("--input", type=Path, help="直接输入工程包 (.zip / .eprj3 / .epro2 / .epcb2 / .epru)")
    parser.add_argument("--board", type=Path, help="已有 board.json 路径（与 --audit 配合使用）")
    parser.add_argument("--audit", type=Path, help="已有 audit.json 路径（与 --board 配合使用）")
    parser.add_argument("--rules", type=Path, default=default_rules, help="rules/lceda-rules.yaml 路径")
    parser.add_argument("--output", required=True, type=Path, help="输出 HTML 报告路径")
    parser.add_argument("--save-audit", type=Path, default=None, help="可选：同步保存 audit.json")
    args = parser.parse_args()

    if args.input:
        res = generate_report_from_project(args.input, args.rules, args.output, args.save_audit)
        m = res["audit"]["metrics"]
        print(
            f"[OK] 已生成 2D 审板报告: {args.output} | "
            f"via_in_pad={m['via_in_pad_count']} stubs={m['dangling_stub_count']} "
            f"sw_over={m['sw_pour_oversize_count']} parallel={m['parallel_redundant_count']}"
        )
    elif args.board and args.audit:
        board = json.loads(args.board.read_text(encoding="utf-8"))
        audit = json.loads(args.audit.read_text(encoding="utf-8"))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(render_html_report(board, audit), encoding="utf-8")
        print(f"[OK] 已渲染 2D 审板报告: {args.output}")
    else:
        parser.error("请提供 --input <工程文件>，或同时提供 --board 与 --audit。")


if __name__ == "__main__":
    main()
