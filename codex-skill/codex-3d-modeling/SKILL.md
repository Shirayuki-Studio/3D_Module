---
name: codex-3d-modeling
description: Parametric high-detail 3D anime/character modeling workflow using D:\Tools\codex-3d-kit (Python + NumPy parametric sculpting, 144-direction depth-buffer AO baking, glTF 2.0 export, automated topology/ground checks, and Chrome headless multi-view visual inspection loop). Use whenever the user asks to create, sculpt, refine, or build a 3D character model (.glb) from reference art or a design brief.
---

# Codex 3D Parametric Modeling Workflow

When asked to build or refine a 3D character model, use the toolkit at `D:\Tools\codex-3d-kit` and the shared Python environment `D:\Tools\venv\Scripts\python.exe`.

## 1. Initialize a New Project (Never create projects inside `D:\Tools`)

```powershell
D:\Tools\venv\Scripts\python.exe -I D:\Tools\codex-3d-kit\scripts\init_project.py "<project_dir>" --name "<character_name>" --ref "<optional_reference_image>"
```

After initialization, read the generated `<project_dir>\AGENTS.md` and `<project_dir>\config.json`.

## 2. Core Build, Check, and Visual-Loop Commands

Run inside `<project_dir>`:

| Stage | Command |
| --- | --- |
| Fast iteration + check | `D:\Tools\venv\Scripts\python.exe -I src\build.py` |
| Targeted visual check | `D:\Tools\venv\Scripts\python.exe -I src\build.py --render --views face,face_side` |
| Clay silhouette turnaround | `D:\Tools\venv\Scripts\python.exe -I src\build.py --render --views turnaround --mode clay` |
| Medium AO check (36 dirs) | `D:\Tools\venv\Scripts\python.exe -I src\build.py --medium --render --views front,side,back,face,turnaround` |
| Final delivery (144 dirs) | `D:\Tools\venv\Scripts\python.exe -I src\build.py --final --render --views front,side,back,three_quarter,face,face_side,hand,feet,turnaround` |
| Standalone check | `D:\Tools\venv\Scripts\python.exe -I src\check.py` |

## 3. Mandatory Iterative Loop

1. **Measure reference art first**: Inspect `assets/reference.*` and map key vertical landmarks onto drafting space (`canvas_height=1008`, `floor_y=998`, `meter_scale=0.0018`).
2. **Silhouette before detail**: Lock proportions in clay mode (`renders/turnaround.png`) before adding fine hair locks, folds, and jewelry.
3. **One module at a time**: Edit `src/parts/head.py`, `hair.py`, `body.py`, `hands.py`, `legs.py`, `outfit.py`, `accessories.py` sequentially.
4. **Always inspect rendered PNGs**: After every module change, render the relevant views and visually compare `renders/*.png` against `assets/reference.*`. Fix clipping, proportions, seam creases, and silhouette errors before moving on.
5. **Respect automated checks**:
   - `hair` material must emit strand UV (`sweep("hair", ..., with_uv=True)`).
   - `04_Hands` must be closed orientable manifold shells.
   - `05_Legs` left and right soles must contact `floor_y` within tolerance.
6. **Final bake**: Run `--final --render` (144-direction AO) and verify all checks pass and all final renders look clean.
