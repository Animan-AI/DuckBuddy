# 《从一束电流到第一步》 · DuckBuddy

[观看 01:57 正片](https://animan-ai.github.io/DuckBuddy/film/) · [下载 1080p MP4](https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/site/film/duckbuddy.mp4) · [Watch with English captions](https://animan-ai.github.io/DuckBuddy/film/?lang=en)

2026 年 10 月 28 日晚上 10 点 22 分，我往 DuckBuddy 交流群发了一段 13 秒的视频。黑壳、绿脚的小黑摇摇晃晃地跨过一道地砖缝。配文只有一句，“1910 的第一次走路😂”。

几个月里，大家在群里看它学站立、走路、听声转头，看它换上轮滑脚，还看过三只鸭子排着队翻跟头。发了这么多片段，今天终于有了一支正式的宣传片。

我们从 Pollen Robotics 的 Microduck 出发，把香橙派 Zero 3W 装进鸭头，自己设计了两块电路板，为两种飞特舵机分别训练动作。片子里，镜头沿着铜线走进芯片，再穿过小鸭的摄像头，看看它听到自己名字时，身体里发生了什么。

记得打开声音。到 **[01:08](https://animan-ai.github.io/DuckBuddy/film/?t=68)**，能听见小黑第一次下地时，脚掌敲在地砖上的声音。

—— Animan

## 哪些是实拍

| 片内时间 | 画面 |
|---|---|
| 00:00–00:45 | 三维演绎电流、芯片封装、PCB 叠层和整机装配。00:29 的 HD-1910 步态取自 [MuJoCo 模型](../hardware/rev-a/mjcf-hd1910/)和行走策略 9497 的离线运行。 |
| 00:45–01:08 | 感知与内源仿生动画。波形取自同一段实拍录音，分别显示 GTCRN 降噪前后的人声能量。SenseVoice 在电脑上离线识别了“豆豆转过身来”这句话，字幕排版按音乐节奏呈现。 |
| 01:08–01:15 | 小黑第一次走路的连续 7 秒，保留实际速度与现场声。当晚在 DuckBuddy 交流群展示。 |
| 01:15–01:43 | 实机听声转头、转身、坐下、步行、轮滑和前滚翻接力。剪辑缩短了部分口令后的等待。动作来自多只实机，轮滑采用单独的脚部组件。 |
| 01:43–01:51 | 认出家人和寻找钥匙是二次开发构想。r16 的人脸检测能定位人脸，未提供家庭成员身份识别。 |
| 01:51–01:57 | HD-1910（2S）与 HL-2915（3S）两种配置同框。颜色可自选。 |

## 项目和素材

- [2026 年 10 月 18 日首次公开推送](https://github.com/Animan-AI/DuckBuddy/actions/runs/39129489019)与[首版说明](https://github.com/Animan-AI/DuckBuddy/blob/ef1a58cb338861b1005748af3bf6b2091c0b127a/README-CN.md#L13-L19)记录了香橙派与 HL-2915 方案，当时 HD-1910 正在适配。[11 月的项目页](https://github.com/Animan-AI/DuckBuddy/blob/1dd177baa8a7d1ac6d6ca47693c80eb1b005e0ed/site/content/index.html#L58-L64)已注明 1910 版能行走。
- 片中的原版参考板见 [Microduck 配置](https://github.com/pollen-robotics/microduck/blob/main/deploy/robotd.toml) 和 [Radxa ZERO 3W 规格](https://docs.radxa.com/zero/zero3)。DuckBuddy 的 NPU 算力采用[全志 A733 标称规格](https://www.allwinnertech.com/index.php?a=index&c=product&id=139&solveid=34)。芯片内部和光学结构均为示意，片中没有测试推理加速倍数。
- 机器鸭基于 Pollen Robotics 的 [Microduck](https://github.com/pollen-robotics/microduck)。DuckBuddy 由社区独立开发，未获 Pollen Robotics 官方背书。执行器参考 [Rhoban BAM](https://github.com/Rhoban/bam) 与[陆吾公开的 M6 参数](../training/bam/params/hd1910/)。感谢 [KissQY](https://github.com/kissqy/Microduck-kissqy) 的适配经验。其他许可见 [NOTICE](../NOTICE)。
- 面部点云动画参考 Google [MediaPipe 标准人脸网格](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/modules/face_geometry/data/canonical_face_model.obj)（[Apache 2.0](https://github.com/google-ai-edge/mediapipe/blob/master/LICENSE)），用采样、投影和扫描动效呈现。实机对白和现场声来自原片，配乐及电子机械音效由 Sound 为本片生成。影片制作与署名为 Animan。

## Film notes

The opening is a 3D interpretation of the hardware. The walking sequence at 00:29 uses the HD-1910 policy in simulation. The sound graphics use a real recording processed offline. The seven seconds at 01:08 come from Xiaohei’s first walk, shared with the DuckBuddy WeChat group on October 28, 2026. The following demonstrations feature multiple physical robots and edited pauses. The family greeting and key search at 01:43 are ideas for future projects.

Film by Animan. Original robot platform by Pollen Robotics. DuckBuddy is an independent community project. The face visualization uses the MediaPipe canonical mesh. The score and electronic effects were created for this film with Sound. Source links and credits are listed above.
