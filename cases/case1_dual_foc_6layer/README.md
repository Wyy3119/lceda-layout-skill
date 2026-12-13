# Case 1: 6 层双路 FOC 电机驱动板（FOC_LL）

> 本页保留原板的设计署名与测试基线。2026-12-12 的独立重布线结果见 [Case 4 · FOC_LL Board2](../case4_foc_board2/)。

## 1. 输入说明

- 工程来源：真实已打样 6 层板 `FOC_LL`（由 **Gemini 4 Neon（超高）+ Google Antigravity** 辅助完成原板设计；本地文件夹工程入口为 `FOC_LL.eprj3`，PCB1 UUID 为 `1036942c1d144caf`）
- 已实测板级事实（由 `tools/epru_reader.py`、`tools/route_score.py` 与本机 `lceda-pro 4.1.128` 实测产出）：
  - 板框：**62.00 × 42.00 mm**（解析外接 `61.9999 × 41.9999 mm`），四角 R2 圆角
  - 叠层：**6 层**（Top / Inner1 / Inner2 / Inner3 / Inner4 / Bottom），总厚约 1.57 mm
  - 规模：**133 个元件，94 个走线/过孔网络**（定义网络 126 个）
  - 走线：**1,834 段**，总长 2,784.0 mm，平均 1.52 mm/段
    - 碎线段：**725 段（39.53%）短于 0.5 mm**
    - 角度与折点：非 0/45/90° 段 **0 处**；剥离 18 处三通节点后检出 **48 处 90° 拐角**、**12 处真锐角回折**
    - 基线走线代价总分：**653,984.5**
  - 过孔：**364 个**，全为 12 mil 钻孔 / 24 mil 外径（0.3048 / 0.61 mm）
  - 核心器件：主控 **STM32G474RBT6**；功率级 **2× DRV8313RHHR**；电流采样 **4× INA181A2IDBVR + 4× 1 mΩ 分流电阻**；通信 **TCAN3414DR（CAN）**、**USB-C（KH-TYPE-C-16P）**；电源输入 **XT30PW-M**
  - 差分与等长：差分对 4 组（DP1–DP4），其中仅 **DP2 = USB_DP / USB_DM** 为命名对；**等长组 0 个**
  - **本机原生 CLI 严格 DRC 实测**：`lceda-pro 4.1.128` 无界面打开 `FOC_LL.eprj3` → `eda.pcb_Drc.check(true, false, false)` 返回 `passed: true, detail: null`（耗时 6194 ms，证据见 `benchmarks/logs/cli_case1_drc.json`）——与上方检出的 725 段碎线段形成鲜明对比，直接印证「0 DRC ≠ 可量产完成」。

## 2. 运行命令

```bash
python tools/epru_reader.py --input cases/case1_dual_foc_6layer/input/ProPrj_FOC_LL_2026-12-09.epro2 --output cases/case1_dual_foc_6layer/expected/board.json
python tools/route_score.py --board cases/case1_dual_foc_6layer/expected/board.json --rules rules/lceda-rules.yaml --output cases/case1_dual_foc_6layer/expected/audit.json
python tools/gerber_gate.py --board cases/case1_dual_foc_6layer/expected/board.json --gerber cases/case1_dual_foc_6layer/input/Gerber_PCB1_2026-12-08.zip --output cases/case1_dual_foc_6layer/expected/gerber_gate_report.json
```

## 3. 验收指标

- P1 解析失败率为 0（27,029 条记录 0 错误），`RULE` 单位陷阱校准正确（已通过）
- P2 在原生严格 DRC=0 的实板上准确检出 725 段 `<0.5 mm` 碎线段、48 处 90° 拐角、12 处锐角回折与 18 处三通节点（已通过）
- P3/P4 本机 `lceda-pro 4.1.128` 无界面打开 `.eprj3` 并跑通原生严格 DRC（`passed: true`, 6194 ms，已通过）
- P4 Gerber 交付物一致性闸门：板框、364 个 0.3048 mm 过孔与 133 元件 100% 一致（已通过）

## 4. 预期输出文件名

- `expected/board.json`（已实测生成）
- `expected/audit.json`（已实测生成）
- `expected/gerber_gate_report.json`（已实测生成）
- `benchmarks/logs/cli_case1_drc.json`（本机 CLI 实测日志，已归档）
