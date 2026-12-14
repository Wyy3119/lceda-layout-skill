# Case 2: 4 层平衡小车 AI 控制板（Buck + ESP32-S3 · 旧版，非最新版测试）

## 1. 输入说明

- 工程来源：真实 4 层板 `ProPrj_平衡小车AI控制板_2026-12-10.epro2`（嘉立创EDA专业版 `4.1.128`）
- 已实测板级事实（由 `tools/epru_reader.py` 与 `tools/route_score.py` 实测产出）：
  - 板框：**64.00 × 39.20 mm**（解析外接 `63.9999 × 39.2001 mm`）
  - 叠层：**4 层**（Top / Inner1 / Inner2 / Bottom；Inner1 与 Inner2 均 0 条信号线，严格满足 `RT-04` 双内电层不走信号规范）
  - 规模：**16,512 条记录 0 错误**；**114 个元件，83 个网络**
  - 走线：**1,171 段**，总长 **1,692.19 mm**，平均 1.45 mm/段（Top 615 段 / 822.08 mm，Bottom 556 段 / 870.06 mm）
    - 碎线段：**326 段（27.84%）短于 0.5 mm**（占总长 5.01%）
    - 角度与折点：检出 **22 段非 0/45/90° 斜线（1.88%）**（含 `USB_DN`、`I2C_SDA`、`VSYS` 等）、**25 处 90° 拐角**、**8 处真锐角回折**（含 `I2C_SCL`、`CAM_1V2`、`ESP_EN` 等）及 13 处三通节点
    - 回流地孔（L18）：168 个非地过孔中，44 个在 ≤1 mm 内有回流地孔（26.19%）
    - 基线走线代价总分：**357,542.19**
  - 过孔：**299 个**
  - 核心器件：主控 **ESP32-S3-WROOM-1-N16R8**；电源 **SY8089AAAC**（Buck）、**TP4056**（锂电充电）、**ME6211**（LDO）；音频 **ES8311 + NS4150B**；接口 **TYPE-C + USBLC6-2SC6**

## 2. 运行命令

```bash
python tools/epru_reader.py --input cases/case2_buck_mcu_4layer/input/ProPrj_平衡小车AI控制板_2026-12-10.epro2 --output cases/case2_buck_mcu_4layer/expected/board.json
python tools/route_score.py --board cases/case2_buck_mcu_4layer/expected/board.json --rules rules/lceda-rules.yaml --output cases/case2_buck_mcu_4layer/expected/audit.json
```

## 3. 验收指标

- P1 解析失败率为 0（16,512 条记录 0 错误），正确还原 4 层叠层与 64.00 × 39.20 mm 板框（已通过）
- P2 逐图元精准定位 22 段非 45° 斜线、326 段 `<0.5 mm` 碎线段、25 处 90° 拐角、8 处锐角回折及回流地孔距离（已通过）

## 4. 预期输出文件名

- `expected/audit.json`（已实测生成并归档）
- `expected/board.json`（可按上述命令从原始工程一键复现生成）
