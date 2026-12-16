# 立创 EDA 工程级绘板 Skill（LCEDA Layout Skill）

> **✨ 本 Fork 分支二次开发增强（已向上游提交 [PR #34](https://github.com/staystrongluo-eng/lceda-layout-skill/pull/34)）**
> - 详细二次开发说明、技术取舍与复现命令见 👉 **[`SECONDARY_DEV.md`](SECONDARY_DEV.md)**
> - 核心增量：扩展新版 `.epcb2` 焊盘/铺铜/禁布区解析 → 补齐 `DFM-01`（6 层 FOC 板 **27/27 100% 精确召回**）/`RT-34`/`PW-10`/`RT-23` 4 项 `TODO` 规则 → 原创 2D SVG/HTML 审板报告（`tools/visual_report.py`）与安全走线清理器（`tools/auto_cleaner.py`）→ 修复 `gerber_gate.py` 独立焊盘误报、`POLY "R"` 矩形板框与 `LAYER` 层号 3 处兼容性 Bug（**25/25 单元测试通过**）。
> - 原项目归属与致谢：上游仓库为 [staystrongluo-eng/lceda-layout-skill](https://github.com/staystrongluo-eng/lceda-layout-skill)。

[![Unit Tests](https://github.com/staystrongluo-eng/lceda-layout-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/staystrongluo-eng/lceda-layout-skill/actions/workflows/ci.yml)

> #嘉立创EDA AI生态热身赛

## 一句话定位

本仓库是一个面向嘉立创EDA专业版的 **AI 硬件设计规范 Skill**，并已接入**立创EDA官方 `lceda-pro` CLI**：把资深工程师的布板 SOP（器件手册前置提取、4/6 层板叠层与分地铺铜范式、四阶段布局布线闭环、反例拦截与 DRC 2 次熔断）编译为 AI 可执行的工程约束、官方 CLI 自动化闭环与原生工程质检工具，解决 AI 画板“只求消飞线、无法直接量产”的问题。

## Skill 核心位置与一键添加

### 1. Skill 文件在哪里（一眼直达）

本 Skill 采用 **“精简主入口 + 按需加载模块”** 的渐进式结构：日常画板时，AI 默认只加载约 60 行的 [`SKILL.md`](SKILL.md) 核心门禁与全局红线（相比单文件版节省约 **65%+ 常驻 Token**）；仅在遇到对应硬件场景（如叠层铺铜、反激/LLC/PFC 电源板、电机驱动/BMS、高速数字、射频无线、高精度模拟音频或工业车载抗扰）时，按 `SKILL.md` §0 路由表自动按需读取 `references/` 下的对应专项规范，兼顾省 Token 与全品类工程零遗漏。

| 文件 / 目录 | 角色 | 涵盖内容与触发时机 |
|---|---|---|
| **[`SKILL.md`](SKILL.md)** | **Skill 主入口（常驻加载）** | 含 YAML Frontmatter、§0 分阶段暂停纪律与回执模板、Phase 0–4 强门禁（含网表封装防呆）、7 条全局布线红线、独立审板模式（Review Mode）及按需路由表 |
| **[`references/stackup_power.md`](references/stackup_power.md)** | **按需模块：叠层与基础电源** | 4/6 层叠层分配、AGND/PGND/GND 单点接地、DC-DC 必铺铜、1 oz 线宽与阵列过孔量化基线 |
| **[`references/power_topologies.md`](references/power_topologies.md)** | **按需模块：电源板多拓扑规范** | 反激（RCD/Y 电容/辅助绕组）、LLC（谐振腔/SR 开尔文检测）、PFC/SiC/GaN 并联对称、AC-DC 安规隔离与 EMI 单向流 |
| **[`references/motor_bms.md`](references/motor_bms.md)** | **按需模块：电机驱动与 BMS** | 三相半桥对称、高频母线吸收、驱动与相线隔离、开尔文相电流采样、BMS 电芯均衡热隔离与背靠背 MOS 均流 |
| **[`references/high_speed_digital.md`](references/high_speed_digital.md)** | **按需模块：高速数字与显控板** | DDR/MIPI/HDMI/千兆网/USB3 阻抗匹配、禁跨参考层分割、3W 蛇形等长绕线、AC 耦合电容挖空与低 Stub |
| **[`references/rf_wireless.md`](references/rf_wireless.md)** | **按需模块：射频与无线通信板** | Wi-Fi/BLE/LoRa/4G/5G/GPS 50 Ω 共面波导与地孔围栏、π 型匹配与天线全层净空、屏蔽罩接地、PA 突发大电流储能 |
| **[`references/analog_sensor_audio.md`](references/analog_sensor_audio.md)** | **按需模块：高精度模拟与音频** | 24-bit ADC/传感器模数分区与单点汇地、保护环、防热电动势对称、独立 VREF、I2S 时钟包地与 D 类功放滤波 |
| **[`references/industrial_auto.md`](references/industrial_auto.md)** | **按需模块：工业总线与车载抗扰** | RS485/CAN-FD/PoE/车载抛负载 GDT→退耦→TVS 三级防护、隔离器全层净空、PE 机壳地单点泄放与 120 Ω 差分 |
| **[`references/ei_dfm_mech.md`](references/ei_dfm_mech.md)** | **按需模块：常规电气/DFM/结构** | 开尔文采样、TVS/ESD 串联顺序、天线与电感净空、Via→Cap→Pin、DFM/DFA、嘉立创经济工艺防加价、板边/热隔离/DFT 与 4 类高频模块速查 |
| **[`references/cli_workflow.md`](references/cli_workflow.md)** | **按需模块：质检与 CLI 闭环** | P1–P4 原生质检流水线、`lceda-pro` 官方 CLI 调用命令与 5 项实测避坑指南 |
| **[`skills/lceda-sch-rules/SKILL.md`](skills/lceda-sch-rules/SKILL.md)** | **独立 Skill：原理图画图规范** | 嘉立创EDA专业版 A4 分页分区框、编号标题、栅格节距、电源红粗线与正交走线、0 贴脚符号化端口与分域地、属性精简与 `.esch2` 自动体检脚本（`SCH-*` 独立编号，与 PCB 规则零冲突） |
| **[`rules/LCEDA-RULES.md`](rules/LCEDA-RULES.md)** | **完整人工规范原文** | 资深硬件工程师全量布板规范与案例细节 |
| **[`rules/lceda-rules.yaml`](rules/lceda-rules.yaml)** | **机器可读判据（19 条）** | 供 `route_score.py` 读取的自动化评分阈值与规则清单 |
| **[`tools/`](tools/)** | **原生工具链与 CLI 桥接** | `epru_reader.py` / `route_score.py` / `cli_bridge.py` / `drc_triage.py` / `gerber_gate.py` / `extract_layout.py` |

### 2. 一键添加本 Skill（任选一种）

**方式 A：`npx skills` 跨宿主一键安装（推荐，支持 Claude Code / Codex / Cursor / Windsurf / Trae）**

```bash
npx skills add staystrongluo-eng/lceda-layout-skill
# 如仅需单独安装原理图画图规范 Skill：
npx skills add staystrongluo-eng/lceda-layout-skill --skill lceda-sch-rules
```

**方式 B：Windows PowerShell 一键安装脚本（免 Node，默认装入 Claude Code，已安装则自动 `git pull` 更新）**

```powershell
irm https://raw.githubusercontent.com/staystrongluo-eng/lceda-layout-skill/main/scripts/install.ps1 | iex
```

> 如需安装到 Codex（`~/.codex/skills`）或当前项目（`.agents/skills`），可先设置 `$env:LCEDA_SKILL_TARGET="codex"` 或 `"local"` 再执行上面命令。

**方式 C：macOS / Linux 一键安装脚本**

```bash
curl -fsSL https://raw.githubusercontent.com/staystrongluo-eng/lceda-layout-skill/main/scripts/install.sh | bash
```

> 如需安装到 Codex 或当前项目，可改为 `LCEDA_SKILL_TARGET=codex curl -fsSL ... | bash`（或 `LCEDA_SKILL_TARGET=local`）。

## 实测工程效果展示

### Case 1：6 层双路 FOC 板（`FOC_LL v1.0`）

**FOC_LL Board1 的布线由 Gemini 4 Neon 完成**

<table>
  <tr>
    <th width="33%" align="center">3D 顶层渲染（双路驱动 + 功率区）</th>
    <th width="33%" align="center">3D 底层渲染（STM32G474 主控面）</th>
    <th width="33%" align="center">2D 顶层走线与 6 层分区铺铜</th>
  </tr>
  <tr>
    <td width="33%" align="center"><img src="docs/images/case1_foc_3d_top.png" alt="FOC_LL 3D Top" width="100%" /></td>
    <td width="33%" align="center"><img src="docs/images/case1_foc_3d_bottom.png" alt="FOC_LL 3D Bottom" width="100%" /></td>
    <td width="33%" align="center"><img src="docs/images/case1_foc_pcb_layout.png" alt="FOC_LL 2D Layout" width="100%" /></td>
  </tr>
</table>

**FOC_LL Board2 的重布线由 GPT-6.3 Astra 完成**

| 顶层 · 双路驱动 | 底层 · 主控 |
|:---:|:---:|
| [![FOC 六层板顶层布线](cases/case4_foc_board2/images/top.png)](cases/case4_foc_board2/images/top.png) | [![FOC 六层板底层布线](cases/case4_foc_board2/images/bottom.png)](cases/case4_foc_board2/images/bottom.png) |

62 × 42 mm · 133 个元件 · [可编辑工程](cases/case4_foc_board2/input/FOC_LL_Board2.zip) · [前后对比](cases/case4_foc_board2/) · [严格 DRC](cases/case4_foc_board2/expected/drc.json)

发布副本通过嘉立创严格 DRC 和 Gerber 一致性检查。打样前仍需复核回流孔距离和盘中孔工艺。

### Case 2：4 层平衡小车 AI 控制板（`AI HEAD v1.1` · 旧版，非最新版测试）

<table>
  <tr>
    <th width="33%" align="center">3D 顶层渲染（ESP32-S3 + 音频/屏/摄像头）</th>
    <th width="33%" align="center">3D 底层渲染（磁吸 Dock + 阻容布局）</th>
    <th width="33%" align="center">2D 顶层走线与 4 层铺铜</th>
  </tr>
  <tr>
    <td width="33%" align="center"><img src="docs/images/case2_car_3d_top.png" alt="Case 2 3D Top" width="100%" /></td>
    <td width="33%" align="center"><img src="docs/images/case2_car_3d_bottom.png" alt="Case 2 3D Bottom" width="100%" /></td>
    <td width="33%" align="center"><img src="docs/images/case2_car_pcb_layout.png" alt="Case 2 2D Layout" width="100%" /></td>
  </tr>
</table>

## 官方 CLI 接入与职责分工

本 Skill 已通过 [`tools/cli_bridge.py`](tools/cli_bridge.py) 接入立创EDA专业版官方 CLI（已实测环境：`lceda-pro 4.1.128`），严格遵循官方 `cli-for-ai` 会话生命周期，并与 Python 原生几何质检形成互补：

- **官方 `lceda-pro` CLI 闭环（`tools/cli_bridge.py`）**：
  1. `lceda-pro doctor`：检查本机 CLI 桥接状态与版本（Windows PowerShell 自动强制 UTF-8 输出并通过 `| Out-String` 捕获）。
  2. `lceda-pro open --headless true --path <工程.eprj3>`：无头打开工程并获取 `sessionId`（显式拦截不受支持的 `.epro2` 与不存在的路径）。
  3. `lceda-pro invoke --session <id> --code-file <js>`：等待 `eda.dmt_Project.getCurrentProjectInfo()` 就绪后自动 `openDocument(pcbUuid)` 激活画布，执行 `eda.pcb_PrimitivePour.rebuildAllCopperRegions()` 重建全部覆铜，并调用 `eda.pcb_Drc.check(true, false, false)` / `checkDetailed()` 执行官方严格 DRC。
  4. `lceda-pro session close --session <id> --destroy`：任务结束后自动清理无头会话，不干扰用户可见窗口。
  - **本机双案例实测证据**：
    - Case 1（6 层 `FOC_LL`）：官方 CLI 严格 DRC 通过（[`benchmarks/logs/cli_case1_drc.json`](benchmarks/logs/cli_case1_drc.json)，`passed: true`，耗时 `6194 ms`）。
    - Case 2（4 层平衡小车）：官方 CLI 全部 6 块覆铜重建成功 + 严格 DRC 通过（[`benchmarks/logs/cli_case2_drc.json`](benchmarks/logs/cli_case2_drc.json)，`repourOk: 6`，`passed: true`，耗时 `14979 ms`）。
- **Python 原生工具链分工（补齐官方 DRC 盲区）**：
  - 官方 DRC 仅检查电气/间距/连通性，不检查“拉长斜线、穿电容中心、T 型分叉、碎线段、回流地孔过远”等工程工艺缺陷；因此由 `epru_reader.py` + `route_score.py` 直接解析 `.eprj3` / `.epro2` / `.epru` 进行几何与美学量化评分，并配合 `extract_layout.py`、`drc_triage.py` 与 `gerber_gate.py` 完成全流程闭环。

## 手动安装与环境依赖

1. **安装最新版嘉立创EDA专业版**：已验证环境 `lceda-pro` 4.1.128（默认参考路径 `D:\app\lceda-pro\lceda-pro.exe`）。
2. **准备 Python 3 环境**：PDF 手册提取需 `pip install pypdf`；其余核心解析、评分、CLI 桥接与 Gerber 校验脚本均仅依赖 Python 标准库。
3. **手动指定宿主目录**（如不使用上方一键安装）：
   - **Claude Code**：克隆到 `~/.claude/skills/lceda-layout-skill`（或当前项目 `.claude/skills/lceda-layout-skill`）。
   - **Codex / OpenClaw**：克隆到 `~/.codex/skills/lceda-layout-skill`（或工作区 `.agents/skills/lceda-layout-skill`）。
   - **Google Antigravity / Trae**：在对应工作区或全局 Skill 目录中导入本仓库根目录即可。
   - **环境自检**：运行 `python tools/cli_bridge.py --doctor`，确认返回 `"ok": true`。

## 使用方法：发给 AI 的实战绘板提示词

加载本 Skill 后，在开始让 AI 自动布局布线前（或在对话中纠偏走线风格时），建议直接复制发送以下约束提示词，防止 AI 为追求“最短路径”而拉出大段斜线、穿电容焊盘或留下 T 型分叉：

### 标准完整版（开局必发）

```text
请严格加载并执行本 Skill（SKILL.md 及 references/ 按需模块），按 Phase 0 → 1 → 2 → 3 → 4 推进，每完成一个 Phase 必须暂停并按 §0 模板输出回执表，等我回复“继续”再进下一阶段。同时强制遵守以下铁律：

1. 横平竖直，45° 仅作转角过渡：所有信号与电源走线必须以水平（0°）和垂直（90°）为主干，45° 短斜线仅允许用于两个正交方向之间的拐角过渡；严禁为了追求“最短路径”而拉出长距离斜线。
2. 禁止从电容/阻容器件内部穿线：尽量避免从贴片电容、电阻、电感的两个焊盘内侧穿线走过，优先从器件外侧绕行；退耦电容遵循 Via → Cap → Pin。
3. 禁止 T 型走线（T-Junction）、悬空死端与冗余双线：多点连接须从焊盘或过孔端引出；地铺铜已连通的相邻节点禁止重复拉线；禁止导线割断已有铺铜。
4. 换层过孔事前净距预检与布局联动：换层必须按过孔实际外径+安全间距预先校核，空间不足先错位或另选换层点；若器件摆放导致无法横平竖直走线，先微调或旋转非结构件后再布线。
5. 量化自检门槛：Phase 3/4 未贴出 route_score.py 与 cli_bridge.py --drc 真实输出前禁止宣称完成，确保非 45° 走线 = 0、T 型节点 = 0、90° 拐角 = 0 且 DRC 归零。
```

### 简短纠偏版（对话中途提醒 AI 用）

```text
严格按 Skill 规范重新整理走线：保持横平竖直、整齐美观，45° 仅用于拐角过渡，严禁为了追求最短路径而拉长斜线；禁止穿电容/电阻内部、禁止 T 型分叉、悬空死端与割断铺铜，地铺铜已连通禁止重复拉线，换层前先校核过孔净距。
```

## 运行命令

> 说明：`lceda-pro open --path` 支持 `.eprj` / `.eprj2` / `.eprj3` / `.elib`（**不含 `.epro2`**）。只读解析可直接读取 `.epro2` / `.epru`，写回与官方 CLI DRC 核验须使用 `.eprj3`。

```bash
# 0. 官方 CLI 自检与无头覆铜+严格 DRC 闭环（需本机安装 lceda-pro 4.1.128+）
python tools/cli_bridge.py --doctor
python tools/cli_bridge.py --drc <工程文件路径>.eprj3 --output cli_drc.json

# 1. 器件手册前置提取：从官方 PDF 抽取 Layout Guidelines 与毫米级判据
python tools/extract_layout.py --pdf <官方手册.pdf> --output layout_guide.json

# 2. P1 读图：解析原生工程为板级图模型 board.json（自动校准 RULE mil/mm 单位陷阱）
python tools/epru_reader.py --input <工程文件路径> --output board.json

# 3. P2 评分：逐图元跑判据与 §5.1 走线代价函数（含 RT-11B 长斜线与 RT-33 穿器件中心检测）
python tools/route_score.py --board board.json --rules rules/lceda-rules.yaml --output audit.json

# 4. P3 熔断与聚类：DRC 去重聚类 + 连续 2 次未下降熔断回滚
python tools/drc_triage.py --violations <drc.json> --history 4,4,4 --output triage_report.json

# 5. P4 交付物一致性闸门：Gerber 与原生工程一致性校验
python tools/gerber_gate.py --board board.json --gerber <gerber.zip> --output gerber_gate_report.json

# 6. 原理图画图规范自动体检（检查 .esch2 图幅、分区框、标题、栅格、线色、端口与属性）
python skills/lceda-sch-rules/scripts/check_sch_rules.py <工程目录或单张.esch2路径>

# 7. 运行全部自动化单元测试（19 项）
python -m unittest discover -s tests -v
```

## 测试案例与预期结果

| 案例目录 | 定位 | 预期结果 |
|---|---|---|
| `cases/case1_dual_foc_6layer/` | 真实已打样 6 层双路 FOC 板（`FOC_LL`，62.00 × 42.00 mm，由 Gemini 4 Neon 超高 + Google Antigravity 完成设计） | 原生解析 27,029 条记录 0 错误；检出 725 段 `<0.5 mm` 碎线段、48 处 90° 拐角、12 处锐角回折、1 段 `>3 mm` 长斜线与 8 处穿器件中心（代价分 `656,534.5`）；Gerber 闸门 100% 一致通过；本机 `lceda-pro 4.1.128` 严格 DRC 通过（`cli_case1_drc.json`，6194 ms） |
| [FOC_LL Board2（Case 1 重布线）](cases/case4_foc_board2/) | 在原双路 FOC 的独立板副本上重新布线 | 1,834 → 1,352 段，短于 0.5 mm 的线段 725 → 0，T 型分叉 18 → 0。29 区覆铜重建，432 个过孔与 Gerber 一致 |
| `cases/case2_buck_mcu_4layer/` | 4 层 ESP32-S3 + SY8089AAAC 平衡小车 AI 控制板（`64.00 × 39.20 mm`，旧版，非最新版测试） | 原生解析 16,512 条记录 0 错误，Inner1/Inner2 信号线为 0（符合 `RT-04`）；检出 22 段非 45° 走线、30 段 `>3 mm` 长斜线、16 处穿器件中心、326 段 `<0.5 mm` 碎线、25 处 90° 拐角与 13 个 T 型节点（代价分 `366,842.19`）；本机 `lceda-pro 4.1.128` 6 块覆铜重建 + 严格 DRC 通过（`cli_case2_drc.json`，14979 ms） |
| `cases/case3_conflict_recovery/` | DRC 拥堵聚类与 2 次熔断恢复用例 | 5 条违规去重为 4 条、识别拥堵区并标记 `rip_up_and_reroute`，迭代 `4→4→4` 触发熔断回滚（已实测产出 `triage_breaker_report.json`） |

## 验收与实测

- 目标验收表见 [`ACCEPTANCE.md`](ACCEPTANCE.md)（当前 **7/8 通过，87.5%**）
- 迭代更新日志见 [`CHANGELOG.md`](CHANGELOG.md)（`v0.1.0` ~ `v0.5.4`）
- 完整工程规范原文见 [`rules/LCEDA-RULES.md`](rules/LCEDA-RULES.md)
- 多模型兼容性实测矩阵见 [`benchmarks/model_matrix.md`](benchmarks/model_matrix.md)
- 演示视频提纲见 [`docs/demo_video_script.md`](docs/demo_video_script.md)
