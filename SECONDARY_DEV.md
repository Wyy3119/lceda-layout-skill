# 二次开发说明：PCB 自动化 DFM/EMI 质检引擎与 2D 可视化审板报告

本分支基于上游开源项目 [staystrongluo-eng/lceda-layout-skill](https://github.com/staystrongluo-eng/lceda-layout-skill) 进行二次开发，聚焦解决原仓库在 **新版 `.epcb2` 原生解析、核心 DFM/EMI 规则缺失（`status: todo`）与审板结果缺乏直观定位** 三个工程痛点。

---

## 一、核心工程增量与技术取舍

### 1. 原生工程解析器升级（`tools/epru_reader.py`）
- **解决痛点**：原版解析器仅识别旧版 `.epru`，无法直接解析嘉立创专业版新版 `.epcb2` / `.eprj3` 目录与压缩工程，且未提取焊盘（`PAD`）、铺铜（`POUR`）与禁布区（`REGION`）图元。
- **核心实现**：
  - 兼容 `.eprj3` / `.epcb2` / `.epro2` / `.epru` / `.zip` 五种入口格式；
  - 关联 `COMPONENT`、`ATTR(Footprint/Designator)`、`FOOTPRINT` 与 `PAD_NET`，利用 **底层局部 Y 轴镜像 + 2D 逆时针旋转矩阵** 将封装局部焊盘精确换算为全局板级坐标（`mm`），统一标定 `SMD` / `THT` 焊盘类型与旋转角；
  - 解析 `POUR` / `REGION` 多边形顶点，使用**鞋带公式（Shoelace Formula）**计算铺铜面积（`mm²`）。

### 2. 补齐 4 项原仓库 `TODO` 的硬核 DFM/EMI 机检规则（`tools/route_score.py` & `rules/lceda-rules.yaml`）
- **`DFM-01` 盘中孔（Via-in-Pad）检测（P0）**：将过孔中心旋转变换至贴片焊盘局部坐标系，计算点到旋转矩形的最短欧氏距离并与过孔钻孔半径比对，精准识别非树脂塞孔工艺下的盘中孔虚焊风险。
- **`RT-34` 悬空死端线头（Dangling Stub）检测（P1）**：基于 `(net, layer)` 走线邻接图筛选度为 `1` 的开放端点，逐一核验其是否锚定于同网焊盘、过孔或铺铜多边形（射线法 Point-in-Polygon），拦截高频天线效应死端线头。
- **`PW-10` DC-DC SW 开关节点铜皮面积校验（P1）**：自动识别开关节点铺铜（`SW / LX / PHASE` 等），校验面积是否超出 `100 mm²` EMI 上限。
- **`RT-23` 同网同层并行冗余走线检测（P1）**：基于方向向量投影计算平行线段法向间距与轴向重叠长度，捕获间距 `< 2W` 且重叠 `≥ 0.5 mm` 的冗余并行线。

### 3. 技术取舍（Trade-offs）
- **确定性计算几何（0 幻觉、毫秒级） vs 大模型直读审板**：大模型直接阅读 PCB 坐标易产生几何幻觉且 Token 消耗巨大；本方案坚持使用纯 Python 标准库计算几何/图论算法（无第三方依赖、单板百毫秒级）算出 100% 确定性的违例位号与 `(x, y)` 坐标，再输出给 AI 或人工做 P0/P1/P2 决策。
- **官方 CLI 严格 DRC vs 原生几何静态分析互补**：同步改进 `tools/cli_bridge.py` 自动从系统 `PATH` 探测 `lceda-pro.exe`，实现官方电气 DRC 与 DFM/EMI 几何质检闭环。

### 4. 原创 2D PCB 交互式 HTML 审板报告（`tools/visual_report.py`）
- 零外部依赖离线生成单文件 HTML 报告，内置 **真比例 2D SVG PCB 矢量视图**（支持滚轮缩放、拖拽平移、按顶层/底层/内层/焊盘/过孔/铺铜/违例独立开关图层）；
- 配套 **P0 / P1 / P2 三级整改清单**，点击任意违例行即可在 2D 板图上高亮定位精确坐标与整改建议。

### 5. 安全事务化走线自动清理与 Gerber 闸门修复（`tools/auto_cleaner.py` & `tools/gerber_gate.py`）
- **`auto_cleaner.py`**：仅在工程克隆副本上执行，严格遵守零新增悬空端点与连通性守恒约束，自动清理 `<=0.5 mm` 悬空微短死端、合并共线碎片、清除物理重叠冗余双线，若代价分劣化或悬空端点增加则自动回滚。
- **修复 `gerber_gate.py` 独立焊盘误报 Bug**：原版仅比对 `FlyingProbeTesting.json` 总行数与 `component_count`，导致板上含独立安装孔焊盘（`PAD1..PAD4`）时误报失败；现改为按真实器件位号集合精确比对，并单独记录被忽略的独立焊盘。

---

## 二、实测验收结果

在真实 6 层双路 FOC 驱动板（`cases/case4_foc_board2/input/FOC_LL_Board2.zip`，133 元件 / 491 焊盘 / 432 过孔）上实测：
- **自动化单元测试**：`py -m unittest discover -s tests -v` — **22 / 22 全部通过（0.91s）**；
- **`DFM-01` 盘中孔精度验证**：检出 **27 处**，与官方人工复核基线 `via-in-pad-review.csv`（27 处）达成 **100% 精确率 & 100% 召回率（0 误报 / 0 漏报）**；
- **`RT-23` 并行冗余走线**：新检出 **7 处** 此前未自动覆盖的同网并行冗余走线；
- **可视化报告**：已生成演示报告 [docs/foc_board2_audit_report.html](docs/foc_board2_audit_report.html)。

---

## 三、一键复现命令

```powershell
# 1. 运行全部单元测试（含原项目 19 项 + 新增 3 项 DFM/可视化测试）
py -m unittest discover -s tests -v

# 2. 对任意嘉立创 EDA 工程一键生成 2D 可视化审板报告
py tools/visual_report.py --input cases/case4_foc_board2/input/FOC_LL_Board2.zip --output docs/foc_board2_audit_report.html

# 3. 检查本机立创 EDA 官方 CLI 连通性（已支持自动探测 PATH 中的 lceda-pro.exe）
py tools/cli_bridge.py --doctor
```
