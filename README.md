# CycloidGear Designer

**中文** | [English](README_EN.md)

[![Release](https://img.shields.io/github/v/release/aichiluosifen0/CycloidGearDesigner)](https://github.com/aichiluosifen0/CycloidGearDesigner/releases)
[![CI](https://github.com/aichiluosifen0/CycloidGearDesigner/actions/workflows/ci.yml/badge.svg)](https://github.com/aichiluosifen0/CycloidGearDesigner/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

面向 RV 减速器设计人员、学生和科研用户的摆线轮参数化设计与数学验证工具。应用使用 Python、Streamlit、NumPy 和 Plotly，支持齿廓生成、二维/三维啮合运动观察、几何检查和常用数据导出。

[下载 Release](https://github.com/aichiluosifen0/CycloidGearDesigner/releases) · [更新记录](CHANGELOG.md) · [问题反馈](https://github.com/aichiluosifen0/CycloidGearDesigner/issues)

> **工程边界：** 本项目是参数化几何设计与数值检查工具，不是 CAD、CAE 或强度设计软件。当前结果不能替代接触强度、疲劳寿命、公差、润滑、制造工艺或实物试验验证。一般齿数差齿廓仍属于实验性候选算法。

## 核心功能

- 修改针齿数、摆线轮齿数、针齿分布圆半径、针齿半径、偏心距和盘厚；
- 生成 Δ=1 标准解析包络，以及 Δ>1 的实验性多分支内包络；
- 支持等距修形和针齿分布圆径向移距；
- 提供目标传动比、最大外径和短幅系数的反向候选推荐；
- 在工作台中联动显示参数、二维齿廓和带输出孔的三维摆线轮；
- 在“啮合运动”页同步播放二维数学模型与三维实体，并支持播放、暂停和输入角滑块；
- 检查闭合、自交、曲率、分支正则性和全周期针齿间隙；
- 提供自适应轮廓加密、局部最危险间隙复核和 B/C/D 参数研究；
- 检查输出销孔运动关系和孔径敏感性；
- 保存、读取、复制和删除本地 JSON 方案；
- 导出 CSV、DXF、JSON 和交互 HTML；
- 在侧边栏切换中文与 English 界面。

## 快速开始

### Windows

要求 Python 3.11 或 3.12。

双击 `start.bat`。首次运行时脚本会创建 `.venv`、安装依赖并启动 Streamlit；应用已运行时只打开浏览器。

也可以手动执行：

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```

### Linux / macOS

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

启动后使用 Streamlit 在终端显示的本地地址打开应用。本项目不包含在线演示。

### 创建 Windows 桌面快捷方式

```powershell
powershell -ExecutionPolicy Bypass -File create_desktop_shortcut.ps1
```

## 界面语言

侧边栏顶部提供“语言 / Language”选择器，可在中文和 English 之间切换。页面导航、参数、按钮、状态、警告、错误和主要图表控件会跟随所选语言。

## 推荐使用流程

1. 在“工作台”或“设计参数”页输入几何、修形和传动参数。
2. 默认 A 组 `e=1.5 mm` 是故意保留的失败诊断用例，会触发正则性和干涉警告。
3. 正常研究可点击“载入有效基准 V”，将偏心距改为 `e=1.0 mm`。
4. 在“二维齿廓”页检查工作齿廓、修形前后轮廓和正则性指标。
5. 在“啮合运动”页使用“二维 + 三维对照”播放同一输入角下的二维和三维模型。
6. 在“数学验证”页运行闭合、自交、曲率、自适应复核和参数研究。
7. 在“输出销孔”页检查理想运动关系和孔径敏感性。
8. 在“导出”页下载所需数据，或在“设计参数”页保存本地方案。

## 数据与结果说明

- 计算由 Python 数学核心完成，浏览器只负责交互和可视化。
- 用户保存的方案默认写入本地 `data/` 目录，该目录不会提交到 Git。
- 针齿间隙结果受轮廓离散误差影响；界面会同时报告采样收敛、检测分辨率和分类，不应只依据单个布尔值判断工程合格性。
- 默认参数和示例结果仅用于演示、算法测试和回归验证，不是经过强度或工艺优化的推荐设计。
- 额定转矩目前只作为方案字段保存，不参与接触强度或寿命计算。

## 测试

```bash
python -m pytest -q
```

测试覆盖数学核心、一般齿数差、修形、验证、方案存储、CSV/DXF 导出、可视化网格，以及 Streamlit 页面、中英文切换和运动帧结构。

## 项目结构

```text
app.py                       Streamlit 入口与页面导航
core.py                      标准齿数差数学核心
adaptive_sampling.py         自适应轮廓采样
general_profile.py           实验性一般齿数差齿廓
modification.py              等距修形与径向移距
reverse_design.py            反向候选推荐
design_studies.py            B/C/D 参数研究
verification/                闭合、自交、针齿间隙和输出销孔验证
storage/                     本地 JSON 方案管理
export/                      CSV 与 DXF 导出
ui/                          七个交互页面与中英文文案
tests/                       pytest 测试
docs/                        数学模型、设计方法和历史验证记录
scripts/                     Release 打包与说明生成
.github/                     CI、Release 和协作模板
licenses/                    直接依赖的许可证文本
```

## 当前限制

- 一般齿数差工作齿廓尚未完成完整共轭齿面证明；
- 三维模型用于交互展示和几何检查，不是 STEP、SLDPRT 或可制造实体；
- 输出孔已进行网格镂空，但不参与实体布尔、接触或强度求解；
- 尚未实现接触强度、疲劳寿命、公差、润滑和制造工艺检查；
- 批量参数研究在当前会话内运行，耗时较长时会占用页面；
- PDF 计算报告和 SolidWorks 对接尚未实现；
- `docs/test_report.md` 是历史验证记录，不等同于每个 Release 的完整测试报告。

## 参与贡献

请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)、[SECURITY.md](SECURITY.md) 和 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。

## 许可证

本项目源代码采用 [MIT License](LICENSE)。直接依赖及许可证文本见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
