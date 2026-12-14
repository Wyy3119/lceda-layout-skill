# Case 4 · FOC_LL Board2 六层双路电机驱动板

2026-12-12　·　62 × 42 mm　·　6 层　·　133 个元件

按项目维护者署名，**Board2 的布局调整、重布线、覆铜及复核由 GPT-6.3 Astra 完成**。原板由 Gemini 4 Neon（超高）与 Google Antigravity 辅助设计，原板数据见 [Case 1](../case1_dual_foc_6layer/)。本次只发布 Board2 的独立副本，未包含原工程 Board1。

[下载可编辑工程](input/FOC_LL_Board2.zip) · [Gerber 核对包](input/gerber.zip) · [严格 DRC](expected/drc.json) · [Gerber 一致性报告](expected/gerber_gate_report.json)

| 顶层 · 双路驱动 | 底层 · 主控 |
|:---:|:---:|
| [![顶层走线](images/top.png)](images/top.png) | [![底层走线](images/bottom.png)](images/bottom.png) |

两图均采用顶视坐标，底层未镜像。预览简化了封装与位号。

## 重布线前后

对照 Board2 自身清理前后的几何评分。保留板框与锁定接口，调整降压区和时钟区，重走 USB、CAN 及部分回流路径，恢复四角 Ø3.2 mm 非金属化安装孔与六层禁铜区。孔距为 54.8 × 34.8 mm，[钻孔核对记录](expected/mounting-holes.json)列出坐标。

| 指标 | [重布线前](expected/before.json) | [本次发布版](expected/audit.json) |
|---|---:|---:|
| 走线段数 | 1,834 | 1,352 |
| 总线长（mm） | 2,784.50 | 2,551.22 |
| 小于 0.5 mm 的碎线段 | 725 | 0 |
| 大于 3 mm 的斜段 | 1 | 0 |
| 穿过器件中心 | 8 | 0 |
| 直角 / 锐角折返 / T 型分叉 | 48 / 12 / 18 | 0 / 0 / 0 |
| 布线代价分（越低越好） | 656,534.50 | 341,001.22 |

![LED0 和 LED1 的 Gerber 丝印与开窗对比](images/led.png)

LED0 与 R1A 移位后，局部 8 个焊盘开窗均无丝印覆盖。MCU 页同步修正 LED2 极性，1 脚接 GND，2 脚经 R14 接 LED_1。

## 打样前复核

- [93 个回流距离超限点](expected/return-via-review.csv)仍需评估。213 个非地过孔中，120 个距地孔不超过 1 mm，最远点约 3.52 mm。
- [27 处孔壁与焊盘相交](expected/via-in-pad-review.csv)，其中 18 处在驱动器裸露散热焊盘。请按板厂填孔、电镀和焊接工艺复核。严格 DRC 通过不表示上述工艺项已经满足。
- 本版未提供样机电流、温升、阻抗及 EMC 测试。原板打样经历不适用于本次重布线版。

## 复现实测

发布副本仅含 Board2，图框板名与原理图名已对齐独立工程。PCB 文件已清除历史删除标记，避免按文件直接统计时重复计入失效图元。 工程包已替换本机账户标识，保留可编辑的 5 页原理图和 PCB。解压后用嘉立创 EDA 专业版打开 `FOC_LL_Board2/FOC_LL_Board2.eprj3`。Gerber 包供核查，未作为量产文件放行。

在仓库根目录执行下列命令。最后一条需安装嘉立创 EDA 专业版。如工具找不到可执行文件，可在 `--drc` 前通过 `--cli` 指定 lceda-pro 的完整路径。

```sh
python -m zipfile -e cases/case4_foc_board2/input/FOC_LL_Board2.zip work/case4_foc_board2
python tools/epru_reader.py --input work/case4_foc_board2/FOC_LL_Board2/pcb/PCB2.epcb2 --output work/case4_foc_board2/board.json
python tools/route_score.py --board work/case4_foc_board2/board.json --rules rules/lceda-rules.yaml --output work/case4_foc_board2/audit.json
python tools/gerber_gate.py --board work/case4_foc_board2/board.json --gerber cases/case4_foc_board2/input/gerber.zip --output work/case4_foc_board2/gate.json
python -c "from pathlib import Path; import subprocess, sys; subprocess.run([sys.executable, 'tools/cli_bridge.py', '--drc', str(Path('work/case4_foc_board2/FOC_LL_Board2/FOC_LL_Board2.eprj3').resolve()), '--wait-ms', '12000', '--output', 'work/case4_foc_board2/drc.json'], check=True)"
```

本次使用 Skill v0.5.4 与嘉立创 EDA 专业版 4.1.128。发布副本重新打开后返回 `repourOk=29`、`repourErr=null`、`passed=true`、`detail=null`，耗时 22,012 ms。公开摘要省略会话与项目标识。[校验值](SHA256SUMS)覆盖工程包、Gerber 与验收文件。
