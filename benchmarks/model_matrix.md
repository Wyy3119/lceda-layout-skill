# 多模型兼容性实测矩阵

> 说明：使用同一作品版本和同一组测试样例，在不同厂商模型上实测并记录可复现证据。

| 厂商 | 模型名+版本 | 宿主平台 | 案例 | 预期结果 | 运行命令 | 是否通过 |
|---|---|---|---|---|---|---|
| Google | Gemini 4 Neon（超高） | Google Antigravity | `case1_dual_foc_6layer` | 完成 6 层 `FOC_LL` 设计；原生解析 27,029 条记录 0 错误、Gerber 闸门 100% 通过、本机 `lceda-pro 4.1.128` 严格 DRC 通过（[`cli_case1_drc.json`](logs/cli_case1_drc.json)，6194 ms）；检出 725 碎线 / 1 长斜线 / 8 穿器件中心 | `python tools/cli_bridge.py --drc FOC_LL.eprj3 && python tools/epru_reader.py ... && python tools/route_score.py ...` | 已通过（含 CLI 实测日志） |
| Google | Gemini 3 / CLI 工具链 | 命令行 / Python 3 | `case2_buck_mcu_4layer` | 4 层平衡小车控制板（16,512 条记录 0 错误，Inner1/Inner2 0 走线）；检出 22 非 45° / 30 长斜线 / 16 穿器件中心 / 13 T 型节点（代价分 `366,842.19`）；本机 `lceda-pro 4.1.128` 6 块覆铜重建 + 严格 DRC 通过（[`cli_case2_drc.json`](logs/cli_case2_drc.json)，14979 ms） | `python tools/cli_bridge.py --drc 平衡小车AI控制板.eprj3 && python tools/epru_reader.py ... && python tools/route_score.py ...` | 已通过（含 CLI 实测日志） |
| <!-- TODO --> | 待补充第二家模型（如 Claude / GPT / DeepSeek / Qwen） | <!-- TODO --> | `case2_buck_mcu_4layer` / `case3_conflict_recovery` | 同案例复现（多厂商验证加分项） | 参见各案例 `README.md` | 待测 |

## 独立工程记录 · 2026-12-12

以下模型署名由项目维护者提供。本次记录仅反映 Board2 的重布线结果，未进行相同输入下的跨模型对照测试。

| 模型署名 | 宿主 | 工作范围 | 复现与证据 |
|---|---|---|---|
| GPT-6.3 Astra | Codex + 嘉立创 EDA 专业版 CLI | FOC_LL Board2 重布线 | [Case 4](../cases/case4_foc_board2/) · [29 区重建与严格 DRC](../cases/case4_foc_board2/expected/drc.json) |
