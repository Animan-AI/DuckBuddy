<p align="center">
  <a href="https://animan-ai.github.io/DuckBuddy/film/"><picture>
    <source media="(max-width: 560px)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/film/cover-mob.jpg">
    <img src="docs/media/film/cover.jpg" width="100%" alt="DuckBuddy 开源双足机器鸭｜播放首支正式宣传片《从一束电流到第一步》，1 分 57 秒">
  </picture></a>
</p>

<p align="center">
  <a href="https://animan-ai.github.io/DuckBuddy/film/"><b>看正片</b></a> · <a href="https://animan-ai.github.io/DuckBuddy/">主页</a> · <a href="https://animan-ai.github.io/DuckBuddy/bom.html">物料</a> · <a href="https://animan-ai.github.io/DuckBuddy/workbench.html"><b>装机图解</b></a> · <a href="https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r16">镜像</a> · <a href="README-EN.md">English</a>
</p>

**DuckBuddy** 是一只可以亲手做出来的开源双足机器鸭。喊一声「小蓝」，它会先转头找你。对豆豆说「坐下」，它会答一声「好嘞」，把两只脚伸到身前。

我们从 [Pollen Robotics 的 Microduck](https://github.com/pollen-robotics/microduck) 出发，把**香橙派 Zero 3W、两块自研电路板和 15 颗飞特舵机**装进约 25 厘米高的机身。两种机型共用一份系统镜像，各有五套专门训练的动作模型。

<p align="center">
  <a href="https://animan-ai.github.io/DuckBuddy/film/?t=68"><picture><source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/film/step.jpg"><img src="docs/media/film/step.gif" width="32%" alt="实拍：黑壳绿脚的小黑迈过地砖缝"></picture></a>
  <a href="https://animan-ai.github.io/DuckBuddy/film/?t=75"><picture><source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/film/listen.jpg"><img src="docs/media/film/listen.gif" width="32%" alt="实拍：听到名字，小蓝转头回应"></picture></a>
  <a href="https://animan-ai.github.io/DuckBuddy/film/?t=96.5"><picture><source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/film/roll.jpg"><img src="docs/media/film/roll.gif" width="32%" alt="实拍：三只鸭子前滚翻接力中的最后一棒"></picture></a>
</p>

<p align="center"><a href="https://animan-ai.github.io/DuckBuddy/film/?t=68">01:08 迈步</a> · <a href="https://animan-ai.github.io/DuckBuddy/film/?t=75">01:15 转头</a> · <a href="https://animan-ai.github.io/DuckBuddy/film/?t=96.5">01:36 前滚翻</a></p>

2026 年 10 月 28 日晚上，小黑第一次摇摇晃晃地跨过地砖缝。当天在 DuckBuddy 交流群分享的那段视频只有 13 秒，正片里保留了它踩在地砖上的声音。<br>
[下载正片 MP4 · 1080p](https://animan-ai.github.io/DuckBuddy/film/duckbuddy.mp4) · [幕后与素材说明](docs/film.md) · [早期连续语音指令演示](https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/docs/media/demo.mp4)

## 在鸭头和躯干里，各做一块板

[![头部自研 HAT 连接音频、测距和舵机总线，躯干自研 PDB 负责三路配电与姿态感知。点击看装配动画。](docs/media/showcase/boards-zh.jpg)](https://animan-ai.github.io/DuckBuddy/film/?t=39)

**头部的 HAT** 叠在 Orange Pi Zero 3W 上，接入双麦克风、扬声器、8×8 ToF 测距和舵机总线，并为主控提供 5 V 电源。前脸的 IMX219 摄像头通过 MIPI CSI 直连主控，旁边的 ToF 窗口负责测距。

**躯干的 PDB** 把电源和数据分到左腿、右腿、头部，每路 5 颗舵机。我们把 IMU 做成总线上的第 16 个设备，地址是 **ID 200**。主控通过同一条 500 kbps 总线读关节位置和机身姿态，`robotd` 每秒更新 50 次控制目标。

**主控换成了全志 A733。** 从原型参考板的 [RK3566 四核](https://docs.radxa.com/zero/zero3) 到 [2 个 A76 加 6 个 A55](https://www.allwinnertech.com/index.php?a=index&c=product&id=139&solveid=34)，配 4 GB 内存。离线语音和运动策略能在机上同时运行，芯片还提供标称 **3 TOPS NPU**，可供视觉模型适配。

我们公开了[硬件接口与引脚](docs/hardware/INTERFACE-CN.md)、[装配实拍与接线](https://animan-ai.github.io/DuckBuddy/assembly.html#pdb-hat-wiring)和 [IMU 固件](firmware/imu-feetech/README.md)。PCB 生产文件未公开。你可以按接口自行设计，或在交流群里联系维护者购买焊好的板。

## 两种舵机，十份动作模型

小黑和小白的舵机，电流单位相差 **10 倍**。寄存器同样读到 100，HD-1910 对应 **65 mA**，HL-2915 对应 **650 mA**。我们为两种舵机适配了[总线驱动](duck-control/src/feetech.rs)，在实机上[分关节调校增益](deploy/opi-image/r16/duck-model)，再按各自的机身和电机模型训练动作。

|  | HD-1910 · 2S | HL-2915 · 3S |
|---|---|---|
| 实机 | 小黑 · r16 默认 | 小白 · 工作台切换 |
| 电池 | 普通 2S LiPo，满充 8.4 V | 3S LiPo 或适配的 3S LiHV |
| 打印 | [下载 1910 版 3MF](https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/hardware/print/DuckBuddy_1910.3mf) | [下载 2915 版 3MF](https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/hardware/print/DuckBuddy_2915.3mf) |
| 开发 | [MuJoCo 模型](hardware/rev-a/mjcf-hd1910/) · [策略配置](deploy/opi-image/r16/walk-hd1910.toml) | [MuJoCo 模型](hardware/rev-a/mjcf/) · [策略配置](deploy/opi-image/r16/walk-hl2915.toml) |
| 行走 | [9497](training/policies/hd1910_walk_m6_lateral_9497.onnx) | [6149](training/policies/hl2915_walk_stride_style_6149.onnx) |
| 起身 | [13995](training/policies/hd1910_standup_clearance_13995.onnx) | [10250](training/policies/hl2915_standup_limited_10250.onnx) |
| 坐站 | [8997](training/policies/hd1910_m6_sitstand_8997.onnx) | [3999](training/policies/hl2915_sitstand_v4bl_3999.onnx) |
| 叼取 | [8497](training/policies/hd1910_m6_ground-pick_8497.onnx) | [8200](training/policies/hl2915_tissue_contact_8200.onnx) |
| 翻滚 | [11497](training/policies/hd1910_m6_roulade_11497.onnx) | [13200](training/policies/hl2915_leg_drive_v2_13200.onnx) |

点击动作编号可查看 r16 对应的 ONNX 文件。两套模型都随镜像提供，实机表现受零位、机身重量和地面影响。轮滑需要专用脚部组件，片尾的家人识别和寻物是二次开发构想。

> **上电前，核对舵机型号与 HAT 的 2S / 3S 版本。** HD-1910 只用普通 2S LiPo。核对后，在工作台「总览 → 整机机型」应用配置。[按版本核对电池和板卡](https://animan-ai.github.io/DuckBuddy/bom.html#battery)

<details>
<summary>从小白到小黑，复盘两种机型的实机适配</summary>

- [2026 年 10 月 18 日](https://github.com/Animan-AI/DuckBuddy/blob/ef1a58cb338861b1005748af3bf6b2091c0b127a/README-CN.md#L13-L19)，我们公开了小白的香橙派和 HL-2915 方案，开始适配 HD-1910。
- 10 月 28 日，HD-1910 版小黑第一次下地。[11 月 4 日的项目页](https://github.com/Animan-AI/DuckBuddy/blob/1dd177baa8a7d1ac6d6ca47693c80eb1b005e0ed/site/content/index.html#L58-L64)已能指导用户切换到 2S 版行走，当时坐站还在训练。
- [r16](deploy/opi-image/r16/) 把两种机型的策略、实测参数和控制台放进了同一份镜像，换机型不必换一套装机工具。

</details>

## 一声「豆豆」，它怎么知道该往哪里看？

[![双麦辨向、离线语音、人脸检测和内源仿生。点击看片中的感知动画。](docs/media/showcase/sense-zh.jpg)](https://animan-ai.github.io/DuckBuddy/film/?t=45.6)

- **先听方向，再看人。** [双麦算法](tools/voiced/doa.py)比较声音到达两只麦克风的时间差，估计你在哪一侧。[视觉服务](tools/visiond/faces.py)找到人脸的位置后，鸭子继续调整视线。
- **听懂动作口令可以离线。** [GTCRN 降噪和 SenseVoice 识别](tools/voiced/hearing.py)在机上运行。片里的「豆豆，转过身来」取自真实录音，动画展示了同一段声音在降噪前后的变化。
- **没人叫它时，也会主动张望。** 我们把好奇心、精力和情绪写进了[生命层](tools/lifed/core.py)。[注意力机制](tools/lifed/attention.py)会记住刚看过哪里，决定下一眼跟随声音、追踪运动，还是看看别处。累了，它会主动休息。

让手机和鸭子连上同一局域网，在浏览器打开 `http://<鸭子的IP>:8088`，就能用双摇杆走路和转头、看相机画面、拍照、检查 15 个关节，也能给它改名、切换人声和鸭语。开放式对话、看图问答和在线语音合成需要另配相应服务。[网页控制台源码](deploy/opi-image/r16/console/) · [配置模型与声音](https://animan-ai.github.io/DuckBuddy/tutorial.html#online-model)

## 从零装一只

**[61 页装机手册 · PDF](https://animan-ai.github.io/DuckBuddy/downloads/duckbuddy-r16-assembly-guide.pdf)** · [可编辑 Word](https://animan-ai.github.io/DuckBuddy/downloads/duckbuddy-r16-assembly-guide.docx) · [工作台逐屏图解](https://animan-ai.github.io/DuckBuddy/workbench.html) · [开机、充电与日常使用](docs/robot/GETTING-STARTED-CN.md)

| # | 动手做 | 怎么确认 |
|---|---|---|
| 01 | [选料](https://animan-ai.github.io/DuckBuddy/bom.html)并用飞特 USB 板[逐只编号](https://animan-ai.github.io/DuckBuddy/workbench.html#usb) | 15 个不同的 ID，统一 500k |
| 02 | [下载 r16](https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r16) 并[写入 TF 卡](https://animan-ai.github.io/DuckBuddy/tutorial.html#step1) | 写盘校验通过。已有 r9–r15 可看[原地升级](deploy/opi-image/r16/) |
| 03 | 接齐电路，[手机配网](https://animan-ai.github.io/DuckBuddy/workbench.html#wifi)、[配置 SSH](https://animan-ai.github.io/DuckBuddy/workbench.html#ssh)，打开[工作台](tools/bringup/README.md) | 装壳前先确认 15 颗舵机、IMU、麦克风、喇叭、相机和 ToF 正常 |
| 04 | 断电后按[装配图](https://animan-ai.github.io/DuckBuddy/assembly.html)组装，再接好三路总线 | 复扫结果与装壳前一致 |
| 05 | [映射关节](https://animan-ai.github.io/DuckBuddy/workbench.html#map)、[校准零位](https://animan-ai.github.io/DuckBuddy/workbench.html#zero)、[配对手柄](https://animan-ai.github.io/DuckBuddy/workbench.html#gamepad) | 托稳躯干，先检查站姿，再到空旷平地试走 |

<details>
<summary><b>装机常见问题</b> · 黄色 ID、零位与 home、工作台与控制台</summary>

- **摆好了，映射仍有黄色 ID。** 按[粗零位流程](https://animan-ai.github.io/DuckBuddy/workbench.html#wrap)先记录并保存一次，再停 `robotd` 复扫和映射。映射后仍要核对方向并正式标定。
- **回零位和回站姿有什么区别？** 零位用于核对机械对齐。home 是准备站立的关节角度。滑杆调整后要按[保存步骤](https://animan-ai.github.io/DuckBuddy/workbench.html#fine)写入，别把站姿记录成零位。
- **两个网页分别在哪？** 电脑上的装机工作台用 `127.0.0.1:8780`，标定页用 8781。机器人日常控制台用鸭子自己的 IP 和 8088 端口。
- **能直接刷给原版 Microduck 吗？** r16 面向香橙派和飞特总线。仓库保留了上游 Dynamixel 驱动，我们未在原版实机上验证该组合。

</details>

## 想改点什么？

| 你的目标 | 从这里开始 |
|---|---|
| 先在电脑上学会训练站立 | [HD-1910 课堂包 · ZIP](https://animan-ai.github.io/DuckBuddy/downloads/duckbuddy-hd1910-classroom.zip) · [课堂步骤](https://animan-ai.github.io/DuckBuddy/tutorial.html#classroom) |
| 让鸭子学一个新动作 | [训练入口](training/README.md) · [BAM 执行器模型](training/bam/) · [r16 训练配方](training/r16_skills/) · [控制器](robotd/src/control.rs) |
| 改它的习惯、注意力或声音 | [人设](tools/persona/) · [生命层](tools/lifed/) · [听觉](tools/voiced/) · [视觉](tools/visiond/) · [用 AI Agent 做第一个小功能](https://animan-ai.github.io/DuckBuddy/tutorial.html#ai-development) |
| 复现镜像或接自己的硬件 | [r16 构建与升级](deploy/opi-image/r16/) · [硬件接口](docs/hardware/INTERFACE-CN.md) · [固件](firmware/imu-feetech/) · [r14 归档](https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r14) |

<details>
<summary><b>开发者视图</b> · 一条口令怎样传到关节</summary>

```mermaid
flowchart LR
  Audio["双麦 · voiced"] -->|方向与口令| Life["生命层 · lifed"]
  Vision["相机 · visiond"] -->|人脸与运动| Life
  ToF["测距 · tofd"] --> Life
  Web["网页 · duckweb"] <--> Life
  Life -.-> Model["可选模型服务"]
  Life -->|动作意图| Control["robotd · 50 Hz"]
  Pad["手柄 · padd"] -->|优先接管| Control
  Policy["ONNX 策略"] --> Control
  Control <--> Bus["15 颗舵机与 IMU"]
  Control -->|姿态与温度| Life
```

[手柄输入](padd/)优先于自主动作。[运动控制服务](robotd/)统一驱动关节，处理失联、低电量、温度和摔倒保护。模型的 14 路关节输出控制双腿与头颈，嘴部由控制程序另行驱动。

</details>

## 一起造鸭子

带着你的机型、现象和复现步骤来[提 Issue](https://github.com/Animan-AI/DuckBuddy/issues)，也欢迎按[贡献指南](CONTRIBUTING.md)提交改进。下一步我们在优化步态与轮滑稳定性，探索端侧视觉和室内导航。

<details>
<summary>加入 DuckBuddy 微信交流群</summary>

1 群已满，请扫码加入 2 群。有效期见图，若过期请在 [Issues](https://github.com/Animan-AI/DuckBuddy/issues) 提醒更新。

<img src="docs/media/wechat-group-2.png" width="260" alt="DuckBuddy 交流群 2 微信二维码">

</details>

**Animan 及 DuckBuddy 贡献者** · [构建检查](https://github.com/Animan-AI/DuckBuddy/actions/workflows/ci.yml) · [软件 Apache-2.0](LICENSE) · [文档 CC BY 4.0 与例外](NOTICE)

DuckBuddy 是独立社区项目，基于 [Pollen Robotics 的 Microduck](https://github.com/pollen-robotics/microduck) 开发，与 Pollen Robotics 无隶属关系，未获得其官方背书。感谢 [Rhoban BAM](https://github.com/Rhoban/bam)、[陆吾的 HD-1910 M6 参数](training/bam/params/hd1910/)和 [KissQY 的适配经验](https://github.com/kissqy/Microduck-kissqy)。[上游改动记录](UPSTREAM-CHANGES.md)
