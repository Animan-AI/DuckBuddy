# DuckBuddy Orange Pi Zero 3W 系统镜像 r16

> 适用主板：Orange Pi Zero 3W（Debian Trixie ARM64）  
> 默认出厂机型：**HD-1910（2S）**，通过 `duck-model hl2915`（或装机工作台「总览 → 整机机型」）一键切换 **HL-2915（3S）**。

## 内置模型与实测参数

全套 10 份实机定版 ONNX 权重均已收录在仓库 [`training/policies/`](../../../training/policies/) 目录：

| 动作 / 配置项 | HD-1910（2S，默认） | HL-2915（3S，`duck-model hl2915`） |
| :--- | :--- | :--- |
| 行走 (`walk`) | [`hd1910_walk_m6_lateral_9497.onnx`](../../../training/policies/hd1910_walk_m6_lateral_9497.onnx) | [`hl2915_walk_stride_style_6149.onnx`](../../../training/policies/hl2915_walk_stride_style_6149.onnx) |
| 仰卧 / 摔倒起立 (`stand`) | [`hd1910_standup_clearance_13995.onnx`](../../../training/policies/hd1910_standup_clearance_13995.onnx) | [`hl2915_standup_limited_10250.onnx`](../../../training/policies/hl2915_standup_limited_10250.onnx) |
| 坐站切换 (`sitstand`) | [`hd1910_m6_sitstand_8997.onnx`](../../../training/policies/hd1910_m6_sitstand_8997.onnx) | [`hl2915_sitstand_v4bl_3999.onnx`](../../../training/policies/hl2915_sitstand_v4bl_3999.onnx) |
| 弯腰拾物 (`ground_pick`) | [`hd1910_m6_ground-pick_8497.onnx`](../../../training/policies/hd1910_m6_ground-pick_8497.onnx) | [`hl2915_tissue_contact_8200.onnx`](../../../training/policies/hl2915_tissue_contact_8200.onnx)（`feedback_recovery=true`, `mouth_enabled=true`, `use_closed_stop=false`） |
| 侧滚翻滚 (`roulade`) | [`hd1910_m6_roulade_11497.onnx`](../../../training/policies/hd1910_m6_roulade_11497.onnx)（`3.0s`） | [`hl2915_leg_drive_v2_13200.onnx`](../../../training/policies/hl2915_leg_drive_v2_13200.onnx)（`roulade_contract="stateless"`, `2.2s`） |
| 舵机刚度与限流 | 腿 `P8` / 双膝 `P10` / 颈俯仰 `P10` / 头俯仰 `P8` / 其余头嘴 `P5` / `D0` · `1300 mA`（`0.65 mA/格`） | 腿 `P10` / 颈与其余头嘴 `P6` / 头俯仰 `P12` / `D0` · `2000 mA`（`6.5 mA/格`） |
| 航向保持 | `heading_hold_gain = 0.0` | `heading_hold_gain = 0.5`（`deadband = 5°`） |

## 本目录脚本说明

- `build-r16-from-r15.sh`：在 Linux / WSL 环境下基于 r15 镜像离线构建 r16 完整 `.img`，内置 5 项门禁校验（`robotd` 与全套 ONNX SHA-256、静态脱敏检查、`duck-model` 双机型往返、ARM64 QEMU `robotd --fake` 5+5 策略加载测试、`e2fsck -fn`）。
- `pack-r16-upgrade.sh`：打包 9.3 MB 老卡无损升级包 `duckbuddy-r16-upgrade.tar.gz`（含统一 `robotd`、双机型全部策略、4 栏控制台 `duckconsole.py` 与 `vision_console.py`、`duck-model` 及 `upgrade-to-r16.sh`）。
- `upgrade-to-r16.sh`：在已运行 r9–r15 的香橙派上执行原地无损升级，自动保留 `/home/orangepi/robot/config.toml` 中的零位标定与 Wi‑Fi 配置，并自动迁移旧版 `duckweb.py` / `visiond.py` 服务单元。

## 老卡无损升级命令（r9–r15 → r16）

从 [GitHub Release `opi-image-r16`](https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r16) 下载 `duckbuddy-r16-upgrade.tar.gz`：

```bash
scp duckbuddy-r16-upgrade.tar.gz orangepi@<鸭子IP>:/tmp/
ssh orangepi@<鸭子IP> 'mkdir -p /tmp/r16-up && tar -xzf /tmp/duckbuddy-r16-upgrade.tar.gz -C /tmp/r16-up && sudo bash /tmp/r16-up/upgrade-to-r16.sh'
```

## 发行产物 SHA-256 校验

| 文件 | SHA-256 |
| :--- | :--- |
| `DuckBuddy-opizero3w-trixie-r16-console.7z` | `42c1273b6cb42ee8a3aa7da4ee90603262f528911ee8616fad05eee57cb9c651` |
| `DuckBuddy-opizero3w-trixie-r16-console.img` | `511061bcffdc6920448a323c97d10004a894ed42fb73430b7820f76b609e042a` |
| `duckbuddy-r16-upgrade.tar.gz` | `8a6e0238c2fbfd05e28e71cf1c91795ac1091b2ba872a200f98ea98b55c27a10` |
| `robotd`（内置统一 AArch64 二进制） | `806cf83e2345cfeedfd17db786bfd4d99b330a6b33bede8b1ec05c4f5f69f376` |
