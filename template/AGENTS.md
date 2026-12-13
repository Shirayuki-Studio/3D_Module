# Codex 3D 参数化角色建模项目规范（AGENTS.md）

本项目基于 `D:\Tools\codex-3d-kit` 创建。所有建模修改必须遵守以下约定、命令与迭代闭环。

## 1. 坐标系与尺寸约定（务必先对齐参考图）

- **草图空间**：直接对齐 `assets/reference.*` 正面立绘的像素比例（默认画布高度 `canvas_height = 1008.0`，地面 `floor_y = 998.0`，缩放 `meter_scale = 0.0018`）：
  - `X`：向右为正，向左为负（左右对称使用 `SIDES = (-1.0, 1.0)`）
  - `Y`：向下为正（头顶约 `46~60`，下巴约 `170`，肩约 `215`，腰约 `360`，脚底严格落于 `floor_y`）
  - `Z`：朝向观众为正，背面为负
- 导出时 `bake.py` 自动转为 glTF 2.0 标准 Y-up 米制坐标，并烘焙顶点色与 AO。
- 所有可调全局参数集中在 `config.json`（材质表、AO 采样数、检查阈值、8 个预设相机机位）。

## 2. 标准命令与参数

统一使用共用 Python 环境执行（带 `-I`）：

```powershell
# 1) 快速迭代（0 方向 AO + 自动几何质检）
D:\Tools\venv\Scripts\python.exe -I src\build.py

# 2) 快速迭代 + 渲染指定特写视角（供视觉审图）
D:\Tools\venv\Scripts\python.exe -I src\build.py --render --views face,face_side

# 3) 阶段检查（36 方向中等 AO + 全套三视图）
D:\Tools\venv\Scripts\python.exe -I src\build.py --medium --render --views front,side,back,face,turnaround

# 4) 最终成图（144 方向高精度 AO + 质检 + 全视角渲染）
D:\Tools\venv\Scripts\python.exe -I src\build.py --final --render --views front,side,back,three_quarter,face,face_side,hand,feet,turnaround

# 5) 单独运行质检或单独重拍（支持 --mode toon|clay|wire）
D:\Tools\venv\Scripts\python.exe -I src\check.py
D:\Tools\venv\Scripts\python.exe -I src\render_views.py --views turnaround,face --mode clay
```

## 3. 造型与材质规则

1. **禁止基础几何体硬拼**：不要拿低分段球体/圆柱体堆砌人体或服饰；统一使用 `src/form.py` 中的 `grid()`、`loft()`、`sections()`、`sweep()`、`torus()`、`band()`，并用 `bell()`、`smooth()` 叠加解剖起伏与衣褶。
2. **分模块开发**：
   - `src/parts/head.py`（`01_Head`）：高密度头部曲面（建议 `>= 120×120`）+ 高斯五官雕刻 + 顶点色腮红/唇色/眼妆 + 眼球高光。
   - `src/parts/hair.py`（`02_Hair`）：使用 `sweep("hair", ..., with_uv=True)` 分层构建刘海、鬓角、后发与呆毛；`hair` 材质会自动驱动各向异性“天使环”高光。
   - `src/parts/body.py`（`03_Body`）：颈、胸、腰、胯、双臂截面放样。
   - `src/parts/hands.py`（`04_Hands`）：掌部与五指必须构成**闭合、法线一致的流形壳**（`check.py` 会自动执行流形边界检测）。
   - `src/parts/legs.py`（`05_Legs`）：腿部与鞋履，左右脚底最低点必须精确贴合 `config.json` 中的 `floor_y`（误差 `<= 3mm`）。
   - `src/parts/outfit.py`（`06_Outfit`）：分层服装（内衬、主体、裙摆波浪褶皱、袖口、领结），避免与身体穿模。
   - `src/parts/accessories.py`（`07_Accessories`）：金属饰品（`silver`/`gold`）、宝石（`gem`）、角/翼/尾等特征件。
3. **颜色与阴影**：无外部贴图，所有渐变、腮红、阴影层次均通过 `col` 函数写入顶点色，再由 `bake.py` 的多方向 AO 烘焙增强立体感。
4. **严禁提前分心做外围工程**：在静态展示模型的比例、面部颜值、发束层次与服饰精雕全部通过目视验收前，**禁止**编写骨骼绑定（rigging）、表情形态键、Blender `.blend` 场景脚本或额外独立 HTML 对比页；把全部迭代步数集中在静态精模本身。
5. **二次元面部柔光与防瑕疵红线**：
   - **禁止硬阴影劈脸**：不要修改 `viewer/render.js` 引入写实硬光或高对比二分阴影把脸和金发劈成阴阳两半；脸部阴影必须柔和过渡，必要时对面部法线做球面混合柔化。
   - **禁止悬空飞线与圆蛋后脑**：每次渲染 `face` 与 `face_side` 时必须逐像素排查耳侧/刘海是否有漂浮细丝，后脑勺必须有多层发片轮廓，不能融成光滑圆球。
   - **自然展示体态与鞋履**：除非用户要求标准 T-pose/A-pose，否则双臂微曲自然下垂、手指微蜷、腰腿比例修长；战靴/高跟鞋保持修长鞋头，避免圆头敦实感。

## 4. 强制视觉闭环工作流（不要跳过）

每次建模或修改必须严格按以下闭环迭代，直到通过：

1. **读参考图并定刻度（动态 CG 必须先做透视校正）**：先查看 `assets/reference.*`，记录头顶、眉眼、下巴、肩宽、腰线、裙摆、膝盖、鞋底的映射，更新 `config.json`。若参考图是仰拍/广角/动态战斗 CG（非正立面三视图），**严禁直接按截屏像素硬套**，必须先换算成标准静姿设计比例表（明确头身比、窄腰长腿、鞋跟高度、狭长/圆润眼型与气质）。
2. **大形体白模对齐**：先粗建全身轮廓，运行 `build.py --render --views turnaround --mode clay`，打开 `renders/turnaround.png` 核对头身比、侧面厚度（S 曲线、胸腰臀比例）与剪影。
3. **逐部位精修（每次只攻 1~2 个模块）**：
   - 顺序：`01_Head` → `02_Hair` → `03_Body` & `05_Legs` → `06_Outfit` → `04_Hands` → `07_Accessories`。
   - **每改完一个模块**：运行 `build.py --render --views <对应特写机位>`，**必须读取 `renders/*.png` 亲自目视检查**，列出具体缺陷（穿模、比例偏大/偏小、法线折痕、剪影不对）并继续修，直到该模块与参考图吻合。
4. **最终烘焙与全检**：全部模块达标后运行 `build.py --final --render`，确保 `check.py` 全部 PASS，并终审 `renders/turnaround.png`、`renders/face.png`、`renders/hand.png`、`renders/feet.png`。
