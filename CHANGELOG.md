# 更新日志（CHANGELOG）

本日志记录「立创 EDA 工程级绘板 Skill（`lceda-layout-skill`）」的持续工程迭代、实测归档与缺陷修复，所有里程碑均对应真实 Git Commit 与 Pull Request。

## 2026-12-14 · 新增独立原理图画图规范 Skill（`lceda-sch-rules`）

- 新增独立原理图画图规范 Skill [`skills/lceda-sch-rules/SKILL.md`](skills/lceda-sch-rules/SKILL.md) 与自动化 `.esch2` 体检脚本 [`skills/lceda-sch-rules/scripts/check_sch_rules.py`](skills/lceda-sch-rules/scripts/check_sch_rules.py)：
  - 全部规则采用独立 `SCH-*` 命名空间（`SCH-SH/BX/PL/WR/NF/LB/AP`），覆盖 A4 图幅与标题栏禁布区、虚线圆角模块分区框与编号标题、5/10 栅格与流向/节距、电源红粗线语义着色与 100% 正交布线、0 贴脚符号化网络端口与分域地、精简属性可见性与位号/网络命名、以及 7 条实测反例拦截项；与现有 PCB 规则、工具链及目录完全解耦零冲突。
  - 在根 `SKILL.md` §0 按需路由表与 `README.md` 首页文件地图挂载直达入口，支持通过 `npx skills add staystrongluo-eng/lceda-layout-skill --skill lceda-sch-rules` 单独安装。
  - 新增自动化单元测试 [`tests/test_sch_rules.py`](tests/test_sch_rules.py)，纳入 CI 回归验证。

## 2026-12-12 · 布线案例归档

- 新增 [Case 4 · FOC_LL Board2](cases/case4_foc_board2/)，收录嘉立创可编辑工程、预览、严格 DRC 摘要、走线评分及 Gerber 一致性报告。按项目维护者署名，本次重布线由 GPT-6.3 Astra 完成。
- 保留原 Case 1 的设计署名和基线数据。Board2 采用 v0.5.4 工具链复核。

## [v0.5.4] - 2026-12-11

### 新增与工程完善
- **新增嘉立创（JLCPCB）经济工艺与打样防加价速查表（`references/ei_dfm_mech.md` §5，PR #31）**：明确 2 层板（`≥5 mil`、过孔 `≥0.3/0.6 mm`）与 4/6 层板（`≥3.5~4 mil`、6 层+免费树脂塞孔盘中孔）经济安全区、最小丝印（`0.15 mm` 线宽 / `1.0 mm` 字高）、密脚阻焊桥与板边内缩规范，帮 AI 从源头避开打样加价与返工陷阱。
- **强化 Phase 0 网表与封装防呆核查（`SKILL.md` §1，PR #31）**：在布局前增加单脚悬空网络（Single-Pin Net）、SOT-23/MOS/极性器件引脚序与 1 脚封装核对、I2C 上拉及 MCU 复位/BOOT 引脚防呆检查。
- **新增独立审板模式（Review Mode，只读不改图）（`SKILL.md` §3，PR #31）**：支持“审板 / 查错 / 体检 PCB”只读审计流程，串联 `epru_reader.py` + `route_score.py` + `cli_bridge.py --drc` 与对应专项模块，按 **P0 必改致命项 / P1 工艺与 EMI 风险 / P2 走线美观优化** 分级输出带坐标与位号的整改清单。
- **同步 `CHANGELOG.md` 全量版本记录**：补齐 `v0.5.2` ~ `v0.5.4` 迭代记录并与 `README.md` 版本范围对齐。

## [v0.5.3] - 2026-12-11

### 全品类硬件规范扩展
- **新增 5 大硬件品类按需规范模块（PR #30）**：在 `references/` 下补齐多领域量产级布局布线规范（总计 9 个按需模块），并全部接入 `SKILL.md` §0 路由表与 `README.md` 首页文件地图：
  - `references/motor_bms.md`：电机驱动（FOC/电调/逆变）三相半桥对称、高频母线吸收、驱动与相线隔离、开尔文相电流采样，以及多串 BMS 电芯均衡热隔离与背靠背 MOS 均流。
  - `references/high_speed_digital.md`：DDR/MIPI/HDMI/千兆网/USB3 阻抗匹配、禁跨参考层分割、3W 蛇形等长绕线、AC 耦合电容挖空与低 Stub。
  - `references/rf_wireless.md`：Wi-Fi/BLE/LoRa/4G/5G/GPS 50 Ω 共面波导与地孔围栏、π 型匹配与天线全层净空、屏蔽罩接地、蜂窝 PA 突发大电流储能。
  - `references/analog_sensor_audio.md`：高精度 24-bit ADC/传感器模数分区与正下方单点汇地、保护环、防热电动势对称、独立 VREF、I2S 时钟包地与 D 类功放滤波。
  - `references/industrial_auto.md`：工业总线与车载强抗扰（RS485/CAN-FD/PoE/抛负载）GDT→退耦→TVS 三级防护、隔离器全层净空、PE 机壳地单点泄放与 120 Ω 差分。

## [v0.5.2] - 2026-12-11

### 新增与首页展示优化
- **新增电源板多拓扑专项规范模块（`references/power_topologies.md`，PR #27）**：覆盖通用开关电源热回路与 `SW` 收敛、`FB` 反馈与电感净空、大电流防颈缩与热寿命、AC-DC/>60V 安规隔离与爬电、反激 RCD/Y 电容/辅助绕组、LLC 谐振与 SR 独立开尔文检测、PFC/SiC/GaN 并联对称及 EMI 单向流，并接入 `SKILL.md` §0 路由表。
- **优化首页 Skill 架构说明与模块直达入口（`README.md`，PR #28 & #29）**：补充「渐进式按需加载」机制说明，并将 `references/` 下各专项模块独立成行清晰展示。

## [v0.5.1] - 2026-12-11

### 新增与体验优化
- **首页首屏置顶「Skill 核心位置与一键添加」入口（`README.md`，PR #26）**：
  - 在 `README.md` 顶部直观列出 `SKILL.md`、`references/`、`rules/` 与 `tools/` 直达链接，打开仓库第一屏即可定位 Skill 入口。
  - 新增 3 种一键添加方式：`npx skills add staystrongluo-eng/lceda-layout-skill`（跨宿主通用）、Windows PowerShell 一键安装脚本 [`scripts/install.ps1`](scripts/install.ps1) 与 macOS/Linux 一键安装脚本 [`scripts/install.sh`](scripts/install.sh)（支持 `claude` / `codex` / `local` 目标切换及自动 `git pull` 更新）。
  - 同步更新 `README.md` 实战提示词，对齐 `v0.5.0` 的 Phase 0–4 门禁、地铺铜禁重复拉线、禁割断铺铜与换层过孔净距预检。

## [v0.5.0] - 2026-12-11

### 架构重构（省 Token 渐进式加载，规则 100% 保留）
- **归档单文件快照分支**：重构前已将 `v0.4.8` 完整单文件版本永久归档至 `archive/v0.4.8-monolith` 分支，便于随时对比与回滚。
- **渐进式披露重构（PR #25）**：消除 `SKILL.md` 内部跨章节重复表述，将主文件精简为高密度核心路由（约 55 行，常驻 Token 降低约 65%+），并将专项细则按场景拆分至 3 个按需加载模块（零规则删减）：
  - `references/stackup_power.md`：4/6 层叠层、三地单点接地、大电流开窗、DC-DC 必铺铜、1 oz 线宽与阵列过孔量化基线。
  - `references/ei_dfm_mech.md`：开尔文四线采样、ESD/TVS 串联顺序、射频天线/功率电感禁布、退耦 `Via → Cap → Pin`、DFM/DFA、机械板边/热隔离/DFT 与 4 类高频模块速查表。
  - `references/cli_workflow.md`：P1–P4 原生质检流水线与 `lceda-pro` CLI 5 项实测陷阱。

## [v0.4.8] - 2026-12-11

### 新增与细化
- **新增换层过孔尺寸包络与事前间距预检铁律（`SKILL.md` §0 / §3.3 / §3.7，PR #24）**：明确最优路径规划换层时不得将过孔视为无尺寸几何点，必须按实际物理外径（如 `0.3/0.6 mm`、`0.4/0.8 mm`）+ 板厂安全净距（铜皮 `≥0.15~0.20 mm`、异网孔壁 `≥0.254 mm`）预先校验与相邻过孔、导线、焊盘及铜皮的碰撞；空间不足时在规划阶段直接错位、交错排列或另选换层点，避免盲目落孔导入画板软件后触发 DRC 反复返工。

## [v0.4.7] - 2026-12-11

### 新增与细化
- **禁止导线割断已有铺铜，优先另寻他路（`SKILL.md` §0 / §3.3 / §3.7，PR #23）**：明确布线若会将原有地/电源铜皮拦腰隔断、切出死铜孤岛或挤成极窄细颈，必须优先改道绕行、微调器件或短距换层（伴随回流地孔）另寻他路，同步纳入 §0 置顶红线与 Phase 3 Gate 核对项。

## [v0.4.6] - 2026-12-11

### 新增与强化
- **新增最高优先级「§0 AI 强制执行纪律与阶段回执模板」（`SKILL.md` §0，PR #22）**：
  - 锁死 `Phase 0 → 1 → 2 → 3 → 4` 分阶段暂停确认机制，禁止 AI 跨阶段自动画线或跳过手册核对。
  - 明确禁止口头宣称“已完成/0 DRC”，要求贴出 `route_score.py` 与 `cli_bridge.py --drc` 真实工具输出字段。
  - 在文件最顶部置顶 5 条「触发-动作」核心红线速查与标准阶段回执模板，对抗长上下文注意力衰减。

## [v0.4.5] - 2026-12-11

### 新增与细化
- **禁止对地铺铜已连通的相邻节点重复拉线（`SKILL.md` §3.3 与 §3.4，PR #21）**：明确凡同层地铺铜或经就近地孔通过内层地平面已能直接连通的相邻地焊盘/节点，严禁再额外拉地线做重复串连，避免冗余走线挤占信号通道或割裂铜皮，并将其同步列入 §3.4 反例黑名单第 5 条。

## [v0.4.4] - 2026-12-11

### 新增与结构化升级
- **新增机械结构、板边禁布、热隔离与可测试性细则（`SKILL.md` §3.6，PR #20）**：补齐定位孔与金属支架净空（区分隔离孔与接地孔）、板边禁布与 V-Cut 拼板 MLCC 应力避让、热敏感器件远离发热源及散热过孔阵列，以及 SWD/UART 调试口丝印标注与关键电源测试点（DFT）规范。
- **新增 Phase 0 前置防呆、四阶段强制退出门禁（Exit Gate）与 4 类高频模块速查表（`SKILL.md` §3.7，PR #20）**：
  - 统一 `GND`/`PGND`/`AGND`/`DGND`、`VIN`/`SW`/`VOUT`/`FB` 与差分对 `*_P`/`*_N` 命名约定，先锁定结构件坐标再进入布局。
  - 为 Phase 1–4 增设硬性退出门禁核对表，防止 AI 跳步或忽略关键约束。
  - 汇总 Buck/Boost DC-DC、LDO、MCU+晶振+退耦、USB/CAN+ESD 四类高频模块的摆放顺序、铺铜铁律与高频禁止项速查表。

## [v0.4.3] - 2026-12-11

### 新增与补齐
- **新增电气完整性与可制造性（DFM/DFA）细则（`SKILL.md` §3.5，PR #18）**：补齐 6 项量产级工程细则：
  - 开尔文四线采样（`ISEN+` / `ISEN-` 焊盘内侧对称独立引出、紧耦合避开功率路径）。
  - 接口 ESD / TVS 防护串联顺序（接口 → TVS → 后续电路，禁止残桩分支，地脚就近打孔）。
  - 射频天线全层净空（所有层禁铺铜/走线/放件）与功率电感下方敏感线禁布区。
  - 退耦电容流向与分级摆放（Via → Cap → Pin，小容值最贴近芯片引脚、大容值居外）。
  - 1 oz 铜厚载流线宽基线（0.5 A～5 A 外层/内层及大电流铺铜）与阵列过孔量化换算（`⌈I / 0.5 A⌉`）。
  - DFM/DFA 贴片良率约束（禁止非盘中孔、常规地焊盘十字花 vs 功率大焊盘全连接、丝印禁压焊盘且统一 0°/90° 朝向）。
- **同步扩展机器可读判据（`rules/lceda-rules.yaml` 升级至 `0.4.3`，PR #19）**：新增 `RT-34`（悬空死端线头）、`PW-09`（0.5 A/孔单孔载流上限）、`PW-10`（DC-DC `SW` 铺铜 `≤100 mm²`）、`DFM-01`（禁止非盘中孔）、`DFM-02`（丝印禁压焊盘）、`EI-01`（天线全层净空）与 `EI-02`（退耦电容 Via → Cap → Pin）共 7 条结构化判据（总计 19 条），本地 14 项单元测试全部通过。

## [v0.4.2] - 2026-12-11

### 新增与细化
- **强化 DC-DC 必铺铜铁律（`SKILL.md` §3.3，PR #17）**：明确 DC-DC 功率回路中需要铺铜的区域（`VIN`、`SW` 短粗铜皮且 `≤100 mm²`、`VOUT`、`PGND/GND` 功率地回流与散热区）必须铺铜并配合阵列过孔，严禁用细走线替代；`FB` 反馈线远离电感与 `SW` 铜区从输出电容后端取样。
- **规范文档标题清理**：清理 `rules/LCEDA-RULES.md` 第 13 节标题中的括号备注。

## [v0.4.1] - 2026-12-11

### 新增与强化
- **新增实拍反例黑名单（`SKILL.md` §3.4，PR #16）**：基于真实 AI 布线截图中发现的 4 类典型缺陷，明确禁止「悬空死端线头（Dangling Stub）」、「同焊盘到同过孔冗余双线」、「相邻同网焊盘用 V/Y/X 型斜线硬拼」以及「未清理死端前盲目加泪滴」。
- **新增高优先级布局、同网邻接与地孔铁律（`SKILL.md` §3.3，PR #16）**：
  - DC-DC / LDO 电源芯片强制先学官方手册与布局案例再摆放，严禁随意摆放。
  - 晶振与高速差分对（USB / CAN / MIPI 等）列为最高优先级布局与布线对象。
  - 相邻同网焊盘优先采用规整铺铜直连；非地同网器件在不影响性能前提下靠近面对面摆放以减少绕线交叉。
  - PGND / AGND / GND / DGND 地网络不绕远线，直接在焊盘旁就近打地孔，大焊盘先铺铜再打阵列过孔保证导流能力。

## [v0.4.0] - 2026-12-11

### 新增与升级
- **4 层 / 6 层板叠层与分地铺铜规范（`SKILL.md` §3.1，PR #15）**：
  - 明确 4 层板「顶/底层走信号 + 双内层走地（GND/PGND/AGND）与电源 + 大电流顶底层铺铜阻焊开窗 + 表层铺地」范式。
  - 明确 6 层板两种叠层策略：含 AGND/PGND/GND 三地时采用「顶/底 + 1 内层走信号、AGND 单独占一层、PGND 与 GND 共层单点接地、另一内层走电源」；常规场景采用「顶/底 + 2 内层走信号 + 1 地层 + 1 电源层」；大电流电源支持表层铺铜并在阻焊区开窗。
- **5 条布线几何与美观铁律写入 `SKILL.md` §3.2（PR #15）**：将「横平竖直/45° 仅作转角过渡、禁止穿电容/阻容器件内部、禁止 T 型走线与碎线段、布局联动与视觉美观、量化自检归零门槛」固化为 Skill 强制协议。
- **新增更新日志文档（`CHANGELOG.md`）**，并在 `README.md` 挂载直达入口。

## [v0.3.2] - 2026-12-10

### 新增与优化
- **Skill 元数据与多宿主 1 分钟安装指南（PR #14）**：为 `SKILL.md` 增加标准 YAML Frontmatter，补充 Claude Code / Codex / OpenClaw / Google Antigravity / Trae 加载路径，并将本机实测踩出的无头画布激活与 PowerShell UTF-8 陷阱沉淀进 §5。
- **双案例 PCB 3D / 2D 工程效果图展示（PR #10 ~ #13）**：在 `README.md` 顶部以等宽三列展示 Case 1（6 层 `FOC_LL v1.0`）与 Case 2（4 层 `AI HEAD v1.1`）的 3D 顶层、3D 底层与 2D 铺铜视图，并新增 `.gitignore`。

## [v0.3.1] - 2026-12-10

### 新增与修复
- **Case 2 官方 `lceda-pro 4.1.128` CLI 闭环实测通过（PR #9）**：归档 `benchmarks/logs/cli_case2_drc.json`（4 层平衡小车控制板完成全部 6 块覆铜重建 `repourOk: 6` + 严格 DRC `passed: true`，耗时 `14979 ms`）。
- **修复并升级 `tools/cli_bridge.py`（PR #9）**：
  - 修复 Windows PowerShell 5.1 下中文路径（GBK）与 Node 内核输出（UTF-8）编码冲突，强制 `[Console]::OutputEncoding` 为 UTF-8 并改用 `bytes` 安全解码。
  - 修复无头模式打开工程后未激活 PCB 画布导致的「指定的主题消息在对应的画布内没有相关订阅」，自动轮询 `getCurrentProjectInfo()` 并调用 `openDocument(pcbUuid)`。
  - 增加 `.eprj3` 文件存在性校验与 `argparse` 命令行入口（`--doctor` / `--drc` / `--doc-search` / `--output`）。
  - 自动化单元测试扩充至 **14 项全部通过**，并在 `README.md` 挂载 GitHub Actions 绿色 CI 徽章。
- **明确官方 CLI 接入说明与分工（PR #8）**：在 `README.md` 清晰区分官方 CLI 电气/覆铜闭环与 Python 原生几何美学质检的互补职责。

## [v0.3.0] - 2026-12-10

### 新增与升级
- **几何与美观规则升级（PR #6 ~ #7）**：
  - `rules/lceda-rules.yaml` 升级至 `v0.3.0`，激活 `RT-11B`（`>3.0 mm` 长距离 45° 斜拉线）与 `RT-33`（同层穿贴片器件中心 `≤0.35 mm`）两项自动检出判据。
  - 升级 `tools/route_score.py` 并重跑 Case 1（`656,534.5`）与 Case 2（`366,842.19`）全量评分。
  - 在 `README.md` 增加可直接复制的「发给 AI 的实战绘板提示词」（标准完整版 + 简短纠偏版）。
  - 接入 `.github/workflows/ci.yml` 自动化单元测试流水线。

## [v0.2.0] - 2026-12-10

### 新增与验证
- **三款真实 IC 官方 PDF 手册提取实测（PR #5）**：升级 `tools/extract_layout.py` 支持中英文 `LAYOUT GUIDE` / `布局指南` 及多行标注提取，归档 `MSY8089AAAC`（6 条，P.8）、`TI TPS54302`（10 条，P.21-22）与 `TI DRV8313`（无独立布局章正确触发 `blocked` 防编造），`ACCEPTANCE.md` 推进至 **7/8（87.5%，已达 ≥80% 验收门槛）**。

## [v0.1.0] - 2026-12-10

### 初始基础能力（PR #1 ~ #4）
- 建立原生工程解析器 `tools/epru_reader.py`（校准 `RULE` 键名 `mm` 实存 `mil` 单位陷阱）、走线代价评分器 `tools/route_score.py`、DRC 去重聚类与连续 2 次未降熔断回滚 `tools/drc_triage.py`、Gerber 交付一致性闸门 `tools/gerber_gate.py` 与官方 CLI 桥接 `tools/cli_bridge.py`。
- 归档 Case 1（6 层 `FOC_LL` 27,029 条记录 0 错误 + Gerber 100% 一致 + 本机 `lceda-pro 4.1.128` 严格 DRC `passed: true` 6194 ms）、Case 2（4 层平衡小车 16,512 条记录 0 错误）与 Case 3（DRC 熔断回滚实测）。
