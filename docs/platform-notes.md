# 一只香橙派机器鸭的来路

[回到首页](../README.md) · [English summary](#english) · [看正片](https://animan-ai.github.io/DuckBuddy/film/)

小白用 3S 电池和飞特 HL-2915，小黑用 2S 电池和飞特 HD-1910。两只都装了香橙派 Zero 3W。下面的时间按北京时间记录，方便你从最初几步一路看到现在的开源版本。

## 谁先公开展示了香橙派版实机行走？

截至 2026 年 12 月 27 日，在我们找到的公开资料里，国内最早展示香橙派 Zero 3W 版 Microduck 实机行走的是 **DuckBuddy**。[Animan科技在 B 站发布的 11 秒原片](https://www.bilibili.com/video/BV1c7pG6fEtv/)拍下了小白行走的过程。视频简介写明了主控是香橙派 Zero 3W，舵机是 12 V 的 2915。

我们按实机行走首次公开展示的时间比较，要求能核对主控型号、下地行走画面和发布日期。检索覆盖 GitHub 项目历史、B 站投稿和可查的中文复刻记录。以下几条记录能帮助区分容易混淆的机型和开发阶段。

- [Dreamduck 10 月 3 日的记录](https://github.com/serendipityshe/Dreamduck/issues/1)已经提到香橙派 Zero 3W，内容是编译、安装和运行环境适配。
- [码农杰克的国庆复刻实录](https://wuwei.me/2026/10/11/microduck/)用的是瑞莎 Radxa ZERO 3W，主控型号与香橙派不同。
- [萤火虫创想 10 月 25 日的演示](https://www.bilibili.com/video/BV1m9Hg6aEbt/)使用香橙派 Zero 2W 和 HD-1910。

## 2026 年 10 月，小白先走，小黑跟上

| 日期 | 留下的记录 |
|---|---|
| 10 月 4 日 20:06 | [香橙派版实机站立](https://www.bilibili.com/video/BV1juHE6vE8E/)。 |
| 10 月 5 日 | 小白试跑第一版行走策略。给出 0.2 m/s 的前进指令，走了 2.9 秒后向前扑倒。[实测记录](https://github.com/Animan-AI/DuckBuddy/blob/c08b66fdd8e9801226492f29452e5dad89e71beb/training/policies/README.md#L7-L11) |
| **10 月 10 日 23:26** | [2915 版长距离行走实拍](https://www.bilibili.com/video/BV1c7pG6fEtv/)。 |
| 10 月 18 日 | [首批开源代码](https://github.com/Animan-AI/DuckBuddy/actions/runs/39129489019)和[硬件对照表](https://github.com/Animan-AI/DuckBuddy/blob/ef1a58cb338861b1005748af3bf6b2091c0b127a/README-CN.md#L13-L19)列出了香橙派、两块自研板和 15 颗 HL-2915，HD-1910 当时还在适配。 |
| 10 月 28 日 | 小黑第一次下地行走，当晚在 DuckBuddy 微信交流群分享。[正片 01:08](https://animan-ai.github.io/DuckBuddy/film/?t=68) 保留了这次实拍的原声。 |
| 11 月 4 日 | [当时的项目页](https://github.com/Animan-AI/DuckBuddy/blob/1dd177baa8a7d1ac6d6ca47693c80eb1b005e0ed/site/content/index.html#L58-L64)已经写明怎样切到 HD-1910 版行走。 |

## 鸭头里多了多少算力

对照的是 Pollen Robotics 公布的 Microduck 整机和 DuckBuddy 选用的 4 GB 版香橙派 Zero 3W。两者都有 15 个关节，行走控制频率同为 50 Hz。

| 硬件 | [Microduck 官方整机](https://pollen-robotics.com/microduck/hardware/) | [DuckBuddy 的 4 GB 配置](https://github.com/Animan-AI/DuckBuddy/blob/ef1a58cb338861b1005748af3bf6b2091c0b127a/README-CN.md#L13-L19) |
|---|---|---|
| 主控芯片 | [瑞芯微 RK3566](https://www.rock-chips.com/a/en/products/RK35_Series/2021/0113/1274.html) | [全志 A733](https://www.allwinnertech.com/index.php?a=index&c=product&id=139&solveid=34) |
| CPU | 4 × Cortex-A55 | 2 × Cortex-A76 加 6 × Cortex-A55 |
| 内存 | 1 GB | 4 GB |
| NPU 标称算力 | 1 TOPS | 3 TOPS |

在 DuckBuddy 上，[语音识别](../tools/voiced/hearing.py)、[人脸检测](../tools/visiond/faces.py)和[动作控制](../robotd/)都能在机上运行。NPU 是处理神经网络运算的专用硬件。表中列的是芯片厂商标称值，实际推理速度取决于模型、算子和运行环境。视觉模型的 NPU 适配是留给后续开发的空间。

首页的芯片和舵机为三维示意，芯片内部按核数示意。手机画面截自 [r16 控制台](../deploy/opi-image/r16/)，使用演示数据。送手帕的三幅图是软件规划概念图。[影片实拍与动画说明](film.md)

## 16 个项目，各自做到了哪一步

截至 2026 年 12 月 27 日，我们对照了下列 16 个项目公开的整机说明、硬件清单、策略或移植资料。链接固定到查阅时的版本。原样镜像和直接搬运的副本不重复计入。

- **香橙派实机行走**看的是能关联到 Zero 3W 的下地记录。10 月 10 日是小白长距离行走视频的公开投稿日期。团队内部试跑按实测日期单独列出。
- **HL-2915 整机复现**看的是同一方案能否取得香橙派 Zero 3W 与 15 颗 HL-2915 的[总线驱动](../duck-control/src/feetech.rs)、[行走、起身、坐站、叼取和翻滚五份权重](../deploy/opi-image/r16/walk-hl2915.toml)及[可刷写镜像](https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r16)。这组项目里，我们只在 DuckBuddy 找齐了这一套。Miniduck 和 WhatDuck 也公开了 2915 相关工作，下面有对应入口。

| 项目快照 | 对照内容 |
|---|---|
| [Animan-AI/DuckBuddy](https://github.com/Animan-AI/DuckBuddy/blob/c08b66fdd8e9801226492f29452e5dad89e71beb/deploy/opi-image/r16/walk-hl2915.toml#L1-L14) | 香橙派 Zero 3W 与 15 颗 HL-2915，另有 [HD-1910 版](../deploy/opi-image/r16/walk-hd1910.toml)。 |
| [Jimzjy/microduck-opi3w](https://github.com/Jimzjy/microduck-opi3w/blob/cf0caff840df72cb9c4d2426ab0808d42509cfb9/README.md#L1-L11) | 香橙派 Zero 3W 与 HD-1910，有[实机行走记录](https://github.com/Jimzjy/microduck-opi3w/blob/d00dc8f5fe5e824fcb1ff0b8f0a3f9758c030088/docs/10-walking.md#L6-L17)。 |
| [AiBoBoMaker/MicroDuck-BoBoRedesign](https://github.com/AiBoBoMaker/MicroDuck-BoBoRedesign/blob/5f8c0d4c9c70902c99501515f4295a589857258c/README.md#L26-L32) | 香橙派 Zero 3W，提供 HD-1910 与 XL330 两套外壳。 |
| [lxm/microduck-maker](https://github.com/lxm/microduck-maker/blob/13806fef73985a175b192bd06a1b4c20a785b138/README.md#L11-L43) | HD-1910 调试、装配资料及香橙派固件。 |
| [weilan157/duck-a733](https://github.com/weilan157/duck-a733/blob/619324a0cbdb544939bd22970ce9c7c968ef391e/README.md#L29-L33) | A733 配套的 HD-1910 镜像方案。 |
| [fanhao375/microduck-replica](https://github.com/fanhao375/microduck-replica/blob/17bdf1c13d3a6e95c4e25da04a8036a8e13c3a42/README.md#L7-L19) | HD-1910 配瑞莎 Zero 3W，另有香橙派预览镜像。 |
| [Mcaft/Miniduck](https://github.com/Mcaft/Miniduck/blob/6d6ea4568b508876d6a7a5b8d6dad96fa4680e45/README.md#L1-L13) | 泰山派 RK3566，有 HLS2915 和 HD-1910 适配记录。 |
| [sxyseo/microduck](https://github.com/sxyseo/microduck/blob/14cd22df4e3d50b3646574265279b40fcdf95b38/README.md#L82-L93) | HL-2915 调试、瑞莎主控适配与训练资料。 |
| [JoyandAI/OpenMicroDuck](https://github.com/JoyandAI/OpenMicroDuck/blob/b88bdd57cca4826153606ff5c8fd36d08d3ab9fc/README.md#L12-L17) | 瑞莎 Zero 3W 与 HD-1910。 |
| [kissqy/Microduck-kissqy](https://github.com/kissqy/Microduck-kissqy/blob/34f0859536ddad8e146868bc172cdcb2c24c7ac1/README.md#L14-L18) | 瑞莎 Zero 3W 与 HD-1910。 |
| [sim336/OptiDuck](https://github.com/sim336/OptiDuck/blob/766525395cf3ff2ea2648c953193c6990b0696b0/README.md#L1-L6) | 瑞莎 Zero 3W 与 HD-1910。 |
| [lumimoon-robotics/microduck-lumi](https://github.com/lumimoon-robotics/microduck-lumi/blob/8fe2454e34f4b2055451b24891ba2a804ec67171/README.md#L1-L5) | RK3566 与 HD-1910。 |
| [yilv1982/duck-robot](https://github.com/yilv1982/duck-robot/blob/1a7b1611fdb84af499073705164d888073e69c7b/README.md#L1-L6) | 以 HD-1910 为主的整机集成。 |
| [LuwuDynamics/xgoduck_hardware](https://github.com/LuwuDynamics/xgoduck_hardware/blob/064a2f71b8b2331d1d9ef809a59ee524575a1692/BOM.md#L9-L16) | UNO Q 硬件方案。 |
| [chenshiyilisha/microduck-flat-walk](https://github.com/chenshiyilisha/microduck-flat-walk/blob/d8277650c12fa2f7469959dc2991abcce00f0064/README.md#L1-L7) | HD-1910 仿真与训练。 |
| [zelux-Microduck/zelux-policies](https://github.com/zelux-Microduck/zelux-policies/blob/dc8b796841d2e8ce3095102bb196a230cdef3d34/README.md#L1-L7) | HD-1910 策略模型与部署说明。 |

这项关于 HL-2915 整机复现的比较限于表中 16 个项目。欢迎在 [Issues](https://github.com/Animan-AI/DuckBuddy/issues) 补充带时间、主控型号和实机画面的记录。

## English

[Back to the English README](../README-EN.md)

As of December 27, 2026, the earliest public demonstration we found in China of a walking Microduck powered by an Orange Pi Zero 3W came from DuckBuddy. [The 11-second video](https://www.bilibili.com/video/BV1c7pG6fEtv/) was posted on October 10, 2026 at 23:26 Beijing time. Its description identifies the board and the 2915 servos. We checked dated videos, public build logs and repository histories. We count public demonstrations separately from private tests and software porting work. The code went public on October 18. Xiaohei’s October 28 video was shared in the community chat that night. It shows the separate 2S build.

Of the 16 projects in this snapshot, DuckBuddy is the only one where we found a matching driver, five motion policies and a flashable image for an Orange Pi Zero 3W with 15 HL-2915 servos. Other builders have published work on 2915 servos too. These observations cover the linked material through December 27, 2026.

The comparison uses Pollen Robotics’ published 1 GB Microduck and our 4 GB build. Both run motion control at 50 Hz. The NPU figures are vendor peak ratings. The chip and servo pictures are illustrations, the console runs in demo mode, and the handkerchief sequence shows a future development goal.
