<h1 align="center">DuckBuddy</h1>

<p align="center"><b>An open-source embodied AI robot duck — it walks, hears, sees, and has a life of its own.</b></p>

<p align="center">一只基于开源硬件、能走能跑，并逐步融合语音、视觉和自主行为的小型具身智能机器人。</p>

<p align="center">🦆 <b>让 DuckBuddy 成为你真正的生活伙伴鸭。</b> <i>Your real-life buddy duck.</i></p>

<p align="center">
<a href="https://github.com/Animan-AI/DuckBuddy/actions/workflows/ci.yml"><img src="https://github.com/Animan-AI/DuckBuddy/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
<img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="Apache-2.0">
<img src="https://img.shields.io/badge/board-Orange%20Pi%20Zero%203W-orange" alt="Orange Pi Zero 3W">
<img src="https://img.shields.io/badge/servos-HL--2915%20(3S)%20%7C%20HD--1910%20(2S)-green" alt="Feetech HL-2915 / HD-1910">
</p>

<p align="center">🌐 <a href="https://animan-ai.github.io/DuckBuddy/"><b>项目主页</b></a> · <a href="https://animan-ai.github.io/DuckBuddy/bom.html">物料清单</a> · <a href="https://animan-ai.github.io/DuckBuddy/assembly.html">组装说明</a> · <a href="https://animan-ai.github.io/DuckBuddy/tutorial.html">新手教程</a> · <a href="docs/robot/GETTING-STARTED-CN.md">开机、充电与使用</a> · <a href="https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r16">r16 系统镜像</a> · <a href="https://github.com/Animan-AI/DuckBuddy/tree/main/deploy/opi-image/r16">复现与升级 r16</a> · <a href="https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r14">r14 归档</a></p>

<p align="center"><b>从零装机与调试手册（r16 双机型，61 页）</b> · <a href="https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/site/downloads/duckbuddy-r16-assembly-guide.pdf">下载 PDF</a> · <a href="https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/site/downloads/duckbuddy-r16-assembly-guide.docx">下载可编辑 Word</a></p>

<p align="center">中文 | <a href="README-EN.md">English</a></p>

https://github.com/user-attachments/assets/7dd5c290-7b48-4f87-a991-7aab6c25632f

<p align="center"><sub>用语音说一串指令，它连续完成几个动作（2026-10-17 实机录制，有声音，点开后取消静音）。</sub></p>

<details>
<summary>📱 在 GitHub App 里看不到视频？点这里看动图</summary>

<p align="center"><img src="docs/media/demo.gif" width="480" alt="演示动图（3 倍速）"></p>

<p align="center"><sub>3 倍速动图，没有声音。完整视频：<a href="https://github.com/Animan-AI/DuckBuddy/raw/main/docs/media/demo.mp4">下载 demo.mp4</a>（5.7 MB），或用浏览器打开本页。</sub></p>

</details>

我们想做的不只是"又一只机器鸭"，而是把**运动、环境感知、语音交互和生命层**整合成一个**可复刻、可改进**的开源系统：全部跑在机器人自己身上，不依赖手机或云端。

<sub>DuckBuddy 基于 [Pollen Robotics 的 Microduck](https://github.com/pollen-robotics/microduck)，是独立的社区项目，**不隶属于 Pollen Robotics，也未获其背书**，详见 [NOTICE](NOTICE)。</sub>

## What makes DuckBuddy special? · 它特别在哪

- 🦆 **双机型全套运动**：支持 **HL-2915（3S）** 与 **HD-1910（2S）** 两款飞特总线舵机，均已实机跑通「**行走、仰卧/趴地防碰起身、坐下/站起、低头接触叼取、前滚翻**」5 项完整动作；50 Hz 控制环支持站立 1:1 直驱头部、坐姿深睡分步卸力防后仰，以及摔倒、过热、低电量、失联保护
- 🕹️ **全新 4 栏网页控制台（`:8088`）**：手机/电脑浏览器直接打开，集成行走摇杆 + 紫色纯转头视角摇杆、16 种表情与鸭语音效、摄像头实时预览与高清拍照、15 颗舵机逐个状态监控，以及可视化人设与多云端大模型/TTS 配置
- 👂 **声音感知**：离线语音识别（SenseVoice），降噪和人声检测；头上两个麦克风判断声音从哪边来，叫它一声会转头看你
- 👀 **视觉**：看人脸、注意到动的东西并自然转头；支持手机热点配网与扫码连 Wi-Fi；"看看这是什么"（联网时由多模态大模型回答）
- 🧭 **自主行为与生命层**：支持连续语音指令执行；有需求和情绪，会累、会休息并自动管理舵机散热预算；支持“鸭语”与人声一键切换，名字与性格可在网页人设页即时定制

## Architecture · 系统架构

一张图看懂各部分怎么配合：**感知**（声音、视觉、距离）把事件交给**生命层** lifed，lifed 决定看哪里、做什么、说什么，再把意图交给唯一直接驱动舵机的 **robotd**；手柄的优先级高于 lifed；联网时，lifed 通过 frp 隧道向**大脑服务器**（多模态大模型）提问，离线时由自带的"小脑"回答。所有服务都在 Orange Pi 上独立运行，通过本机 Unix socket 交换 JSON 消息。

<p align="center"><img src="docs/media/arch-software-zh.png" width="900" alt="软件架构"></p>

<details>
<summary>开发者版：可编辑的 Mermaid 图</summary>

```mermaid
flowchart TB
  subgraph ROBOT["机器人上 · Orange Pi（Linux）"]
    subgraph SENSE["感知"]
      VOICED["voiced · Python<br/>降噪 · VAD · SenseVoice 离线识别<br/>双麦听声辨向"]
      VISIOND["visiond · Python + duckcam<br/>看脸 YuNet · 运动 · 扫码连网 · 拍照"]
      TOFD["tofd · Rust<br/>8×8 测距"]
    end
    LIFED["lifed · Python · 生命层<br/>状态机 · 需求与情绪 · 注意力<br/>任务层 · 离线小脑 · 头部动作 · 人声提示"]
    PERSONA[("人设 JSON<br/>名字 · 性格 · 声音")]
    DUCKWEB["duckweb · Python<br/>手机网页 :8088"]
    PADD["padd · Rust<br/>Xbox 手柄"]
    ROBOTD["robotd · Rust · 50 Hz<br/>ONNX 策略：走 · 站起 · 坐下 · 滚翻<br/>安全：摔倒 · 温度 · 电池 · 失联停"]
  end
  HW["舵机 × 15 · IMU · 喇叭"]
  BRAIN["duckbrain · GPU 服务器（可选）<br/>多模态大模型：对话 · 看图 · 判断"]
  TRAIN["训练 · GPU<br/>mjlab · BAM 执行器辨识"]

  VOICED -- "呼唤 / 说话（带方向）" --> LIFED
  VISIOND -- "人脸 · 运动 · 二维码" --> LIFED
  TOFD -- "前方距离" --> LIFED
  TOFD -- "有人靠近" --> VISIOND
  LIFED -- "看一会儿 · 扫码 · 拍照" --> VISIOND
  PERSONA -.-> VOICED
  PERSONA -.-> LIFED
  DUCKWEB <-- "状态 · 音量 · 任务" --> LIFED
  LIFED -- "JSON-RPC：走 · 动作 · 头 · 叫声 · 休息" --> ROBOTD
  ROBOTD -- "姿态 · 温度 · 电量 · 里程计" --> LIFED
  PADD -- "JSON-RPC：遥控" --> ROBOTD
  ROBOTD -- "飞特总线 · 500 kbps" --> HW
  LIFED <-. "frp 隧道：对话 · 看图" .-> BRAIN
  PERSONA -.-> BRAIN
  TRAIN -. "ONNX 策略" .-> ROBOTD
```

</details>

## Hardware & Software · 软硬件

### 硬件一览

|  | Microduck 原版 | DuckBuddy |
|---|---|---|
| 主控 | Radxa Zero 3W（RK3566，1 GB） | **Orange Pi Zero 3W**（全志 A733：2×A76 + 6×A55，4 GB，3 TOPS NPU） |
| 舵机 | 15 × Dynamixel XL330（2S） | 15 × **飞特 HL-2915**（3S）或 15 × **飞特 HD-1910**（2S），双机型均已实机支持 |
| 扩展板 | Pollen 的 HAT | 我们的 **HAT**（音频 codec、双麦、喇叭功放、ToF、5 V 电源、舵机总线）和 **PDB/IMU**（配电 + 挂在舵机总线上的 IMU） |
| 传感器 | IMU | IMU、双麦克风、IMX219 摄像头、8×8 ToF 测距 |
| 策略 | Pollen 的 | 按 HL-2915 与 HD-1910 **双机型分别重新训练**（各含 5 项动作），见 `training/` |
| 行为 | 手柄或 App 控制 | 机器人上的**生命层**，见 `tools/lifed` |

电池接在躯干里的 PDB/IMU 板上，分三路供电，每路都带电源和舵机总线：左腿、右腿、头部。HAT 和 Orange Pi 叠在一起装在头里：HAT 把电池电压降成 5 V 给 Orange Pi，把串口接到舵机总线上，并负责声音（两个麦克风进、一个喇叭出）。15 个舵机和 IMU 共用同一条总线。

<p align="center"><img src="docs/media/arch-hardware-zh.png" width="900" alt="硬件架构"></p>

<details>
<summary>开发者版：可编辑的 Mermaid 图</summary>

```mermaid
flowchart LR
  BAT["电池 3S<br/>LiPo / LiHV"] --> PROT
  subgraph PDB["PDB/IMU 板 · 躯干"]
    PROT["TVS + 各路保险丝"]
    IMU["IMU<br/>STM32G031 + LSM6DSV16X<br/>挂在总线上 · ID 200"]
  end
  PROT -- "J4 · 电源 + 总线" --> LLEG["左腿<br/>5 × HL-2915"]
  PROT -- "J6 · 电源 + 总线" --> RLEG["右腿<br/>5 × HL-2915"]
  PROT --- IMU
  PROT == "J5 ⇄ J2 · 电源 + 总线" ==> PWR
  subgraph HEAD["头部"]
    subgraph HAT["HAT 板"]
      PWR["防反接 · 软启动<br/>5 V 降压 LMR51450"]
      XCV["半双工总线收发"]
      CODEC["音频 codec<br/>TLV320AIC3104"]
      AMP["功放<br/>TPA2005D1"]
    end
    OPI["Orange Pi Zero 3W<br/>全志 A733 · 4 GB · NPU 3 TOPS"]
    HSERVO["头部 5 × HL-2915<br/>脖子 · 头 · 嘴"]
    MIC["麦克风 × 2<br/>左 / 右"]
    SPK["喇叭"]
    TOF["ToF 8×8<br/>VL53L5CX"]
    CAM["摄像头<br/>IMX219"]
  end
  PWR -- "5 V" --> OPI
  OPI -- "UART7 · 500 kbps" --> XCV
  XCV -- "舵机总线" --> HSERVO
  XCV -. "总线数据 · 经 J2/J5" .-> PROT
  OPI -- "I2S" --> CODEC
  OPI -- "I²C" --> CODEC
  OPI -- "I²C" --> TOF
  CAM -- "MIPI CSI" --> OPI
  MIC --> CODEC
  CODEC --> AMP --> SPK
  OPI -. "Wi-Fi / 蓝牙" .-> EXT["手机网页 · Xbox 手柄<br/>大脑服务器（可选）"]
```

</details>

我们自己设计的两块板，HAT 和 PDB/IMU：

<p align="center"><img src="docs/media/boards-zh.png" width="900" alt="HAT + PDB/IMU 的设计亮点"></p>

**两块板的连接线**用 PH2.0 3P 双头反向线（300 mm），从 PDB J5 接到 HAT J2。插电前按[接线图](https://animan-ai.github.io/DuckBuddy/assembly.html#pdb-hat-wiring)核对三根线。

### 软件栈

| 服务 | 语言 | 做什么 |
|---|---|---|
| `robotd` | Rust | 50 Hz 控制环，统一驱动 HL-2915 / HD-1910 双机型与 5 项 ONNX 策略；支持分关节 Kp 覆盖、站立直驱头部、护腿前滚翻交接、坐姿深睡分步卸力与电池/温控/摔倒保护 |
| `lifed` | Python | 生命层：状态机、需求与情绪、注意力、任务层、离线小脑、头部动作 |
| `voiced` | Python | 降噪、人声检测、离线识别（SenseVoice）、双麦听声辨向 |
| `visiond` | Python | 摄像头（`vision_console.py`）：人脸（YuNet）、运动检测、扫码连网、网页实时图传与高清拍照 |
| `tofd` | Rust | 8×8 ToF 测距：前方距离、有人靠近 |
| `padd` | Rust | Xbox 手柄（蓝牙），优先级高于 lifed |
| `duckweb` | Python | 新版 4 栏网页控制台（`:8088`，`duckconsole.py`）：行走/紫色头部双摇杆、16 种表情、AI 对话、15 舵机监控、人设与大模型配置 |
| `duckbrain` | Python | 联网大脑：兼容 OpenAI 接口的云端/本地多模态大模型（内置智谱、千问、火山方舟、DeepSeek、OpenRouter 与多 TTS 预设），支持动态人设实时生效 |
| `persona` | JSON | 人设：名字、性格、说话方式，可在网页配置页直接编辑，与代码隔离 |

### 已验证的平台

| 组合 | 状态 |
|---|---|
| Orange Pi Zero 3W 4 GB + 15 × HL-2915 + 3S 电池（LiPo 1500 mAh / LiHV 2800 mAh） | ✅ 整机实机定版（行走 `6149` / 仰卧稳起 `10250` / 坐站 `3999` / 接触叼取 `8200` / 前滚翻 `13200`，含 `head_pitch=12` 抗下垂） |
| Orange Pi Zero 3W 4 GB + 15 × HD-1910 + 2S 电池（满充 8.4 V） | ✅ 整机实机定版，r16 出厂默认机型（行走 `9497` / 避碰起身 `13995` / 坐站 `8997` / 低头叼取 `8497` / 前滚翻 `11497`） |
| Microduck 原版（Radxa Zero 3W + Dynamixel XL330） | ⚪ Dynamixel 总线驱动未改动，我们没有实机测过 |

### 开发进度

| 时间 | 完成的事 |
|---|---|
| 2026-08 | 基于 Microduck 起步，整理原版硬件和软件 |
| 2026-09 | 设计 HAT（R3E）和 PDB/IMU（R2f），打板、焊接 |
| 2026-10 | 完成飞特 HL-2915（3S）驱动、IMU 固件、BAM 辨识与走路/起身/坐站训练；上线蓝牙手柄、生命层、离线语音识别、双麦辨向、扫码连网、电池识别与开源发布；启动 HD-1910（2S）平台适配 |
| 2026-11 | 打通 **HD-1910（2S）** 全套实机运行（0.65 mA/格标定、分关节 PD、行走/避碰起身/坐站/叼取/前滚翻）；上线**手机热点配网**、**装机网页工作台（`tools/bringup`）** 一站式切机型/批量改 ID/硬件 2048 中位标定/体检，以及 **HD-1910 课堂训练包** |
| 2026-12 | 发布 **`r16` 双机型完整镜像与 `r9–r15` 免重标无损升级包**：上线全新 **4 栏网页控制台（`:8088`）**（紫色纯转头摇杆、16 种表情、摄像头实时图传与拍照、15 舵机监控、在线人设与大模型配置）；统一双机型 ARM64 `robotd`（站立 1:1 直驱头部、坐姿深睡分步卸力防后仰、护腿前滚翻交接）；**HL-2915 实机定版**仰卧稳起 `10250`、接触版低头叼取 `8200`、前滚翻 `13200` 与 `head_pitch=12` 抗下垂参数 |

| 方向 | 内容 | 状态 |
|---|---|---|
| 双机型 5 项动作 | HL-2915（3S）与 HD-1910（2S）行走、仰卧/避碰起身、坐站、低头叼取、前滚翻全套实机定版 | ✅ 已完成 |
| 网页控制台与工作台 | 4 栏网页控制台（`:8088`）、装机工作台、热点配网与 `r9–r15` 无损就地升级 | ✅ 已完成 |
| 全向行走微调 | HL-2915 `P10/D0` 低速后退与纯左右横移续训优化 | 🚧 进行中 |
| 轮滑模式 | HD-1910 轮滑四项动作实机滑行验证，HL-2915 轮滑专训排期 | 🚧 进行中 |
| 空间感知与自主导航 | 结合摄像头、8×8 ToF 与视觉里程计实现避障与房间级导航 | 🚧 研发中 |
| NPU 与端侧多模态 | 利用 A733 NPU 做本地目标检测与离线视觉理解 | 📋 计划 |
| 语音增强 | 唤醒词、嘈杂环境抗噪与双麦波束成形 | 📋 计划 |
| 英文文档 | 持续补齐英文教程与开发文档 | 📋 计划 |

## Build Your Own DuckBuddy · 做一只你自己的鸭子

| 步骤 | 资料 | 状态 |
|---|---|---|
| 1. 准备零件 | 见下方零件清单与[项目主页物料清单](https://animan-ai.github.io/DuckBuddy/bom.html) | ✅ |
| 2. 3D 打印 | [hardware/print](hardware/print/README.md)：拓竹工程 `DuckBuddy.3mf`，6 个打印盘，PETG + TPU，参数已设好 | ✅ |
| 3. 扩展板 | 接口（引脚、电源、总线）：[docs/hardware/INTERFACE-CN.md](docs/hardware/INTERFACE-CN.md)。PCB 设计文件不公开；可以向维护者购买焊好的板（进群联系），也可以按接口自己设计 | ✅ 接口 |
| 4. 烧录 IMU 固件 | [firmware/imu-feetech](firmware/imu-feetech/README.md)：ST-Link 接 PDB 的 J2，`probe-rs` 一条命令烧录（也支持在工作台烧录） | ✅ |
| 5. 烧录主控镜像 / 无损升级 | 直接烧录 [r16 完整镜像](https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r16)（支持手机热点配网与一键切机型）；已标定的 r9–r15 老卡可用 `duckbuddy-r16-upgrade.tar.gz` 免重标无损就地升级 | ✅ |
| 6. 舵机、零位、整机测试 | [tools/bringup](tools/bringup/README.md)：电脑上开的网页工作台——机型切换、批量改 ID、乱序映射、硬件 2048 零位标定、手柄配对与 6 项整机体检 | ✅ |
| 7. 策略 | HL-2915 / HD-1910 双机型 5+5 实机定版策略已内置镜像，源码与训练见 [training](training) | ✅ |
| 8. 给它一个性格 | 在网页控制台「系统配置」页直接可视化定制名字、角色与大模型，或编辑 [tools/persona](tools/persona/README.md) 人设 JSON | ✅ |
| 9. 组装与新手教程 | 完整图文组装说明、新手教程与常见问题见[项目主页](https://animan-ai.github.io/DuckBuddy/tutorial.html) | ✅ |

### 零件清单

| 零件 | 数量 | 说明 |
|---|---|---|
| 飞特 HL-2915 / HD-1910 舵机 | 15 | 3S 版用 HL-2915，2S 版用 HD-1910（r16 默认）；腿 2 × 5，头部 5（脖子、头、嘴），M2×6 自攻螺丝 |
| Orange Pi Zero 3W | 1 | 建议 4 GB 版本 |
| HAT 扩展板 | 1 | 装在头里，和 Orange Pi 叠装 |
| PDB/IMU 板 | 1 | 装在躯干里 |
| IMX219 摄像头模组 | 1 | MIPI CSI，装在前脸 |
| 8×8 ToF 模块（VL53L7CX / VL53L5CX） | 1 | 装在前脸 |
| 小喇叭 | 1 | 接 HAT 的功放 |
| 3S / 2S 电池 | 1 | HL-2915 配 3S（LiPo / LiHV），HD-1910 配普通 2S LiPo（满充 8.4 V）；robotd 自动识别 |
| PETG、TPU 耗材 | 适量 | TPU 用于脚底、软嘴等软零件 |
| Xbox 手柄 | 1 | 可选，蓝牙遥控 |

### 常见问题

- **2S 还是 3S？** HL-2915 用 3S。HD-1910 用 2S，HAT 只需换一颗电阻（R11），其它通用。robotd 开机时会识别电池节数和类型，和配置不符就拒绝上电。
- **舵机通电了但不动？** 飞特 HLS 舵机的"目标电流"和"运行速度"为 0 时不会动。robotd 启动时会自动写好，自己写测试脚本时要记得设置。
- **走一会儿就不听摇杆了？** 多半是头部舵机过热保护。头里散热有限，生命层会按温度预算让它少动、多休息。
- **原版 Microduck 能用这套软件吗？** 软件上兼容，Dynamixel 总线驱动没有改动，但我们没有在原版硬件上实测过。

## Join the Community · 加入我们

欢迎提 [Issue](https://github.com/Animan-AI/DuckBuddy/issues) 和 Pull Request，编译和测试见 [CONTRIBUTING.md](CONTRIBUTING.md)。特别欢迎一起做的方向：

- HL-2915 / HD-1910 新动作策略与轮滑模式实机调优；
- 用 A733 NPU 做本地物体检测与端侧多模态理解；
- 视觉里程计、ToF 避障与房间级自主导航；
- 英文文档翻译与社区玩法扩展。

<details>
<summary>仓库结构</summary>

| 路径 | 内容 |
|---|---|
| `robotd`、`duck-control`、`kinematics`、`padd`、`robotctl` 等 | Rust 工作区（来自 Microduck，有扩展） |
| `tools/` | Python 服务：`lifed`、`voiced`、`visiond`、`duckweb`、`duckbrain`、`persona`，装机工作台 `bringup`，以及实机测试脚本 |
| `firmware/imu-feetech` | IMU 板固件（STM32G031 + LSM6DSV16X，走飞特协议） |
| `training/` | **HL-2915（3S）与 HD-1910（2S）双机型完整训练包**（[`training/README.md`](training/README.md)）：`mjlab` 一键安装脚本、BAM 电机辨识参数、r16 全套 10 项动作配方与成品 ONNX 权重 |
| `hardware/` | 打印工程（`hardware/print`）、训练用的机器人模型（`hardware/rev-a/mjcf`）、[小黑 HD-1910 仿真模型](hardware/rev-a/mjcf-hd1910/) |
| `docs/` | 硬件接口（`docs/hardware`），以及 Microduck 原有的设计文档和使用说明 |

</details>

玩法、组装、调试、训练，都欢迎进群聊。1 群已满，请扫码加入 2 群：

<p align="center"><img src="docs/media/wechat-group-2.png" width="280" alt="DuckBuddy 交流群 2 微信二维码"></p>

二维码有效期见图片。过期后可在 [GitHub Issues](https://github.com/Animan-AI/DuckBuddy/issues) 留言提醒更新。

---

<sub>许可证：软件 Apache-2.0（与 Microduck 相同），文档 CC-BY-4.0；部分组件有各自的许可证，见 [NOTICE](NOTICE)。</sub>
