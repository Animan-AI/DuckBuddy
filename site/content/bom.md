---
title: 物料清单
lead: DuckBuddy 2915（3S）和 1910（2S）的单机用量、打印文件、装机工具与采购参考图。
---

# 物料清单（BOM）

先按舵机型号选版本，再核对电池、打印件和线材。

- **3S 版**：15 只飞特 **HL-2915** 舵机 + 3S 锂电池。r16 内置全套 5 项实机定版动作（行走、仰卧稳起、坐站、低头接触叼取、前滚翻）与 `head_pitch` 防下垂调优，刷卡后在工作台切换到 HL-2915 即可。
- **2S 版**：15 只飞特 **HD-1910** 舵机 + 2S 锂电池。r16 出厂默认机型，同样内置全套 5 项实机定版动作（行走、避碰起身、坐站、低头叼取、前滚翻）。装之前先看[「HD-1910 版要注意」](tutorial.html#hd-1910)。

表中数量按**一只鸭子**计算。点击带链接的零件名可跳到[采购参考图](#shopping)，点图可放大。截图里的件数和价格来自批量订单，采购时请按表中用量和商品包装换算。

## 主控与电路板 {#boards}

| 零件 | 规格 | 数量 | 说明 |
|---|---|---|---|
| 主控 | **Orange Pi Zero 3W**，全志 A733，4 GB 内存 | 1 | 装在头里，65 × 30 mm 板型 |
| TF 卡 | 16 GB 以上，A1 等级更好 | 1 | 烧系统用，镜像约 9.5 GB |
| HAT 扩展板 | DuckBuddy 自研：音频 codec + 双麦 + 功放 + 5 V 降压 + 舵机总线 | 1 | 叠在 Orange Pi 上。**2S 版要把 R11 换成 91 kΩ**。需要焊好的板子请[进群联系](index.html#community) |
| PDB/IMU 板 | DuckBuddy 自研：配电 + 保险丝 + 挂在总线上的 IMU | 1 | 装在躯干里。**2S 版 J4/J6 舵机座反向焊**。IMU 固件可以用工作台烧 |

两块板的引脚、电源和尺寸见 [扩展板接口说明](https://github.com/Animan-AI/DuckBuddy/blob/main/docs/hardware/INTERFACE-CN.md)；照着它也可以自己设计兼容的板子。

## 舵机 {#servos}

| 零件 | 规格 | 数量 | 说明 |
|---|---|---|---|
| 舵机（3S 版） | 飞特 **HL-2915-C001**，34 × 20 × 23 mm，27.8 g，1.39 N·m @ 12 V | 15 | 参考价约 ¥150 / 只。外形、孔位和原版的 XL330 一样，直接装 |
| 舵机（2S 版） | 飞特 **HD-1910** | 15 | 出厂是模式 4，**要先用工作台的新舵机向导配置** |

15 只的分工：左腿 5 只、右腿 5 只、脖子 / 头 / 嘴 5 只。舵机自带的串联线够用。

## 传感器与声音 {#sensors}

| 零件 | 规格 | 数量 | 说明 |
|---|---|---|---|
| [摄像头](#ref-camera) | **IMX219**，800 万像素，图示款为 160° 镜头 | 1 套 | 含 22 针转 15 针 MIPI 排线。22 针端接香橙派 CAM2，见[接线实拍](assembly.html#camera-tof) |
| [ToF 测距](#ref-tof) | **VL53L7CX**，8 × 8 多区测距 | 1 块 | 图示为实装款。已有 VL53L5CX 或 VL53L8CX 模块可参考[接线说明](assembly.html#camera-tof)核对焊盘 |
| [ToF 连接线](#ref-sh-cable) | SH1.0 4P，一端带插头、另一端散线 | 1 根 | 插头接 HAT J5，按 [3V3、GND、SCL、SDA 线序](assembly.html#camera-tof)焊接 |
| 麦克风 | 驻极体咪头，[6050 带线款](#ref-microphone-wired)或 [9.7 × 4.5 mm 无引脚款](#ref-microphone-bare) | 2 只 | 先量头壳安装孔，左右选同款。左接 HAT J7，右接 J8 |
| [喇叭](#ref-speaker) | 8 Ω、2 W 腔体喇叭，3525 或 3020 | 1 只 | 单声道，接 HAT J6。头内预留约 35 × 25 × 7 mm，先核对厚度 |

咪头和喇叭的带线款都要核对 HAT 接口。板上如果是焊线孔，按正负极焊接。接口位置见 [HAT 标注图](assembly.html#hat)。

## 电池与充电 {#battery}

| 零件 | 规格 | 数量 | 说明 |
|---|---|---|---|
| 电池（3S 版） | 3S LiPo，1300–1500 mAh，35C 以上 | 1–2 | 我们用 Lion Power 1500mAh 35C（72 × 35 × 25.5 mm，123 g）。电池仓宽度不超过 40 mm。3S LiHV 也能用 |
| 电池（2S 版） | 2S LiPo | 1–2 | **不要用 2S LiHV**（满电 8.7 V，超过舵机 8.4 V 的额定值）。尽量选内阻小的 |
| 电池插头 | 自选，焊到 PDB 的 J1 | 1 对 | **2S 和 3S 要用不同的插头**，防止插错 |
| 平衡充电器 | 支持 LiPo / LiHV 模式 | 1 | 主插头和平衡头都插上充电 |
| 低压报警器 | 插在平衡头上（可选） | 1 | 软件在低电量时会自己保护，报警器是双保险 |

建议备两块电池轮换：一块 1500 mAh 大约能用半小时。

## 机械件 {#mechanical}

| 零件 | 规格 | 数量 | 说明 |
|---|---|---|---|
| 打印件 · 2915（3S） | [下载 `DuckBuddy_2915.3mf`](https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/hardware/print/DuckBuddy_2915.3mf) | 1 套 | 对应型号的 Bambu Studio 打印工程 |
| 打印件 · 1910（2S） | <a href="downloads/DuckBuddy_1910.3mf?v=8a4f0535" download>下载 <code>DuckBuddy_1910.3mf</code></a> · [GitHub 备用](https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/hardware/print/DuckBuddy_1910.3mf?v=8a4f0535) | 1 套 | 最终五盘版。大麦克风头壳在第 1 盘，小麦克风头壳在第 5 盘，二选一。**第 3 盘切片前将 PETG 改为 TPU。** |
| 打印耗材 | PETG；脚底、软嘴等软件用 TPU | 适量 | 0.2 mm 层高、2 圈墙、30% 填充、开支撑 |
| 轴承 | 深沟球轴承 16 × 22 × 4 mm（6706ZZ） | 11 | 关节转轴 |
| 轴承 | 深沟球轴承 10 × 15 × 3 mm | 3 | 关节转轴 |
| 舵机螺丝 | M2 × 6 自攻螺丝 | 1 盒 | 按舵机安装孔固定 |
| [备用自攻螺丝](#ref-screws) | GB845 十字盘头，M2 × 8、M2.3 × 5 | 按需 | 先核对打印件孔径和孔深，再选长度 |
| [脚底防滑条](#ref-grip) | 单面背胶硅胶条，宽 40 mm、厚 0.5 mm | 按需 | 左右脚按相同轮廓裁剪，保持两边厚度一致 |
| 螺丝（PDB） | 2.6 × 8 × 6 镀镍十字圆头带垫自攻；M1.8 × 8 十字圆头自攻 | 各 2 | 2.6 的拧 PDB 两个大孔（配硅胶圈），M1.8 的拧两个小孔（背面垫打印垫圈），见[组装说明](assembly.html#pdb) |
| 硅胶减震圈 | M3：内径 3 mm、外径 7 mm、厚 2 mm | 2 | 套在 PDB 的两个大孔里，减震。淘宝搜“穿越机飞控减震圈 硅胶隔离垫片” |
| 打印垫圈 / 垫柱 | 白色 3D 打印件 | 若干 | PDB 两个小孔背面的垫圈；撑住头里的 Orange Pi 和 HAT |
| [小风扇](#ref-fan) | 20 × 20 × 6 mm，5 V、两线、正吹 | 1 个 | 热熔胶固定在香橙派侧面，接 HAT 左上角风扇座 |
| [散热片](#ref-heatsink) | Orange Pi Zero 3W 金属小型散热器 | 1 套 | 先核对与 HAT、头壳之间的间隙 |
| [板间连接线](#ref-ph-cable) | HAT J2 ↔ PDB J5，双头反向，长 300 mm | 1 根 | **需自购**。图示 PH2.0 3P 适用于两端均为 PH2.0 的板子。若两端均为 XH2.54，选 XH2.54 3P 反向线。断电后按[接线图](assembly.html#pdb-hat-wiring)核对 GND、VBAT、DATA |
| 转接线（3S 版） | PH1.25 ↔ AMP2.0 3P **同向**转接线 | 3 | 板子附带，HL-2915 版要用 |

打印件来自 Pollen Robotics 的 Microduck 原版，我们改了脸（装摄像头和 ToF）和头壳（散热孔、两个麦克风孔），详见 [打印说明](https://github.com/Animan-AI/DuckBuddy/blob/main/hardware/print/README.md)。

## 可选 {#optional}

| 零件 | 规格 | 数量 | 说明 |
|---|---|---|---|
| 蓝牙手柄 | 支持经典蓝牙 Xbox 模式，例如 BSP-G6 | 1 | 遥控行走、头控、躯干姿态、坐站、低头叼取与前滚翻。见[按键图和操控说明](tutorial.html#gamepad-bsp-g6) |
| mini HDMI 线 + 显示器 + USB 键盘 | — | 1 | 第一次开机连不上 WiFi 时用 |
| [飞特舵机调试板](#ref-fe-urt2) | FE-URT2-C001，配适用的舵机线 | 1 块 | 用电脑上的装机工作台逐只设置舵机 ID 和波特率，可共用 |
| USB 串口调试板 | 3.3 V TTL | 1 块 | 没有显示器时，通过调试串口登录香橙派 |
| ST-Link | V2 即可 | 1 | 给 PDB 上的 IMU 烧固件，板子已经烧过就不用 |
| 焊接工具 | 烙铁、焊锡、异丙醇 | — | 焊麦克风、喇叭、电池线；2S 版还要换 R11、反焊舵机座 |

## 电脑这边 {#computer}

| 东西 | 用途 |
|---|---|
| Windows 10/11 电脑 | 烧卡、运行工作台 |
| 读卡器 | 烧 TF 卡 |
| [balenaEtcher](https://etcher.balena.io) | 烧卡软件 |
| Python 3.11 以上 | 运行 DuckBuddy 工作台（`pip install pyserial mujoco numpy Pillow`） |

东西齐了，先照[组装说明](assembly.html)装好电路板，再从[新手教程](tutorial.html)的第一步开始。

## 采购参考图 {#shopping}

先看商品标题下方的**已选规格**。同一个链接里常有不同尺寸、镜头或插头，点图可放大核对。

<div class="photos" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))">
<figure class="photo" id="ref-camera">
  <a href="img/bom/camera.jpg"><img src="img/bom/camera.jpg" width="1088" height="476" style="height:auto" alt="放大查看IMX219 摄像头的商品规格" loading="lazy"></a>
  <figcaption><strong>IMX219 摄像头</strong> · 800 万像素、160° 镜头，选带 22 针排线的套餐。</figcaption>
</figure>
<figure class="photo" id="ref-tof">
  <a href="img/bom/tof.jpg"><img src="img/bom/tof.jpg" width="556" height="194" style="height:auto" alt="放大查看VL53L7CX 测距模块的商品规格" loading="lazy"></a>
  <figcaption><strong>VL53L7CX 测距模块</strong> · 商品标题同时列出 L7 和 L8，图中选中的是 VL53L7CX。</figcaption>
</figure>
<figure class="photo" id="ref-sh-cable">
  <a href="img/bom/sh-cable.jpg"><img src="img/bom/sh-cable.jpg" width="800" height="269" style="height:auto" alt="放大查看ToF 四芯线的商品规格" loading="lazy"></a>
  <figcaption><strong>ToF 四芯线</strong> · 选 SH1.0、4P、插头带线。插头接 HAT，散线端焊到测距模块。</figcaption>
</figure>
<figure class="photo" id="ref-ph-cable">
  <a href="img/bom/ph-cable.jpg"><img src="img/bom/ph-cable.jpg" width="556" height="220" style="height:auto" alt="放大查看HAT 与 PDB 三芯线的商品规格" loading="lazy"></a>
  <figcaption><strong>HAT 与 PDB 三芯线</strong> · 图中可见 PH2.0 3P、24 AWG。下单时另选双头反向、300 mm。</figcaption>
</figure>
<figure class="photo" id="ref-microphone-wired">
  <a href="img/bom/microphone-wired.jpg"><img src="img/bom/microphone-wired.jpg" width="714" height="237" style="height:auto" alt="放大查看带线咪头的商品规格" loading="lazy"></a>
  <figcaption><strong>带线咪头</strong> · 6050 防水款，直径 6 mm，带 1.25 mm 端子线。图中一份 2 只，够装一台。</figcaption>
</figure>
<figure class="photo" id="ref-microphone-bare">
  <a href="img/bom/microphone-bare.jpg"><img src="img/bom/microphone-bare.jpg" width="704" height="341" style="height:auto" alt="放大查看无引脚咪头的商品规格" loading="lazy"></a>
  <figcaption><strong>无引脚咪头</strong> · 9.7 × 4.5 mm，商品标称 52 dB。图中一份 5 只，装机取 2 只，需自行焊线。</figcaption>
</figure>
<figure class="photo" id="ref-speaker">
  <a href="img/bom/speaker.jpg"><img src="img/bom/speaker.jpg" width="556" height="405" style="height:auto" alt="放大查看单声道腔体喇叭的商品规格" loading="lazy"></a>
  <figcaption><strong>单声道腔体喇叭</strong> · 图中上方为 3525，下方为 3020。两款都是 8 Ω、2 W，带 2P 1.25 mm 线。按安装空间选一只。</figcaption>
</figure>
<figure class="photo" id="ref-fe-urt2">
  <a href="img/bom/fe-urt2.jpg"><img src="img/bom/fe-urt2.jpg" width="556" height="225" style="height:auto" alt="放大查看飞特 USB 舵机调试板的商品规格" loading="lazy"></a>
  <figcaption><strong>飞特 USB 舵机调试板</strong> · 选 FE-URT2-C001 调试板和适配线。配置舵机时接电脑，一块可供多台共用。</figcaption>
</figure>
<figure class="photo" id="ref-fan">
  <a href="img/bom/fan.jpg"><img src="img/bom/fan.jpg" width="720" height="308" style="height:auto" alt="放大查看5 V 涡轮风扇的商品规格" loading="lazy"></a>
  <figcaption><strong>5 V 涡轮风扇</strong> · 选 20 × 20 × 6 mm、两线、正吹款。商品标题还列有更小尺寸，按选中规格核对。</figcaption>
</figure>
<figure class="photo" id="ref-heatsink">
  <a href="img/bom/heatsink.jpg"><img src="img/bom/heatsink.jpg" width="556" height="181" style="height:auto" alt="放大查看香橙派散热片的商品规格" loading="lazy"></a>
  <figcaption><strong>香橙派散热片</strong> · 选 Zero 3W 金属小型散热器。装 HAT 前先试叠，检查高度和排线空间。</figcaption>
</figure>
<figure class="photo" id="ref-screws">
  <a href="img/bom/screws.jpg"><img src="img/bom/screws.jpg" width="452" height="288" style="height:auto" alt="放大查看十字盘头自攻螺丝的商品规格" loading="lazy"></a>
  <figcaption><strong>十字盘头自攻螺丝</strong> · 图中为 GB845 的 M2 × 8 和 M2.3 × 5。舵机和 PDB 的固定螺丝另按机械件表选。</figcaption>
</figure>
<figure class="photo" id="ref-grip">
  <a href="img/bom/grip.jpg"><img src="img/bom/grip.jpg" width="556" height="240" style="height:auto" alt="放大查看背胶防滑硅胶条的商品规格" loading="lazy"></a>
  <figcaption><strong>背胶防滑硅胶条</strong> · 黑色单面背胶，宽 40 mm、厚 0.5 mm。图中整条长 1 m，可按脚底轮廓裁剪。</figcaption>
</figure>
</div>

[返回传感器与声音](#sensors) · [返回机械件](#mechanical) · [查看组装说明](assembly.html)
