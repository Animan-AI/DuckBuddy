# DuckBuddy 双机型强化学习训练包（HL-2915 3S & HD-1910 2S）

本目录包含 **HL-2915（3S）** 与 **HD-1910（2S）** 两款 DuckBuddy 机型的完整强化学习训练资产、电机动力学辨识参数（BAM）、MuJoCo 仿真评测工具，以及 `r16` 全部 **10 份实机定版 ONNX 策略** 的可复现任务配方。

> 如果你是第一次接触机器人强化学习，想先在 Windows / macOS 电脑 CPU 上体验「奖励设计 → 站立训练 → 真机部署」的入门流程，也可以直接下载首页的 [HD-1910 课堂训练包（ZIP，约 10 MB）](../site/downloads/duckbuddy-hd1910-classroom.zip)。

---

## 目录结构

| 路径 | 内容 |
| :--- | :--- |
| [`install_into_mjlab.py`](install_into_mjlab.py) | 一键安装脚本：把 HL-2915 + HD-1910 的执行器、机器人常量、MJCF、基础任务与 `r16_skills` 配方安装到 `microduck_rl` 中 |
| [`bam/`](bam/) | 飞特 `hl2915.py` / `hd1910.py` BAM 电机模型、辨识参数（`params/hl2915/`、`params/hd1910/`）与 MuJoCo 仿真回放/压测脚本 |
| [`hl2915/`](hl2915/) | 双机型基础常量（`hl2915_constants.py`、`hd1910_constants.py`）、MJCF 质量缩放器（`make_models.py`）、基础任务（`hl2915_tasks.py`）、侧向窗口奖励（`hd1910_sway_mdp.py`）与 CPU 导出脚本（`ckpt_onnx.py`） |
| [`r16_skills/`](r16_skills/) | **`r16` 全套 5+5 实机定版动作训练配方**（横移行走、步态风格、避碰/仰卧稳起、坐站、接触叼取、发力前滚翻及滚轮预研任务） |
| [`policies/`](policies/README.md) | 已训练并实机定版的 `r16` 双机型全套 10 份 ONNX 权重与历史版本 |
| [`sim_walk.py`](sim_walk.py) | 轻量本地 MuJoCo 策略回放与检查脚本 |

两款机型的 MuJoCo 仿真模型（MJCF + STL）位于仓库根目录的 [`hardware/rev-a/mjcf/`](../hardware/rev-a/mjcf/)（HL-2915 3S）与 [`hardware/rev-a/mjcf-hd1910/`](../hardware/rev-a/mjcf-hd1910/)（HD-1910 2S）。

---

## 快速开始：搭建训练环境（Linux + NVIDIA GPU）

训练基于上游 [Pollen Robotics `microduck_rl`](https://github.com/pollen-robotics/microduck_rl)（`mjlab` + `rsl_rl` + `bam`）。

### 1. 准备 `microduck_rl` 与 DuckBuddy 仓库
```bash
git clone https://github.com/pollen-robotics/microduck_rl.git
cd microduck_rl
# 按 microduck_rl README 完成 Python 虚拟环境（.venv）与 CUDA / mjlab / bam 安装
```

### 2. 一键注入 DuckBuddy 双机型训练包
在 DuckBuddy 仓库目录下执行（先 `--dry-run` 预览，再正式安装）：
```bash
python training/install_into_mjlab.py /path/to/microduck_rl --dry-run
python training/install_into_mjlab.py /path/to/microduck_rl
```

验证任务是否成功注册：
```bash
cd /path/to/microduck_rl
.venv/bin/python -c '
import mjlab_microduck
from mjlab.tasks.registry import list_tasks
tasks = [t for t in list_tasks() if "HL2915" in t or "HD1910" in t or "hd1910" in t]
print(f"Registered {len(tasks)} DuckBuddy dual-model tasks")
'
```

---

## r16 双机型 10 份实机定版策略与任务 ID 对照表

### HL-2915（3S · 腿 P10 / 颈与其余头嘴 P6 / 头俯仰 P12 / D0 / 2000 mA）

| 动作 | r16 成品 ONNX（`training/policies/`） | 对应训练任务 ID（Task ID） | 核心配方文件 |
| :--- | :--- | :--- | :--- |
| 行走 (`walk`) | `hl2915_walk_stride_style_6149.onnx` | `Mjlab-Velocity-Flat-Backlash-WideFriction-V6LP-Sym-YawDrift-LateralWindow-StrideStyle-HL2915-MicroDuck` | `r16_skills/__init__.py`, `stride_style.py` |
| 仰卧稳起 (`stand`) | `hl2915_standup_limited_10250.onnx` | `Mjlab-HL2915-D0-2A-StandUp-Limited-MicroDuck` | `r16_skills/standup_and_roll_v2.py`, `hl2915_pack.py` |
| 坐站 (`sitstand`) | `hl2915_sitstand_v4bl_3999.onnx` | `Mjlab-SitStand-Flat-Backlash-HL2915-MicroDuck` | `hl2915/hl2915_tasks.py` |
| 接触叼取 (`ground_pick`) | `hl2915_tissue_contact_8200.onnx` | `Mjlab-HL2915-D0-2A-TissuePick-Contact-MicroDuck` | `r16_skills/tissue_pick.py`, `tissue_contact.py` |
| 前滚翻 (`roulade`) | `hl2915_leg_drive_v2_13200.onnx` | `Mjlab-HL2915-D0-2A-Roulade-LegDrive-V2-MicroDuck` | `r16_skills/roulade_from_rest.py`, `roulade_leg_drive.py`, `standup_and_roll_v2.py` |

### HD-1910（2S · 腿 P8 / 双膝 P10 / 颈俯仰 P10 / 头俯仰 P8 / 其余头嘴 P5 / D0 / 1300 mA）

| 动作 | r16 成品 ONNX（`training/policies/`） | 对应训练任务 ID（Task ID） | 核心配方文件 |
| :--- | :--- | :--- | :--- |
| 行走 (`walk`) | `hd1910_walk_m6_lateral_9497.onnx` | `Mjlab-Velocity-Flat-Backlash-WideFriction-V6LP-Sym-YawDrift-LinMid-LateralWindow-M6-P5-HD1910-MicroDuck` | `r16_skills/__init__.py`, `hd1910_actuator.py` |
| 避碰起身 (`stand`) | `hd1910_standup_clearance_13995.onnx` | `Mjlab-hd1910-StandUp-FootClearance-MicroDuck`（进阶限幅版：`Mjlab-HD1910-M6-P5810-StandUp-Limited-MicroDuck`） | `r16_skills/recovery_clearance.py`, `standup_and_roll_v2.py` |
| 坐站 (`sitstand`) | `hd1910_m6_sitstand_8997.onnx` | `Mjlab-HD1910-M6-sitstand-MicroDuck` | `r16_skills/skills.py` |
| 低头叼取 (`ground_pick`) | `hd1910_m6_ground-pick_8497.onnx` | `Mjlab-HD1910-M6-ground-pick-MicroDuck` | `r16_skills/skills.py` |
| 前滚翻 (`roulade`) | `hd1910_m6_roulade_11497.onnx` | `Mjlab-HD1910-M6-roulade-MicroDuck` | `r16_skills/skills.py` |

> `r16_skills/skills.py` 同时包含 HD-1910 滚轮模式预研任务（`Mjlab-HD1910-M6-roller-{swizzle,crouch,spin,standup}-MicroDuck`）。

---

## 训练、导出 ONNX 与实机部署

### 1. 小规模冒烟验证（64 环境、5 轮）
```bash
cd /path/to/microduck_rl
./run_train.sh Mjlab-HL2915-D0-2A-StandUp-Limited-MicroDuck \
  --env.scene.num-envs 64 --agent.max-iterations 5 --agent.run-name smoke-test
```

### 2. 正式训练（2048–4096 环境）
```bash
./run_train.sh Mjlab-Velocity-Flat-Backlash-WideFriction-V6LP-Sym-YawDrift-LinMid-LateralWindow-M6-P5-HD1910-MicroDuck \
  --env.scene.num-envs 4096 --agent.max-iterations 3000 --agent.seed 42 --agent.run-name hd1910-walk
```
> 若从已有 checkpoint 续训，加上 `--agent.resume True --agent.load-run <run_dir> --agent.load-checkpoint model_XXXX.pt`。

### 3. 导出为 `robotd` 可直接加载的 ONNX（`obs[1,61] → actions[1,14]`）
```bash
.venv/bin/python scripts/export.py <TASK_ID> \
  --checkpoint-file logs/rsl_rl/<exp>/<run>/model_XXXX.pt \
  --onnx-file my_policy.onnx --num-envs 1 --device cuda:0
```
或使用本仓库的 CPU 导出工具（无需 GPU 即可导出权重）：
```bash
python training/hl2915/ckpt_onnx.py model_XXXX.pt my_policy.onnx
```

### 4. 本地 MuJoCo 仿真核验与实机替换
```bash
# 本地仿真检查步态 / 姿态是否发散
python training/sim_walk.py training/policies/hl2915_walk_stride_style_6149.onnx
```
仿真通过后，将 `.onnx` 复制到香橙派 `/home/orangepi/robot/policies/`，在 `~/robot/duck.toml`（或 `walk-hl2915.toml` / `walk-hd1910.toml`）对应槽位替换路径，卸力后执行 `systemctl --user restart robotd-dev`，在平地有人扶护条件下验证。

---

## 致谢与许可

- HD-1910 M6 电机辨识参数来自 [Luwu Dynamics `xgoduck_rl`](https://github.com/LuwuDynamics/xgoduck_rl)（见 [`training/bam/params/hd1910/LICENSE`](bam/params/hd1910/LICENSE)）。
- 电机建模框架基于 [Rhoban BAM](https://github.com/Rhoban/bam)，强化学习环境基于 [Pollen Robotics `microduck_rl`](https://github.com/pollen-robotics/microduck_rl)。
