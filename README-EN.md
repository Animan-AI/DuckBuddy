<p align="center">
  <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en"><picture>
    <source media="(max-width: 560px)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/film/cover-mob-en.jpg">
    <img src="docs/media/film/cover-en.jpg" width="100%" alt="DuckBuddy, an open-source bipedal robot duck. Play From a Pulse to a First Step, 1 minute 57 seconds.">
  </picture></a>
</p>

<p align="center">
  <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en"><b>Play film</b></a> · <a href="https://animan-ai.github.io/DuckBuddy/">Project</a> · <a href="https://animan-ai.github.io/DuckBuddy/bom.html">Parts</a> · <a href="https://animan-ai.github.io/DuckBuddy/workbench.html"><b>Build</b></a> · <a href="https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r16">r16</a> · <a href="README.md">中文</a>
</p>

**DuckBuddy** is an open-source, two-legged robot duck you can build yourself. Call Xiaolan’s name and it turns to find you. Ask Doudou to sit and it answers “Okay!”, then stretches its feet out in front.

We started with [Pollen Robotics’ Microduck](https://github.com/pollen-robotics/microduck). Inside a body about 25 cm tall, we fitted an **Orange Pi Zero 3W, two boards we designed and 15 Feetech servos**. The 2S and 3S builds share a system image, each with five motion policies trained for its hardware.

<p align="center">
  <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en&amp;t=68"><picture><source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/film/step.jpg"><img src="docs/media/film/step.gif" width="32%" alt="Xiaohei walks across a tile joint"></picture></a>
  <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en&amp;t=75"><picture><source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/film/listen.jpg"><img src="docs/media/film/listen.gif" width="32%" alt="Xiaolan turns toward the person calling"></picture></a>
  <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en&amp;t=96.5"><picture><source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/film/roll.jpg"><img src="docs/media/film/roll.gif" width="32%" alt="The last leg of the three-duck forward-roll relay"></picture></a>
</p>

<p align="center"><a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en&amp;t=68">01:08 Steps</a> · <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en&amp;t=75">01:15 Turn</a> · <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en&amp;t=96.5">01:36 Roll</a></p>

On October 28, 2026, Xiaohei wobbled across a seam between two floor tiles. The clip we shared with the DuckBuddy group that night was just 13 seconds long. We kept the sound of those green feet in the film.<br>
[Download the film · 1080p MP4](https://animan-ai.github.io/DuckBuddy/film/duckbuddy.mp4) · [Film notes and credits](docs/film.md#film-notes) · [Earlier voice sequence demo](https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/docs/media/demo.mp4)

## Two custom boards inside one duck

[![The HAT in the head handles audio, ranging and the servo bus. The PDB in the body distributes power and reports orientation. Watch the assembly.](docs/media/showcase/boards-en.jpg)](https://animan-ai.github.io/DuckBuddy/film/?lang=en&t=39)

**In the head**, our HAT stacks onto an Orange Pi Zero 3W. It supplies 5 V to the computer and connects the dual microphones, speaker, 8×8 ToF sensor and servo bus. On the faceplate, the IMX219 camera connects over MIPI CSI beside the ToF window.

**In the body**, the PDB routes power and data to three branches with five servos each, one for each leg and one for the head. We made the IMU the **16th bus device, ID 200**. The computer reads joint positions and body orientation on the same 500 kbps bus. `robotd` updates motion targets 50 times a second.

**On the computer**, we moved from the reference board’s [quad-core RK3566](https://docs.radxa.com/en/zero/zero3) to an [Allwinner A733](https://www.allwinnertech.com/index.php?a=index&c=product&id=139&solveid=34) with two Cortex-A76 cores, six Cortex-A55 cores and 4 GB of board memory. Speech recognition and motion inference run locally. The chip’s **3 TOPS NPU** is available to developers porting vision models.

We publish the [electrical interfaces](docs/hardware/INTERFACE-CN.md), [wiring photos](https://animan-ai.github.io/DuckBuddy/assembly.html#pdb-hat-wiring) and [IMU firmware](firmware/imu-feetech/README.md). PCB production files are private. You can build to the documented interfaces or ask the maintainers about assembled boards.

## Two servo families, ten trained policies

Xiaohei and Xiaobai taught us why the details of a servo matter. A current reading of 100 means **65 mA** on the HD-1910 and **650 mA** on the HL-2915. We adapted the [bus driver](duck-control/src/feetech.rs), tuned [joint gains on hardware](deploy/opi-image/r16/duck-model) and trained policies in simulation using a model of each body and actuator.

| | HD-1910 · 2S | HL-2915 · 3S |
|---|---|---|
| Robot | Xiaohei · r16 default | Xiaobai · switch models in the workbench overview |
| Battery | Standard 2S LiPo, 8.4 V full | 3S LiPo or compatible 3S LiHV |
| Print | [1910 Bambu Studio project](https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/hardware/print/DuckBuddy_1910.3mf) | [2915 Bambu Studio project](https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/hardware/print/DuckBuddy_2915.3mf) |
| Develop | [MuJoCo](hardware/rev-a/mjcf-hd1910/) · [Configuration](deploy/opi-image/r16/walk-hd1910.toml) | [MuJoCo](hardware/rev-a/mjcf/) · [Configuration](deploy/opi-image/r16/walk-hl2915.toml) |
| Walk | [9497](training/policies/hd1910_walk_m6_lateral_9497.onnx) | [6149](training/policies/hl2915_walk_stride_style_6149.onnx) |
| Get up | [13995](training/policies/hd1910_standup_clearance_13995.onnx) | [10250](training/policies/hl2915_standup_limited_10250.onnx) |
| Sit and stand | [8997](training/policies/hd1910_m6_sitstand_8997.onnx) | [3999](training/policies/hl2915_sitstand_v4bl_3999.onnx) |
| Pick up | [8497](training/policies/hd1910_m6_ground-pick_8497.onnx) | [8200](training/policies/hl2915_tissue_contact_8200.onnx) |
| Forward roll | [11497](training/policies/hd1910_m6_roulade_11497.onnx) | [13200](training/policies/hl2915_leg_drive_v2_13200.onnx) |

The numbers link to the ONNX files shipped in r16. Calibration, mass and floor surface affect how a physical build performs. Skating requires separate feet. The family greeting and key search at the end of the film are project ideas.

> **Before connecting a battery, match the servo model and HAT version.** Use only a standard 2S LiPo for HD-1910. A software setting cannot change a board’s voltage rating. [Check the parts list](https://animan-ai.github.io/DuckBuddy/bom.html#battery).

<details>
<summary>From Xiaobai to Xiaohei, the two hardware builds</summary>

- [October 18, 2026](https://github.com/Animan-AI/DuckBuddy/blob/ef1a58cb338861b1005748af3bf6b2091c0b127a/README-CN.md#L13-L19). We published Xiaobai’s Orange Pi and HL-2915 build while work on HD-1910 was underway.
- October 28. Xiaohei took its first steps. By [November 4](https://github.com/Animan-AI/DuckBuddy/blob/1dd177baa8a7d1ac6d6ca47693c80eb1b005e0ed/site/content/index.html#L58-L64), the project page explained how to select the 2S build for walking. Sit-to-stand was still in training.
- [r16](deploy/opi-image/r16/) brings both sets of policies, tuned parameters and the console together. Both builds use the same setup tools.

</details>

## How does it know where to look?

[![Sound direction, offline speech, face detection and behavior. Watch the sensing sequence.](docs/media/showcase/sense-en.jpg)](https://animan-ai.github.io/DuckBuddy/film/?lang=en&t=45.6)

- **Locating a voice.** The [two-microphone algorithm](tools/voiced/doa.py) compares arrival times to estimate which side you’re on. When the [camera finds a face](tools/visiond/faces.py), the duck can adjust its gaze.
- **Following an instruction offline.** [GTCRN and SenseVoice](tools/voiced/hearing.py) clean up the sound and transcribe Mandarin on the board. The film visualizes the same recording of “Doudou, turn around” before and after denoising.
- **Looking around on its own.** Curiosity, energy and mood evolve in the [life layer](tools/lifed/core.py). The [attention system](tools/lifed/attention.py) remembers where the duck just looked and weighs new sounds, moving objects and places it hasn’t inspected lately. When tired, it rests.

On the same network, open `http://<robot-ip>:8088` on your phone to steer, turn the head independently, see the camera feed, take pictures, check all 15 joints or change your duck’s name and voice. Open-ended chat, image questions and online speech synthesis require configured services. [Console source](deploy/opi-image/r16/console/) · [Model and voice setup](https://animan-ai.github.io/DuckBuddy/tutorial.html#online-model)

## Build your own DuckBuddy

**[61-page illustrated manual · PDF](https://animan-ai.github.io/DuckBuddy/downloads/duckbuddy-r16-assembly-guide.pdf)** · [Editable Word file](https://animan-ai.github.io/DuckBuddy/downloads/duckbuddy-r16-assembly-guide.docx) · [Workbench walkthrough](https://animan-ai.github.io/DuckBuddy/workbench.html) · [First boot, charging and daily use](docs/robot/GETTING-STARTED-CN.md). These guides are in Chinese.

| # | What to do | What to check |
|---|---|---|
| 01 | [Choose parts](https://animan-ai.github.io/DuckBuddy/bom.html) and [set each servo ID](https://animan-ai.github.io/DuckBuddy/workbench.html#usb) with a Feetech USB adapter | 15 distinct IDs, all at 500 kbps |
| 02 | [Download r16](https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r16) and [flash the microSD card](https://animan-ai.github.io/DuckBuddy/tutorial.html#step1) | Verify the written card. For r9–r15, see [in-place upgrades](deploy/opi-image/r16/). |
| 03 | Wire the electronics, [join Wi-Fi](https://animan-ai.github.io/DuckBuddy/workbench.html#wifi), [set up SSH](https://animan-ai.github.io/DuckBuddy/workbench.html#ssh) and open the [workbench](tools/bringup/README.md) | Check all servos, the IMU, microphones, speaker, camera and ToF before closing the shells. |
| 04 | Disconnect power and [assemble the robot](https://animan-ai.github.io/DuckBuddy/assembly.html) | Reconnect all three branches and compare scans. |
| 05 | [Map the joints](https://animan-ai.github.io/DuckBuddy/workbench.html#map), [calibrate](https://animan-ai.github.io/DuckBuddy/workbench.html#zero) and [pair a controller](https://animan-ai.github.io/DuckBuddy/workbench.html#gamepad) | Support the body while checking the standing pose, then test on clear level ground. |

<details>
<summary><b>Build FAQ</b> · Yellow IDs, zero vs. home, and the two web interfaces</summary>

- **Yellow IDs during mapping?** Follow the [coarse zero procedure](https://animan-ai.github.io/DuckBuddy/workbench.html#wrap), save, then stop `robotd` before rescanning. Check joint directions and calibrate again after mapping.
- **Joint zero or home?** Zero is the mechanical alignment reference. Home is the standing pose. [Save slider adjustments](https://animan-ai.github.io/DuckBuddy/workbench.html#fine) before leaving calibration. Keep the two poses distinct.
- **Which web page?** The PC workbench uses `127.0.0.1:8780` and opens calibration on port 8781. The robot’s daily control panel is on port 8088 at its own IP.
- **Original Microduck?** r16 targets the Orange Pi and Feetech builds. The upstream Dynamixel driver is still in the tree. We have not tested it on the original hardware.

</details>

## Where to start developing

| Goal | Entry points |
|---|---|
| Train a first standing policy on a PC | [HD-1910 classroom kit · ZIP](https://animan-ai.github.io/DuckBuddy/downloads/duckbuddy-hd1910-classroom.zip) · [Classroom guide](https://animan-ai.github.io/DuckBuddy/tutorial.html#classroom) |
| Teach it a new move | [Training setup](training/README.md) · [BAM actuators](training/bam/) · [r16 recipes](training/r16_skills/) · [Controller](robotd/src/control.rs) |
| Change its habits, attention or voice | [Persona](tools/persona/) · [Life](tools/lifed/) · [Hearing](tools/voiced/) · [Vision](tools/visiond/) · [First project with an AI agent](https://animan-ai.github.io/DuckBuddy/tutorial.html#ai-development) |
| Rebuild the image or design your own boards | [Build and upgrade r16](deploy/opi-image/r16/) · [Interfaces](docs/hardware/INTERFACE-CN.md) · [Firmware](firmware/imu-feetech/) · [r14 archive](https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r14) |

<details>
<summary><b>Developer view</b> · From a voice command to the joints</summary>

```mermaid
flowchart LR
  Audio["Microphones · voiced"] -->|Bearing and words| Life["Life layer · lifed"]
  Vision["Camera · visiond"] -->|Faces and motion| Life
  ToF["Ranging · tofd"] --> Life
  Web["Browser · duckweb"] <--> Life
  Life -.-> Model["Optional model service"]
  Life -->|Actions| Control["robotd · 50 Hz"]
  Pad["Gamepad · padd"] -->|Priority override| Control
  Policy["ONNX policies"] --> Control
  Control <--> Bus["15 servos and IMU"]
  Control -->|Pose and temperature| Life
```

[Gamepad commands](padd/) take priority over autonomous behavior. [The controller](robotd/) owns the bus and handles signal loss, battery, thermal and fall protection. The policy’s 14 outputs move the legs, neck and head. The controller drives the beak separately.

</details>

## Join the community

[Open an issue](https://github.com/Animan-AI/DuckBuddy/issues) with your build and steps to reproduce a problem, or follow the [contribution guide](CONTRIBUTING.md). Current areas of work include gait tuning, skating, on-device vision and indoor navigation.

<details>
<summary>DuckBuddy on WeChat</summary>

Group 1 is full. Scan the QR code to join group 2. Check the date on the image and [let us know](https://github.com/Animan-AI/DuckBuddy/issues) if it expires.

<img src="docs/media/wechat-group-2.png" width="260" alt="WeChat QR code for DuckBuddy group 2">

</details>

**Animan and the DuckBuddy contributors** · [Build checks](https://github.com/Animan-AI/DuckBuddy/actions/workflows/ci.yml) · [Software · Apache-2.0](LICENSE) · [Documentation · CC BY 4.0 and exceptions](NOTICE)

DuckBuddy is an independent community project based on [Pollen Robotics’ Microduck](https://github.com/pollen-robotics/microduck). It has no affiliation with or endorsement from Pollen Robotics. Thanks to [Rhoban BAM](https://github.com/Rhoban/bam), [Luwu Dynamics for the HD-1910 M6 parameters](training/bam/params/hd1910/) and [KissQY for the adaptation work](https://github.com/kissqy/Microduck-kissqy). [Changes from upstream](UPSTREAM-CHANGES.md)
