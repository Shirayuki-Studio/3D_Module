# 3D_Module — Codex 参数化 3D 角色建模脚手架

一套面向 **AI Coding Agent（Codex 等）** 的参数化 3D 角色建模架构与自动化视觉闭环工具箱。

它把高精细 3D 角色建模拆解为可编程、可检验、可目视迭代的工程管线：
- **参数化曲面雕刻库**（`template/src/form.py`）：`grid` / `loft` / `sections` / `sweep` / `torus` / `band` + 高斯起伏雕刻 `bell()`，草图坐标系直接对齐 2D 原画高度比例。
- **离线多方向 AO 烘焙 + 标准 glTF 2.0 导出**（`template/src/bake.py`）：纯 Python + NumPy 向量化深度缓冲软光栅器，支持 `0`（秒级预览）/ `36`（阶段检查）/ `144`（最终成图）方向环境光遮蔽烘焙，直接写入顶点色并输出标准 `.glb`（可直接导入 Blender）。
- **自动化几何与拓扑质检**（`template/src/check.py`）：校验法线单位化、发束 UV 完整性、手部闭合流形壳、左右脚贴地高度与模型包围盒尺寸。
- **无头多视角自动截屏闭环**（`template/src/render_views.py`）：内置本地静态服务 + Chrome/Edge Headless，一键生成 `front / side / back / three_quarter / face / face_side / hand / feet / turnaround` 高清 PNG，供 Codex 亲自看图纠偏。
- **离线赛璐璐 / 各向异性发丝 / 深度描边查看器**（`template/index.html` + `template/viewer/`）：内含官方 Three.js r180 离线库（MIT），零 Node.js 依赖。
- **Codex 原生规范与技能**：提供项目级 `template/AGENTS.md` 与全局技能 `codex-skill/codex-3d-modeling/SKILL.md`。

---

## 整体架构流程

```mermaid
flowchart LR
    A["参考立绘 assets/reference.*"] --> B["初始化项目 init_project.py"]
    B --> C["分模块参数化雕刻 src/parts/01..07"]
    C --> D["AO 烘焙 & GLB 导出 src/bake.py"]
    D --> E["拓扑/UV/贴地自动质检 src/check.py"]
    E --> F["Chrome Headless 多视角渲染 src/render_views.py"]
    F --> G["Codex 对比原画目视审图"]
    G -->|微调参数| C
    G -->|全部达标| H["--final 144方向AO 交付 model/character.glb"]
```

---

## 目录结构

```text
3D_Module/
├── README.md
├── LICENSE
├── requirements.txt
├── scripts/
│   └── init_project.py                  # 一键初始化新角色建模项目
├── codex-skill/
│   └── codex-3d-modeling/
│       └── SKILL.md                     # Codex 全局技能（复制到 $CODEX_HOME/skills/）
└── template/
    ├── AGENTS.md                        # Codex 项目级建模规范、命令、参数与闭环要求
    ├── config.json                      # 坐标系、AO 采样数、材质表、8 个预设机位
    ├── index.html                       # 离线 WebGL 赛璐璐查看器
    ├── viewer/                          # Three.js r180 离线库 + 定制 Shader + 深度描边
    └── src/
        ├── form.py                      # 参数化曲面造型原语库
        ├── bake.py                      # 多方向深度缓冲 AO 烘焙 & glTF 2.0 导出
        ├── check.py                     # 自动几何、流形、UV、贴地质检
        ├── render_views.py              # Chrome/Edge 无头多视角截屏
        ├── serve.py                     # 本地交互预览服务器
        ├── build.py                     # 统一构建入口
        └── parts/                       # 01_Head .. 07_Accessories 分模块骨架
```

---

## 环境要求

- Python 3.10+（推荐 3.12）
- `numpy>=1.26`（`pip install -r requirements.txt`）
- 本机安装 Chrome 或 Microsoft Edge（用于无头自动多视角截屏）

---

## 快速上手

### 1. 安装 Codex 全局技能（可选，强烈推荐）

将 `codex-skill/codex-3d-modeling` 复制到你的 `$CODEX_HOME/skills/`（默认 `~/.codex/skills/` 或自定义 `CODEX_HOME`）并重启 Codex。之后在 Codex 中直接发参考图并指定使用 `codex-3d-modeling` 即可自动走完整套流程。

### 2. 初始化角色项目

```powershell
python -I scripts\init_project.py "path\to\MyCharacter" --name "MyCharacter" --ref "path\to\reference.jpg"
```

### 3. 构建、质检与多视角渲染

在生成的项目目录中执行：

```powershell
# 快速预览构建（0 方向 AO）+ 自动质检
python -I src\build.py

# 构建 + 拍白模三视图对齐比例
python -I src\build.py --render --views turnaround --mode clay

# 阶段检查（36 方向中等 AO + 关键视角）
python -I src\build.py --medium --render --views front,side,back,face,turnaround

# 最终交付（144 方向高精度 AO + 质检 + 全套视角）
python -I src\build.py --final --render --views front,side,back,three_quarter,face,face_side,hand,feet,turnaround
```

### 4. 浏览器交互预览

```powershell
python -I src\serve.py 8080
```

打开 `http://127.0.0.1:8080/index.html`（快捷键 `1~8` 切预设视角、`C` 切三视图、`M` 切赛璐璐/白模/线框）。导出的 `model/character.glb` 为标准二进制 glTF 2.0，可直接导入 Blender。

---

## 致谢与许可

- 本项目以 [MIT License](LICENSE) 开源。
- 离线查看器内置的 [Three.js r180](https://threejs.org/) 遵循其原始 MIT 许可（见 `template/viewer/lib/LICENSE`）。
- 工程化思路参考自参数化角色建模实践 [GPT-Niang-6.3-Model](https://github.com/YFQJA/GPT-Niang-6.3-Model)。
