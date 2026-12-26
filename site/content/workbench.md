---
title: 装机工作台逐屏图解
lead: 按实际装机顺序，给 15 只舵机编号、连接工作台、做六项体检、映射和标定，最后配对手柄并试走。
---

# 装机工作台逐屏图解

第一次装鸭子，先把所有电子部件接在桌上测通，再装进外壳。按下面五步做。已经装好的鸭子，从[装好后复扫](#recheck)开始。

{{MANUAL_DOWNLOADS}}

| 顺序 | 在哪里操作 | 做完看什么 |
|---|---|---|
| 1　[逐只设置舵机](#usb) | 电脑、飞特 USB 调试板 | 15 个不同 ID，全是 500k |
| 2　[写 TF 卡](#card) | 读卡器、balenaEtcher | 写入和验证都完成 |
| 3　[配网与桌面体检](#wifi) | 手机、工作台 | 15 只舵机和 IMU 都在线，音频、测距、相机正常 |
| 4　[断电组装](#assembly) | 机械件和线束 | 合盖前复查四处易错点 |
| 5　[复扫、映射和标定](#recheck) | 工作台、手柄 | 零位已保存，能回站姿，手柄能走能停 |

**只想解决眼前的问题？** [模式 4](#mode)　[黄色 ID、偏移过大](#wrap)　[滑杆怎么保存](#fine)　[手柄常亮不走](#gamepad)　[烧 IMU](#imu)

图片来自公开版工作台的实际界面，串口、IP、关节编号、读数与成功提示使用离线示例。框线和数字是本教程添加的标记。点图片可放大。白底和深色界面功能相同。

## 第一步　电脑先接一只舵机 {#usb}

先读外壳。**HD-1910 用普通 2S，HL-2915 用 3S**。把 USB 调试板与 PDB、香橙派断开。每次只让一只舵机连着调试板，断开舵机供电再换线。感到发热或动作异常时先支撑、卸力，必要时立即断电。

### 打开工作台

1. 装 [Python 3.11 或 3.12](https://www.python.org/downloads/windows/)，安装时勾选 Add Python to PATH。
2. [下载完整的 DuckBuddy 仓库](https://github.com/Animan-AI/DuckBuddy/archive/refs/heads/main.zip)，右键「全部解压」。进入能同时看到 `tools` 和 `README.md` 的那层文件夹。
3. 单击文件夹地址栏，输入 `powershell`，按回车。以下命令一行一行运行。第一行显示 True 再做下一行。

```powershell
Test-Path .\tools\bringup\app.py
python -m pip install pyserial mujoco numpy Pillow
python tools/bringup/app.py --host orangepi@duck-1a2b.local
```

保持命令窗口打开，浏览器访问 [http://127.0.0.1:8780/](http://127.0.0.1:8780/)。此时主机名只是占位，新卡还没开机，看到红字「连不上」仍可用 USB。点教程标题能收起说明。

<figure class="photo" style="max-width:706px">
  <a href="img/workbench/intro.png"><img src="img/workbench/intro.png" alt="这里是电脑上的装机工作台。右上角「全部卸力」会让关节失去支撑，先托好鸭子。" width="1412" height="496" style="height:auto" loading="lazy"></a>
  <figcaption>这里是电脑上的装机工作台。右上角「全部卸力」会让关节失去支撑，先托好鸭子。</figcaption>
</figure>

<figure class="photo" style="max-width:662px">
  <a href="img/workbench/choose-local.png"><img src="img/workbench/choose-local.png" alt="在「总览 → 整机机型」选实物型号。只用 USB 时，「应用到机器人」可以是灰色的。" width="1324" height="292" style="height:auto" loading="lazy"></a>
  <figcaption>在「总览 → 整机机型」选实物型号。只用 USB 时，「应用到机器人」可以是灰色的。</figcaption>
</figure>


### 认准串口

退出飞特 FD 等串口软件。把调试板用 USB 数据线接到电脑。Windows 设备管理器的「端口」里，拔插时跟着消失又出现的 COM 编号就是它。

<figure class="photo" style="max-width:662px">
  <a href="img/workbench/usb.png"><img src="img/workbench/usb.png" alt="① 刷新列表。② 选自己的串口。③ 点「使用这个串口」。图里的 COM11 只是例子。" width="1324" height="348" style="height:auto" loading="lazy"></a>
  <figcaption>① 刷新列表。② 选自己的串口。③ 点「使用这个串口」。图里的 COM11 只是例子。</figcaption>
</figure>

<figure class="photo" style="max-width:662px">
  <a href="img/workbench/usb-ok.png"><img src="img/workbench/usb-ok.png" alt="看到「当前」后面跟着自己的 COM 号，才算选好。" width="1324" height="158" style="height:auto" loading="lazy"></a>
  <figcaption>看到「当前」后面跟着自己的 COM 号，才算选好。</figcaption>
</figure>


调试板接一只舵机，确认极性和电压后接匹配的外部电源。USB 灯亮只能说明调试板有供电，舵机是否带电要看板的具体接法。不确定时，把外部电源和 USB 都拔掉再换舵机。

## 给 15 只舵机编号 {#wizard}

点「舵机」，找到最上面的「新舵机批量配置向导」。普通「扫描」只读取。多只新舵机逐只扫出来都是 1 很常见。

<figure class="photo" style="max-width:662px">
  <a href="img/workbench/wizard.png"><img src="img/workbench/wizard.png" alt="接法选「每只单独接」，ID 顺序填 15-1，最终波特率选 500k。保留第一只断电验证。只编号可以取消「回中装舵盘」。" width="1324" height="416" style="height:auto" loading="lazy"></a>
  <figcaption>接法选「每只单独接」，ID 顺序填 15-1，最终波特率选 500k。保留第一只断电验证。只编号可以取消「回中装舵盘」。</figcaption>
</figure>

<figure class="photo" style="max-width:635px">
  <a href="img/workbench/wizard-probe.png"><img src="img/workbench/wizard-probe.png" alt="点「开始 / 重新开始」。第一行出现「第 1/15 只 → ID 15」时，确认只接了一只，再点「接好了，检测」。" width="1270" height="376" style="height:auto" loading="lazy"></a>
  <figcaption>点「开始 / 重新开始」。第一行出现「第 1/15 只 → ID 15」时，确认只接了一只，再点「接好了，检测」。</figcaption>
</figure>


**检测后会自动写入。** 此例把原厂 ID 1 改为 15。核对「读回」一行里的 ID、500000 bps、模式 0 和限位 0/4095。HD-1910 出厂可能在模式 4，别只改号码就装机。

<figure class="photo" style="max-width:635px">
  <a href="img/workbench/wizard-read.png"><img src="img/workbench/wizard-read.png" alt="等出现黄色提示，再断开舵机供电至少 2 秒。接回同一只，点「已断电重上，验证」。" width="1270" height="448" style="height:auto" loading="lazy"></a>
  <figcaption>等出现黄色提示，再断开舵机供电至少 2 秒。接回同一只，点「已断电重上，验证」。</figcaption>
</figure>

<figure class="photo" style="max-width:635px">
  <a href="img/workbench/wizard-next.png"><img src="img/workbench/wizard-next.png" alt="15 变绿、下一只目标变成 14。贴好 15 的标签，断电，换下一只。一直做到 1。" width="1270" height="468" style="height:auto" loading="lazy"></a>
  <figcaption>15 变绿、下一只目标变成 14。贴好 15 的标签，断电，换下一只。一直做到 1。</figcaption>
</figure>


如果启用了「回中装舵盘」，下面的选项会出现。**只对未安装到关节的裸舵机操作**。回中会主动转到 2048 并保持。让手离开转轴，停止后再固定舵盘，装好后点松扭矩。已经装好或只想编号就跳过。

<figure class="photo" style="max-width:635px">
  <a href="img/workbench/center.png"><img src="img/workbench/center.png" alt="「回中并保持」会转动舵机。「跳过回中」可以继续下一只。" width="1270" height="278" style="height:auto" loading="lazy"></a>
  <figcaption>「回中并保持」会转动舵机。「跳过回中」可以继续下一只。</figcaption>
</figure>

<figure class="photo" style="max-width:635px">
  <a href="img/workbench/center-hold.png"><img src="img/workbench/center-hold.png" alt="装好舵盘后点「舵盘装好了，松扭矩」，再断电换下一只。" width="1270" height="240" style="height:auto" loading="lazy"></a>
  <figcaption>装好舵盘后点「舵盘装好了，松扭矩」，再断电换下一只。</figcaption>
</figure>


每只单独接时，「核对整链」只能看见此刻接着的舵机。先清点标签 1 至 15，接完整机后再扫全数。200 留给 IMU。

## 第二步　把系统写到 TF 卡 {#card}

用读卡器接入 TF 卡，下载 [r16 系统镜像](https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r16)，按[烧卡教程](tutorial.html#step1)核对文件和目标盘，写入并验证。Windows 提示格式化时取消。主控断电时插卡。

TF 卡装香橙派系统。工作台的「IMU 固件」只给配电板上的小芯片烧程序。拿到已测好的板子，可先检查 200 是否应答，跳过重复烧录。

## 第三步　接全电路，开机配网 {#wifi}

把板子放在绝缘垫上，取下飞特调试板。接好散热、主控与 HAT、镜头、ToF、双咪、喇叭、风扇。PDB 分出左右腿和颈头嘴三路，每路 5 只。按[板间接线图](assembly.html#pdb-hat-wiring)核对 PDB J5 与 HAT J2。先逐根确认 GND、VBAT、DATA，再接电池。让舵机输出轴远离导线。

1. 开机后等约 2 至 3 分钟，第一次可能自行重启。说「豆豆，扫码」，把手机分享的家庭 Wi-Fi 二维码对准镜头，约 20 至 30 厘米。连上后记下播报的 IP。
2. 如果没有镜头或扫不到，说「豆豆，热点」。手机连 `DuckBuddy-XXXXXX`，密码 `duck2026`。提示不能上网时仍保持连接。浏览器地址栏输入 `http://10.42.0.1/`。
3. 选择家里 2.4 GHz Wi-Fi，填写家里 Wi-Fi 的密码。鸭子的临时热点消失后，电脑和手机回到同一个家庭网络。

<figure class="photo" style="max-width:415px">
  <a href="img/workbench/wifi.png"><img src="img/workbench/wifi.png" alt="手机配网页。① 选家里的网络。② 输家里的密码。③ 点「连接 Wi-Fi」。没有搜到时可选手动输入。" width="830" height="764" style="height:auto" loading="lazy"></a>
  <figcaption>手机配网页。① 选家里的网络。② 输家里的密码。③ 点「连接 Wi-Fi」。没有搜到时可选手动输入。</figcaption>
</figure>


**记下播报或路由器里显示的 IP**。忘了可问「豆豆，IP 是多少」。10.42.0.1 只在临时配网时使用。

## 换到机器人地址，配置 SSH {#ssh}

回到启动工作台的终端，按 Ctrl+C。把下面的示例 IP 换成鸭子的实际 IP，再启动工作台。刷新浏览器里的 8780 页面。

```powershell
python tools/bringup/app.py --host orangepi@192.168.1.50
```

在「总览 → 机器人」展开「SSH 免密登录 / 重新刷机」。**另开一个 PowerShell** 执行你页面上的命令，工作台原来的终端保持运行。

<figure class="photo" style="max-width:655px">
  <a href="img/workbench/ssh-login.png"><img src="img/workbench/ssh-login.png" alt="第一次连接从页面第 2 项手动登录。只有确认同一台刚重刷或换卡且主机密钥已变，才做第 1 项。" width="1310" height="598" style="height:auto" loading="lazy"></a>
  <figcaption>第一次连接从页面第 2 项手动登录。只有确认同一台刚重刷或换卡且主机密钥已变，才做第 1 项。</figcaption>
</figure>


首次登录先核对设备，按提示接受主机。镜像初始用户和密码均为 `orangepi`。输入密码时没有星号。登录后用 `passwd` 改密码，输入 `exit` 回到电脑。若没有密钥，参考[详细免密登录步骤](tutorial.html#step3)，不要覆盖已有密钥。

<figure class="photo" style="max-width:655px">
  <a href="img/workbench/ssh-key.png"><img src="img/workbench/ssh-key.png" alt="第 3 项只传 .pub 公钥。第 4 项直接显示主机名且没再要密码，就能点「重连代理」。" width="1310" height="426" style="height:auto" loading="lazy"></a>
  <figcaption>第 3 项只传 .pub 公钥。第 4 项直接显示主机名且没再要密码，就能点「重连代理」。</figcaption>
</figure>

<figure class="photo" style="max-width:720px">
  <a href="img/workbench/connected.png"><img src="img/workbench/connected.png" alt="核对页头主机名和实际 IP，舵机串口应为 /dev/ttyS7、500000。现在可以显示 robotd 未运行。" width="1440" height="824" style="height:auto" loading="lazy"></a>
  <figcaption>核对页头主机名和实际 IP，舵机串口应为 /dev/ttyS7、500000。现在可以显示 robotd 未运行。</figcaption>
</figure>


### 机型要写到机器人

r16 新卡默认是 HD-1910（2S）。上方的「机器人当前配置」与实物一致就不必切换。2915 用户要选 HL-2915（3S），先支撑机器，再点「应用到机器人」。下拉框里的选择只是待应用的值。

<figure class="photo" style="max-width:676px">
  <a href="img/workbench/choose-robot.png"><img src="img/workbench/choose-robot.png" alt="例子里下拉框已选 HL-2915，但上面仍显示 HD-1910，还没生效。" width="1352" height="292" style="height:auto" loading="lazy"></a>
  <figcaption>例子里下拉框已选 HL-2915，但上面仍显示 HD-1910，还没生效。</figcaption>
</figure>

<figure class="photo" style="max-width:676px">
  <a href="img/workbench/chosen.png"><img src="img/workbench/chosen.png" alt="等「机器人当前配置」也变成 HL-2915，才算切换成功。" width="1352" height="292" style="height:auto" loading="lazy"></a>
  <figcaption>等「机器人当前配置」也变成 HL-2915，才算切换成功。</figcaption>
</figure>


## 普通扫描与六项体检 {#test}

先支撑躯干，点「全部卸力」，再点「总览 → 停止 robotd」。robotd 是关节控制程序，运行时会占用总线。单独停止它无法松掉已经上力的舵机。

<figure class="photo" style="max-width:678px">
  <a href="img/workbench/stop.png"><img src="img/workbench/stop.png" alt="确认停止后页面变成「没在跑」。若已停止，不需要为扫描再启动。" width="1356" height="310" style="height:auto" loading="lazy"></a>
  <figcaption>确认停止后页面变成「没在跑」。若已停止，不需要为扫描再启动。</figcaption>
</figure>

<figure class="photo" style="max-width:752px">
  <a href="img/workbench/scan.png"><img src="img/workbench/scan.png" alt="在「舵机」页向下滚过「关节映射」。选机器人、500k、ID 0 到 20，勾选含 200，再点普通「扫描」。" width="1504" height="172" style="height:auto" loading="lazy"></a>
  <figcaption>在「舵机」页向下滚过「关节映射」。选机器人、500k、ID 0 到 20，勾选含 200，再点普通「扫描」。</figcaption>
</figure>

<figure class="photo" style="max-width:676px">
  <a href="img/workbench/scan-all.png"><img src="img/workbench/scan-all.png" alt="1 至 15 各一次，最后一行是 200。此处关节名来自当前配置，不能据此认定哪一只装在嘴上。" width="1352" height="994" style="height:auto" loading="lazy"></a>
  <figcaption>1 至 15 各一次，最后一行是 200。此处关节名来自当前配置，不能据此认定哪一只装在嘴上。</figcaption>
</figure>


**缺号先查线路。** 一只都没有，先检查选的总线、机型、供电和板间线。少一整路，断电看该路第一根线。缺一段，从最后一只有应答的舵机往后查。仅 200 缺失再核对 PDB 固件。

<figure class="photo" style="max-width:718px">
  <a href="img/workbench/test.png"><img src="img/workbench/test.png" alt="切到「整机测试」。第一次逐项点「运行」，熟悉后可以用「全部运行」。" width="1436" height="1016" style="height:auto" loading="lazy"></a>
  <figcaption>切到「整机测试」。第一次逐项点「运行」，熟悉后可以用「全部运行」。</figcaption>
</figure>


- 舵机总线和 IMU 测试都要求 robotd 已停。让 PDB 静止平放，测试时不要触碰桌面。
- 录音 4 秒内对着两只咪头拍手或说话。喇叭播放测试音后，按自己是否听到来确认。
- 用白纸覆盖 ToF 视场，在约 40 厘米处前后移动。镜头对准光线好的物体，点摄像头一行看缩略图。占用报错先关闭预览，检查视觉服务。
- 点项目名称展开详细结果。总线读数一列如果太宽，可以横向滚动。

<figure class="photo" style="max-width:676px">
  <a href="img/workbench/result.png"><img src="img/workbench/result.png" alt="此例 16/16 包含 15 只舵机和 IMU。测试后点「导出报告（JSON）」，文件名加上「装壳前」。" width="1352" height="706" style="height:auto" loading="lazy"></a>
  <figcaption>此例 16/16 包含 15 只舵机和 IMU。测试后点「导出报告（JSON）」，文件名加上「装壳前」。</figcaption>
</figure>

<figure class="photo" style="max-width:675px">
  <a href="img/workbench/bus.png"><img src="img/workbench/bus.png" alt="总线详情按 ID 排列。看失败次数，再对照同一行的电压、状态和位置。" width="1350" height="372" style="height:auto" loading="lazy"></a>
  <figcaption>总线详情按 ID 排列。看失败次数，再对照同一行的电压、状态和位置。</figcaption>
</figure>

<figure class="photo" style="max-width:676px">
  <a href="img/workbench/imu-result.png"><img src="img/workbench/imu-result.png" alt="IMU 摘要显示频率、俯仰和横滚。点「全部读数」可以查看原始结果。" width="1352" height="238" style="height:auto" loading="lazy"></a>
  <figcaption>IMU 摘要显示频率、俯仰和横滚。点「全部读数」可以查看原始结果。</figcaption>
</figure>

<figure class="photo" style="max-width:367px">
  <a href="img/workbench/tof.png"><img src="img/workbench/tof.png" alt="示例中心约 401 mm，两个角落是灰色无效区。先换更大的纸、改变距离，看无效位置是否固定。" width="734" height="580" style="height:auto" loading="lazy"></a>
  <figcaption>示例中心约 401 mm，两个角落是灰色无效区。先换更大的纸、改变距离，看无效位置是否固定。</figcaption>
</figure>


六项的判定标准见[新手教程](tutorial.html#step5)。必须先解决无应答和供电故障。若只有位置超单圈，先记下编号，保持卸力，装好后按[映射前粗调](#wrap)处理。

## 第四步　关机断电再组装 {#assembly}

托稳、卸力，在鸭子的 SSH 终端执行 `sudo poweroff`。等待系统完成关机，拔下电池。给出线贴左右标签，按脚掌、小腿、膝、髋、躯干、颈、头和嘴的顺序装配。查看[两块板安装实拍](assembly.html#pdb)。

合盖前用手机打光，重点复查这四处。

1. [摄像头排线](assembly.html#camera-tof)的 22 针端接 CAM2，15 针端接 IMX219。两头分别看金属触点，确认卡扣已锁。
2. 摄像头背板的螺丝头和尖端都不能顶到成排的电阻、电容或对面的主控板。
3. HAT J5 TOF 按 1 至 4 脚依次核对 3V3、GND、SCL、SDA。逐根对到模块的焊盘名。
4. 检查 PDB 背面排针、焊点和电池背板螺丝的间隙。垫圈装好，轻按固定处时金属之间仍不接触。

## 第五步　装好后复扫 {#recheck}

断电接回左右腿、颈头嘴三路。支撑躯干，腿和头能自由活动。开机后通常会自动连回第三步的 Wi-Fi。核对 IP，点击「重连代理」，按[普通扫描与六项体检](#test)再测一次，存为「装壳后」。

| 现在看到什么 | 去哪里 |
|---|---|
| 某只无应答或模式读不到 | 先查串线、供电、ID 和波特率。不要用写零位处理掉线。 |
| 模式为 4 | 先做下面的模式检查和修正。 |
| 能应答但位置越界，不能摆动 | 跳到[先救回粗零位](#wrap)。 |
| 模式和位置都正常 | 直接做[关节映射](#map)。 |

### 模式 4 怎么改成 0 {#mode}

**先支撑、全部卸力，再停止 robotd。** 切到「零位标定」，先点「检查舵机模式」。工作台按当前配置里的 15 个 ID 检查。只检查不会写舵机。没有这两个入口时，重新下载完整仓库，关闭旧终端，用新目录启动。

<figure class="photo" style="max-width:657px">
  <a href="img/workbench/modes.png"><img src="img/workbench/modes.png" alt="模式 4 的 ID 会列出来。只有发现这类舵机时，才显示「将模式 4 改为模式 0」。" width="1314" height="178" style="height:auto" loading="lazy"></a>
  <figcaption>模式 4 的 ID 会列出来。只有发现这类舵机时，才显示「将模式 4 改为模式 0」。</figcaption>
</figure>

<figure class="photo" style="max-width:657px">
  <a href="img/workbench/modes-fixed.png"><img src="img/workbench/modes-fixed.png" alt="核对编号再确认。这里已把 ID 7 改为模式 0，保留原来的 ID、限位、波特率和零位。" width="1314" height="178" style="height:auto" loading="lazy"></a>
  <figcaption>核对编号再确认。这里已把 ID 7 改为模式 0，保留原来的 ID、限位、波特率和零位。</figcaption>
</figure>

<figure class="photo" style="max-width:657px">
  <a href="img/workbench/modes-ok.png"><img src="img/workbench/modes-ok.png" alt="再检查一次，等看到 15 只都是模式 0。只做模式检查时不用点「开始标定」。" width="1314" height="178" style="height:auto" loading="lazy"></a>
  <figcaption>再检查一次，等看到 15 只都是模式 0。只做模式检查时不用点「开始标定」。</figcaption>
</figure>


如果看到「未确认卸力」「未读到模式」或不支持的型号，按具体 ID 处理。不要强行写其他寄存器。要单独核对时，在普通扫描结果中点舵机行，点「重读」，查看地址 9、11、33。

<figure class="photo" style="max-width:747px">
  <a href="img/workbench/reg-limits.png"><img src="img/workbench/reg-limits.png" alt="限位地址 9 和 11 一般为 0 和 4095。先读左侧的值，无需点「写」。" width="1494" height="180" style="height:auto" loading="lazy"></a>
  <figcaption>限位地址 9 和 11 一般为 0 和 4095。先读左侧的值，无需点「写」。</figcaption>
</figure>

<figure class="photo" style="max-width:747px">
  <a href="img/workbench/reg-mode.png"><img src="img/workbench/reg-mode.png" alt="地址 33 是运行模式，40 是扭矩开关。此图模式 0、扭矩 0。" width="1494" height="332" style="height:auto" loading="lazy"></a>
  <figcaption>地址 33 是运行模式，40 是扭矩开关。此图模式 0、扭矩 0。</figcaption>
</figure>


## 黄色 ID、跨圈或零位偏移过大 {#wrap}

**黄色或橙色也会标出正在辨认的舵机。** 先看旁边的文字。能摆动并提示「哪个关节动了」就继续映射。位置低于 0 或高于 4095，才按下面的越界流程处理。

<figure class="photo" style="max-width:663px">
  <a href="img/workbench/turn.png"><img src="img/workbench/turn.png" alt="ID 7 读到 4099，说明它有应答，但读数已超出单圈。不要按「回中」。" width="1326" height="174" style="height:auto" loading="lazy"></a>
  <figcaption>ID 7 读到 4099，说明它有应答，但读数已超出单圈。不要按「回中」。</figcaption>
</figure>

<figure class="photo" style="max-width:670px">
  <a href="img/workbench/map-turn.png"><img src="img/workbench/map-turn.png" alt="如果映射页明确提示多圈，先停止摆动。没有看清动作时，不要猜关节名称。" width="1340" height="236" style="height:auto" loading="lazy"></a>
  <figcaption>如果映射页明确提示多圈，先停止摆动。没有看清动作时，不要猜关节名称。</figcaption>
</figure>


### 新机映射前，临时保存一次全身粗零位

只适用于**尚未精标的新机**。先确认 15 个不同 ID 都稳定应答，配置里的 ID 集合和实物相同，模式已经是 0。旧机只修单轴时，不要覆盖全身。

1. 托稳躯干，先在总览尝试「启动 robotd」，再点「零位标定 → 开始标定」。如果 robotd 因偏移过大起不来，仍可进入标定页，工作台会尝试直读总线。必须先确认已卸力，15 轴能读出，配置已加载。
2. 「参考」选「零位」。让双腿竖直向下，脚掌与小腿垂直，脚尖向前，脖子竖直，头摆正，嘴自然合拢。此时先不按关节名做单轴微调。
3. 依次点「记录全身粗零位」和「保存零位」。等出现已保存、同步中位及备份信息。**不要点回零位或保存并回 home**。

<figure class="photo" style="max-width:592px">
  <a href="img/workbench/cal-idle.png"><img src="img/workbench/cal-idle.png" alt="记录之前先看「参考」是否选了零位。没有新草稿时，「保存零位」会是灰色。" width="1184" height="310" style="height:auto" loading="lazy"></a>
  <figcaption>记录之前先看「参考」是否选了零位。没有新草稿时，「保存零位」会是灰色。</figcaption>
</figure>

<figure class="photo" style="max-width:592px">
  <a href="img/workbench/cal-draft.png"><img src="img/workbench/cal-draft.png" alt="出现「有未保存的零位草稿」后，还需点击框出的「保存零位」。" width="1184" height="310" style="height:auto" loading="lazy"></a>
  <figcaption>出现「有未保存的零位草稿」后，还需点击框出的「保存零位」。</figcaption>
</figure>

<figure class="photo" style="max-width:592px">
  <a href="img/workbench/cal-save.png"><img src="img/workbench/cal-save.png" alt="成功时核对写入的 ID 和备份路径。两种受支持的舵机会把这次记录的机械零位对到 2048。" width="1184" height="344" style="height:auto" loading="lazy"></a>
  <figcaption>成功时核对写入的 ID 和备份路径。两种受支持的舵机会把这次记录的机械零位对到 2048。</figcaption>
</figure>


**保存后**，等重启结束，关掉标定页，确认已卸力，再停止 robotd。回舵机页重新扫描。姿势没动时，刚校过的轴应接近 2048。仍提示清除圈数或读回失败时，记录失败 ID，正常关机后给舵机彻底断电，复查那一轴。
完成映射后仍要核对方向并正式标定。写入中位后要保留同批的配置和中位备份，仅恢复旧 TOML 可能改变机械零位。

## 一只一只做关节映射 {#map}

普通扫描只读，「扫描并开始」在确认后会摆动第一只。让鸭子平躺或托住躯干，头、腿和嘴都有空间。先卸力再停 robotd。若页面留着另一只鸭子的旧映射，先截图留档，再清空映射。

<figure class="photo" style="max-width:692px">
  <a href="img/workbench/map-start.png"><img src="img/workbench/map-start.png" alt="在「舵机 → 关节映射」取消「点完自动摆下一只」，再点「扫描并开始」。" width="1384" height="308" style="height:auto" loading="lazy"></a>
  <figcaption>在「舵机 → 关节映射」取消「点完自动摆下一只」，再点「扫描并开始」。</figcaption>
</figure>

<figure class="photo" style="max-width:674px">
  <a href="img/workbench/map-one.png"><img src="img/workbench/map-one.png" alt="上面是当前 ID，下面是实际关节。先看清哪一个轴动，再点它。没看清点「再摆一次」。" width="1348" height="706" style="height:auto" loading="lazy"></a>
  <figcaption>上面是当前 ID，下面是实际关节。先看清哪一个轴动，再点它。没看清点「再摆一次」。</figcaption>
</figure>


左右以鸭子自身为准。偏航是转向，横滚是向两侧歪，俯仰是向前后摆。辨认脖子时看颈根和头之间的相对角度。动的是哪根轴，就选哪根轴。

<figure class="photo" style="max-width:677px">
  <a href="img/workbench/map-mouth.png"><img src="img/workbench/map-mouth.png" alt="例子里 ID 8 摆动时只有嘴张合，所以点中间一列「嘴」。不要照抄示例编号。" width="1354" height="776" style="height:auto" loading="lazy"></a>
  <figcaption>例子里 ID 8 摆动时只有嘴张合，所以点中间一列「嘴」。不要照抄示例编号。</figcaption>
</figure>

<figure class="photo" style="max-width:677px">
  <a href="img/workbench/map-next.png"><img src="img/workbench/map-next.png" alt="ID 8 变绿，9 成为下一只。关掉自动摆动后，点上方 ID 9 标签才会摆它。" width="1354" height="268" style="height:auto" loading="lazy"></a>
  <figcaption>ID 8 变绿，9 成为下一只。关掉自动摆动后，点上方 ID 9 标签才会摆它。</figcaption>
</figure>

<figure class="photo" style="max-width:677px">
  <a href="img/workbench/map-done.png"><img src="img/workbench/map-done.png" alt="15 个都登记后，托稳再点「左右对照核对」。同名关节先左后右依次动，观察实物与框选项是否一致。" width="1354" height="662" style="height:auto" loading="lazy"></a>
  <figcaption>15 个都登记后，托稳再点「左右对照核对」。同名关节先左后右依次动，观察实物与框选项是否一致。</figcaption>
</figure>

<figure class="photo" style="max-width:677px">
  <a href="img/workbench/map-write.png"><img src="img/workbench/map-write.png" alt="核对后选 B「不改 ID」，点「把上面这行写进机器人配置」。等页面显示备份和重启提示。" width="1354" height="502" style="height:auto" loading="lazy"></a>
  <figcaption>核对后选 B「不改 ID」，点「把上面这行写进机器人配置」。等页面显示备份和重启提示。</figcaption>
</figure>


点错时点上方对应 ID，重摆后再点实际关节。被占用的旧 ID 会退回待认。保存后关闭旧标定页，按 Ctrl+C 停电脑上的工作台，用同一 IP 重新启动。先检查总览里的关节表。

<figure class="photo" style="max-width:674px">
  <a href="img/workbench/map-confirm.png"><img src="img/workbench/map-confirm.png" alt="重新读取配置的示例。这里头偏航是 10，嘴是 8，符合刚才的实际登记。" width="1348" height="290" style="height:auto" loading="lazy"></a>
  <figcaption>重新读取配置的示例。这里头偏航是 10，嘴是 8，符合刚才的实际登记。</figcaption>
</figure>


## 正式标定方向和零位 {#zero}

先支撑并确认已卸力，停 robotd 再检查模式。点「开始标定」，工作台会尝试启动 robotd，首次连接会全身卸力。也可以在总览手动启动。不要在两个窗口同时操作。

<figure class="photo" style="max-width:718px">
  <a href="img/workbench/zentry.png"><img src="img/workbench/zentry.png" alt="选「零位标定」。先检查模式，确认都为 0 后点「开始标定」。" width="1436" height="752" style="height:auto" loading="lazy"></a>
  <figcaption>选「零位标定」。先检查模式，确认都为 0 后点「开始标定」。</figcaption>
</figure>

<figure class="photo" style="max-width:568px">
  <a href="img/workbench/zlink.png"><img src="img/workbench/zlink.png" alt="默认工作台在 8780，标定在 8781。嵌入框较小时，点旁边的链接单独打开。" width="1136" height="80" style="height:auto" loading="lazy"></a>
  <figcaption>默认工作台在 8780，标定在 8781。嵌入框较小时，点旁边的链接单独打开。</figcaption>
</figure>

<figure class="photo" style="max-width:767px">
  <a href="img/workbench/cal-direction.png"><img src="img/workbench/cal-direction.png" alt="点关节行的名称，如「左膝」。看「实机°」和「差°」，不要先点「反向」。" width="1534" height="590" style="height:auto" loading="lazy"></a>
  <figcaption>点关节行的名称，如「左膝」。看「实机°」和「差°」，不要先点「反向」。</figcaption>
</figure>

<figure class="photo" style="max-width:805px">
  <a href="img/workbench/cal-views.png"><img src="img/workbench/cal-views.png" alt="正面和侧面是当前姿态，第三张是所选关节向正方向多转 20° 的预览。预览不会让电机转动。" width="1610" height="740" style="height:auto" loading="lazy"></a>
  <figcaption>正面和侧面是当前姿态，第三张是所选关节向正方向多转 20° 的预览。预览不会让电机转动。</figcaption>
</figure>


1. 核方向时要有实时读数。保持卸力，手动让这一轴朝预览方向动一点。若其他行变化，返回映射。若这行对、方向反，点「反向」并再试。嘴张开时读数应变大。
2. 全部核完，按零位参考图摆好 15 轴，点「记录全身粗零位」。后面只修偏的轴，重新记录全身会覆盖精调。
3. 例如只改左膝，先点左膝行，单独摆正它，再点「记录左膝的零位」。托稳卸力后保存。

<figure class="photo" style="max-width:592px">
  <a href="img/workbench/cal-one.png"><img src="img/workbench/cal-one.png" alt="按钮会跟着所选关节改名。要修哪一轴，先确认按钮上就是那一轴。" width="1184" height="310" style="height:auto" loading="lazy"></a>
  <figcaption>按钮会跟着所选关节改名。要修哪一轴，先确认按钮上就是那一轴。</figcaption>
</figure>


## 滑杆微调后怎么保存 {#fine}

**回零位 → 调一个滑杆 → 卸力并应用微调 → 回零位复查 → 卸力 → 保存零位。**

<figure class="photo" style="max-width:592px">
  <a href="img/workbench/cal-prehold.png"><img src="img/workbench/cal-prehold.png" alt="让姿势接近零位，托稳躯干，脚离地。点「回零位」让各轴上力并自动打开滑杆。" width="1184" height="310" style="height:auto" loading="lazy"></a>
  <figcaption>让姿势接近零位，托稳躯干，脚离地。点「回零位」让各轴上力并自动打开滑杆。</figcaption>
</figure>

<figure class="photo" style="max-width:620px">
  <a href="img/workbench/cal-holding.png"><img src="img/workbench/cal-holding.png" alt="滑杆接管时，模型和表格显示接管之前的读数。此时看实物和滑杆右侧的角度。" width="1240" height="102" style="height:auto" loading="lazy"></a>
  <figcaption>滑杆接管时，模型和表格显示接管之前的读数。此时看实物和滑杆右侧的角度。</figcaption>
</figure>

<figure class="photo" style="max-width:592px">
  <a href="img/workbench/cal-slider.png"><img src="img/workbench/cal-slider.png" alt="示例把头偏航轻调 0.5°。先移一格看方向，满意后托好躯干，点「卸力并应用微调」。" width="1184" height="1010" style="height:auto" loading="lazy"></a>
  <figcaption>示例把头偏航轻调 0.5°。先移一格看方向，满意后托好躯干，点「卸力并应用微调」。</figcaption>
</figure>


1. 上力时不要硬掰。若方向不对，先把滑杆退回原值。大角度错位先卸力查安装和方向。
2. 首次微调由工作台切换总线。不要来回手动启动或停止 robotd。
3. 「卸力并应用微调」把修正存入本页草稿。它还没有把参数保存到鸭子。

<figure class="photo" style="max-width:592px">
  <a href="img/workbench/cal-applied.png"><img src="img/workbench/cal-applied.png" alt="出现「已计入本页零位」后，再点「回零位」检查头是不是回正。" width="1184" height="696" style="height:auto" loading="lazy"></a>
  <figcaption>出现「已计入本页零位」后，再点「回零位」检查头是不是回正。</figcaption>
</figure>

<figure class="photo" style="max-width:592px">
  <a href="img/workbench/cal-release.png"><img src="img/workbench/cal-release.png" alt="这次如果只检查、没有新改动，点「卸力」。若又动了滑杆，仍然要点「卸力并应用微调」。" width="1184" height="394" style="height:auto" loading="lazy"></a>
  <figcaption>这次如果只检查、没有新改动，点「卸力」。若又动了滑杆，仍然要点「卸力并应用微调」。</figcaption>
</figure>

<figure class="photo" style="max-width:592px">
  <a href="img/workbench/cal-store.png"><img src="img/workbench/cal-store.png" alt="结束保持后点「保存零位」。还有未保存提示时，先别关页面。" width="1184" height="310" style="height:auto" loading="lazy"></a>
  <figcaption>结束保持后点「保存零位」。还有未保存提示时，先别关页面。</figcaption>
</figure>

<figure class="photo" style="max-width:592px">
  <a href="img/workbench/cal-stored.png"><img src="img/workbench/cal-stored.png" alt="出现保存与备份路径后再关页面。同步列表只列需要改中位的轴，编号取决于实际映射。" width="1184" height="344" style="height:auto" loading="lazy"></a>
  <figcaption>出现保存与备份路径后再关页面。同步列表只列需要改中位的轴，编号取决于实际映射。</figcaption>
</figure>


## 站姿 home 与关节零位 {#home}

<figure class="photo" style="max-width:592px">
  <a href="img/workbench/cal-both.png"><img src="img/workbench/cal-both.png" alt="「回站姿 home」读取已保存的配置。「保存并回 home」先写入草稿，再上力到站姿。" width="1184" height="310" style="height:auto" loading="lazy"></a>
  <figcaption>「回站姿 home」读取已保存的配置。「保存并回 home」先写入草稿，再上力到站姿。</figcaption>
</figure>

<figure class="photo" style="max-width:592px">
  <a href="img/workbench/cal-reference.png"><img src="img/workbench/cal-reference.png" alt="上排「站姿 home」只切换参考图和记录方式。下排「回站姿 home」才会让鸭子运动。" width="1184" height="344" style="height:auto" loading="lazy"></a>
  <figcaption>上排「站姿 home」只切换参考图和记录方式。下排「回站姿 home」才会让鸭子运动。</figcaption>
</figure>

<figure class="photo" style="max-width:780px">
  <a href="img/workbench/cal-hometop.png"><img src="img/workbench/cal-hometop.png" alt="站姿参考。脚在髋前方，脚底平放。颈与头的俯仰互相补偿，头仍接近水平。" width="1560" height="726" style="height:auto" loading="lazy"></a>
  <figcaption>站姿参考。脚在髋前方，脚底平放。颈与头的俯仰互相补偿，头仍接近水平。</figcaption>
</figure>


先托稳让脚离地，检查左右姿态，再把双脚轻放在同一水平面上。比较脚跟前后、脚尖方向和脚底是否平贴。发现偏差，一次只改一轴。不要把站姿当成全身零位记录。

## 启用服务、配手柄和试走 {#gamepad}

回 home 只检查姿势。确认标定已经写入，托稳后打开「总览 → 行走与手柄」。

<figure class="photo" style="max-width:690px">
  <a href="img/workbench/services.png"><img src="img/workbench/services.png" alt="点击「启用整机服务」，允许工作台加载当前机型的策略和手柄服务。" width="1380" height="352" style="height:auto" loading="lazy"></a>
  <figcaption>点击「启用整机服务」，允许工作台加载当前机型的策略和手柄服务。</figcaption>
</figure>

<figure class="photo" style="max-width:690px">
  <a href="img/workbench/enabled.png"><img src="img/workbench/enabled.png" alt="确认手柄服务运行中、有行走策略。策略文件名随 1910 和 2915 版本不同。" width="1380" height="178" style="height:auto" loading="lazy"></a>
  <figcaption>确认手柄服务运行中、有行走策略。策略文件名随 1910 和 2915 版本不同。</figcaption>
</figure>

<figure class="photo" style="max-width:738px">
  <a href="img/workbench/pair.png"><img src="img/workbench/pair.png" alt="BSP-G6 拨到 X 档，长按 Home 约 3 秒到快闪。回「总览」顶部的「机器人」卡片点「配对新手柄」。" width="1476" height="570" style="height:auto" loading="lazy"></a>
  <figcaption>BSP-G6 拨到 X 档，长按 Home 约 3 秒到快闪。回「总览」顶部的「机器人」卡片点「配对新手柄」。</figcaption>
</figure>

<figure class="photo" style="max-width:375px">
  <a href="img/workbench/pair-msg.png"><img src="img/workbench/pair-msg.png" alt="页面显示已配对并连接。若提示按 Home 回连，短按一次 Home。" width="750" height="98" style="height:auto" loading="lazy"></a>
  <figcaption>页面显示已配对并连接。若提示按 Home 回连，短按一次 Home。</figcaption>
</figure>


**按实装经验，第一次配好后完整断电一次。** 先托住并卸力，正常关机，系统停止后拔掉电池。关手柄。鸭子重新开机，等服务启动，再短按 Home 回连。

把鸭子放到防滑空地上，手扶稳躯干。短按 **Start** 开行走控制，等站稳再轻推左摇杆，走一两步就松开。若摇杆只动头或躯干，检查是否处在 Y 或 B 模式。参见[手柄按键图](tutorial.html#gamepad-bsp-g6)。

## 选做　为兼容的 PDB 烧录 IMU {#imu}

已经能读到 200 且 IMU 体检通过就跳过。本页的固件只对应 [STM32G031F8P6 与 LSM6DSV16X 组合](https://github.com/Animan-AI/DuckBuddy/tree/main/firmware/imu-feetech)。主控系统卡和 PDB 固件分开处理。先核对芯片、SWD 接口和供电。

<figure class="photo" style="max-width:718px">
  <a href="img/workbench/flash.png"><img src="img/workbench/flash.png" alt="点「IMU 固件」。先看芯片和工具状态，再按按钮 1 构建、2 找 ST-Link、3 烧录。确认上一步成功再继续。" width="1436" height="1074" style="height:auto" loading="lazy"></a>
  <figcaption>点「IMU 固件」。先看芯片和工具状态，再按按钮 1 构建、2 找 ST-Link、3 烧录。确认上一步成功再继续。</figcaption>
</figure>

<figure class="photo" style="max-width:673px">
  <a href="img/workbench/flashed.png"><img src="img/workbench/flashed.png" alt="下载带校验，复位后任务显示完成。这里验证写入流程，传感器读数还要另测。" width="1346" height="294" style="height:auto" loading="lazy"></a>
  <figcaption>下载带校验，复位后任务显示完成。这里验证写入流程，传感器读数还要另测。</figcaption>
</figure>

<figure class="photo" style="max-width:670px">
  <a href="img/workbench/fw-check.png"><img src="img/workbench/fw-check.png" alt="断电拆探针，恢复机器人总线，连代理，托稳卸力并停止 robotd，再点「4. 经总线核对」。板子静止时复测 IMU。" width="1340" height="196" style="height:auto" loading="lazy"></a>
  <figcaption>断电拆探针，恢复机器人总线，连代理，托稳卸力并停止 robotd，再点「4. 经总线核对」。板子静止时复测 IMU。</figcaption>
</figure>


[返回装机路线](#usb)　[物料清单](bom.html)　[组装实拍](assembly.html)　[新手教程](tutorial.html)　[工作台源码](https://github.com/Animan-AI/DuckBuddy/tree/main/tools/bringup)
