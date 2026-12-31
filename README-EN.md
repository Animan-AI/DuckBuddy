<p align="center">
  <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en"><picture>
    <source media="(max-width: 560px)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/film/cover-mob-en.jpg">
    <img src="docs/media/film/cover-en.jpg" width="100%" alt="DuckBuddy, an open-source bipedal robot duck. Play From a Pulse to a First Step, 1 minute 57 seconds.">
  </picture></a>
</p>

<p align="center">
  <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en"><b>Play film</b></a> · <a href="https://animan-ai.github.io/DuckBuddy/">Project</a> · <a href="https://animan-ai.github.io/DuckBuddy/bom.html">Parts</a> · <a href="https://animan-ai.github.io/DuckBuddy/workbench.html"><b>Build</b></a> · <a href="https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r16">r16</a> · <a href="README.md">中文</a>
</p>

**DuckBuddy** is an open-source bipedal robot duck you can build at home. Three ducks taking turns doing forward rolls might steal the show. Our favorite moment is quieter. Someone calls “Xiaolan!” and the little blue duck tilts its head and says [“Huh?”](https://animan-ai.github.io/DuckBuddy/film/?lang=en&t=75)

Starting with [Microduck by Pollen Robotics](https://github.com/pollen-robotics/microduck), we fitted an **Orange Pi Zero 3W, two custom circuit boards and 15 Feetech servos** into a body about 25 cm tall. Print files and motion policies are here for both HD-1910 and HL-2915 builds. You get to name the next duck.

<p align="center">
  <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en&amp;t=68"><picture><source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/film/step.jpg"><img src="docs/media/film/step.gif" width="32%" alt="Xiaohei walks across a tile joint"></picture></a>
  <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en&amp;t=75"><picture><source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/film/listen.jpg"><img src="docs/media/film/listen.gif" width="32%" alt="Xiaolan turns toward the person calling"></picture></a>
  <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en&amp;t=96.5"><picture><source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/film/roll.jpg"><img src="docs/media/film/roll.gif" width="32%" alt="The last leg of the three-duck forward-roll relay"></picture></a>
</p>

<p align="center"><a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en&amp;t=68">01:08 Steps</a> · <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en&amp;t=75">01:15 Turn</a> · <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en&amp;t=96.5">01:36 Roll</a></p>

On October 28, 2026, Xiaohei wobbled across a seam between two floor tiles. The clip we shared with the DuckBuddy group that night was just 13 seconds long. We kept the sound of those green feet in the film.<br>
[Download the film · 1080p MP4](https://animan-ai.github.io/DuckBuddy/film/duckbuddy.mp4) · [Film notes and credits](docs/film.md#film-notes) · [Earlier voice sequence demo](https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/docs/media/demo.mp4)

## Why Orange Pi? We wanted it to hear you mid-stride

<p align="center">
  <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en&amp;t=15.5"><picture>
    <source media="(max-width: 620px)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/showcase/compute-en-mobile.jpg">
    <img src="docs/media/showcase/compute-en.jpg" width="100%" alt="Hardware comparison. Microduck has an RK3566, four A55 cores, 1 GB of memory and a 1 TOPS NPU. DuckBuddy uses an A733 with two A76 and six A55 cores, 4 GB and a 3 TOPS NPU. Watch the animation.">
  </picture></a>
</p>

> Based on the [public records we found](docs/platform-notes.md#english), **DuckBuddy was the first team in China to publicly demonstrate a walking Microduck powered by an Orange Pi Zero 3W.**
>
> - **Oct 4, 2026** · [Xiaobai stands](https://www.bilibili.com/video/BV1juHE6vE8E/ "Bilibili · Xiaobai standing")
> - **Oct 10, 2026** · [Xiaobai walks (11s)](https://www.bilibili.com/video/BV1c7pG6fEtv/ "Bilibili · Walking demo")
> - **Oct 18, 2026** · [DuckBuddy goes open source](https://github.com/Animan-AI/DuckBuddy/blob/ef1a58cb338861b1005748af3bf6b2091c0b127a/README-CN.md#L13-L19 "GitHub · Original build")

The duck adjusts its movement every **20 milliseconds**. Call its name just as its left foot leaves the ground. Now it has to pick out your voice over the motors, work out which way to turn and find your face.

We kept the [original Microduck’s](https://pollen-robotics.com/microduck/hardware/) 50 Hz control loop and moved to an **eight-core A733 with 4 GB of memory**. Walking, offline Mandarin recognition and face detection can all run on board. Developers porting their own vision models can target the [NPU rated at 3 TOPS](https://www.allwinnertech.com/index.php?a=index&c=product&id=139&solveid=34).

## Two custom boards inside one duck

[![The HAT in the head handles audio, ranging and the servo bus. The PDB in the body distributes power and reports orientation. Watch the assembly.](docs/media/showcase/boards-en.jpg)](https://animan-ai.github.io/DuckBuddy/film/?lang=en&t=39)

**In the head**, our HAT stacks onto an Orange Pi Zero 3W. It supplies 5 V to the computer and connects the dual microphones, speaker, 8×8 ToF sensor and servo bus. On the faceplate, the IMX219 camera connects over MIPI CSI beside the ToF window.

**In the body**, the PDB routes power and data to three branches with five servos each, one for each leg and one for the head. We made the IMU the **16th bus device, ID 200**. The computer reads joint positions and body orientation on the same 500 kbps bus. `robotd` updates motion targets 50 times a second.

We publish the [electrical interfaces](docs/hardware/INTERFACE-CN.md), [wiring photos](https://animan-ai.github.io/DuckBuddy/assembly.html#pdb-hat-wiring) and [IMU firmware](firmware/imu-feetech/README.md). PCB production files are private. You can build to the documented interfaces or ask the maintainers about assembled boards.

## How 15 HL-2915 servos learned to do a forward roll

<p align="center">
  <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en&amp;t=35.8"><picture>
    <source media="(max-width: 620px)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/showcase/hl2915-en-mobile.jpg">
    <img src="docs/media/showcase/hl2915-en.jpg" width="100%" alt="The 3S build uses 15 Feetech HL-2915 servos. Find the driver, training recipes, five motion policies and a flashable system image here. Watch the assembly.">
  </picture></a>
</p>

On our first walking policy, Xiaobai could stand perfectly still. We asked for 0.2 m/s forward and [2.9 seconds later, down it went](https://github.com/Animan-AI/DuckBuddy/blob/c08b66fdd8e9801226492f29452e5dad89e71beb/training/policies/README.md#L7-L11). We took the friction and play in those gears back to simulation and kept training. Today the ducks can do [forward rolls in relay](https://animan-ai.github.io/DuckBuddy/film/?lang=en&t=96.5).

Of the [16 public projects we reviewed](docs/platform-notes.md#english), **DuckBuddy was the only one** where we found a matching bus driver, five trained motion policies and a [flashable OS image](https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r16) for an **Orange Pi Zero 3W with 15 HL-2915 servos on 3S**.

### Building with HD-1910? Xiaohei gets five policies too

Xiaohei and Xiaobai taught us why the details of a servo matter. A current reading of 100 means **65 mA** on the HD-1910 and **650 mA** on the HL-2915. We adapted the [bus driver](duck-control/src/feetech.rs), tuned [joint gains on hardware](deploy/opi-image/r16/duck-model) and trained policies in simulation using a model of each body and actuator.

| | HD-1910 · 2S | HL-2915 · 3S |
|---|---|---|
| Robot | Xiaohei · r16 default | Xiaobai · switch models in the workbench overview |
| Battery | Standard 2S LiPo, 8.4 V full | 3S LiPo or compatible 3S LiHV |
| Print | [1910 final build · 5 plates](https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/hardware/print/DuckBuddy_1910.3mf?v=8a4f0535) | [2915 Bambu Studio project](https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/hardware/print/DuckBuddy_2915.3mf) |
| Develop | [MuJoCo](hardware/rev-a/mjcf-hd1910/) · [Configuration](deploy/opi-image/r16/walk-hd1910.toml) | [MuJoCo](hardware/rev-a/mjcf/) · [Configuration](deploy/opi-image/r16/walk-hl2915.toml) |
| Walk | [9497](training/policies/hd1910_walk_m6_lateral_9497.onnx) | [6149](training/policies/hl2915_walk_stride_style_6149.onnx) |
| Get up | [13995](training/policies/hd1910_standup_clearance_13995.onnx) | [10250](training/policies/hl2915_standup_limited_10250.onnx) |
| Sit and stand | [8997](training/policies/hd1910_m6_sitstand_8997.onnx) | [3999](training/policies/hl2915_sitstand_v4bl_3999.onnx) |
| Pick up | [8497](training/policies/hd1910_m6_ground-pick_8497.onnx) | [8200](training/policies/hl2915_tissue_contact_8200.onnx) |
| Forward roll | [11497](training/policies/hd1910_m6_roulade_11497.onnx) | [13200](training/policies/hl2915_leg_drive_v2_13200.onnx) |

The numbers link to the ONNX files shipped in r16. Calibration, mass and floor surface affect how a physical build performs. [Skating](https://animan-ai.github.io/DuckBuddy/film/?lang=en&t=92.5) requires separate feet.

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

## See your home from ten inches off the floor

<p align="center">
  <a href="docs/media/showcase/console-desk.jpg"><picture>
    <source media="(max-width: 620px)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/showcase/console-en-mobile.jpg">
    <img src="docs/media/showcase/console-en.jpg" width="100%" alt="The r16 web console in demo mode. Dual joysticks, chat, 15-joint monitoring and personality settings. Open the desktop cockpit.">
  </picture></a>
</p>

Connect your phone to the same network as the duck and open `http://<robot-ip>:8088`. Walk it up to the sofa, tilt its head up and take a picture of yourself. You’ll be surprised how tall you look.

- **Take the controls.** One joystick steers the duck. The other turns its head. Open the [camera preview](docs/media/showcase/console-desk.jpg) to see where it’s going and take a photo.
- **Give it a personality.** Pick a name, describe its character and switch between speech and quacks. Open-ended chat, visual questions and online speech synthesis need [additional services](https://animan-ai.github.io/DuckBuddy/tutorial.html#online-model).
- **Check how it’s doing.** See the battery level, compare knee temperatures and check all 15 joints. The screenshots show the [r16 web console](deploy/opi-image/r16/console/) running in demo mode.

## Next, a small favor

<p align="center">
  <a href="https://animan-ai.github.io/DuckBuddy/film/?lang=en&amp;t=103"><picture>
    <source media="(max-width: 620px)" srcset="https://raw.githubusercontent.com/Animan-AI/DuckBuddy/main/docs/media/showcase/roadmap-en-mobile.jpg">
    <img src="docs/media/showcase/roadmap-en.jpg" width="100%" alt="Concept frames for a future errand. Doudou hears a change of plan, searches by the sofa and carries the cloth back. The full sequence is a development goal.">
  </picture></a>
</p>

**The r16 duck can already reach down and pick things up. We want it to remember who asked for the delivery.** Our next challenge is getting a little red cloth from the sofa to your feet.

That means bringing on-device vision, indoor mapping, navigation and long-term memory together. If you change your mind mid-walk, the duck should listen. If someone moved the cloth, it should look again. And when it makes it back to you, it should check that you actually got it.

The full errand and the [family recognition and key search at the end of the film](https://animan-ai.github.io/DuckBuddy/film/?lang=en&t=103) are development goals. Today r16 can locate a face. Identifying individual family members is on the roadmap.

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

[Open an issue](https://github.com/Animan-AI/DuckBuddy/issues) with your build and steps to reproduce a problem, or follow the [contribution guide](CONTRIBUTING.md). If your duck has taken its first steps, we’d love to see those few seconds of footage.

<details>
<summary>DuckBuddy on WeChat</summary>

Group 1 is full. Scan the QR code to join group 2. Check the date on the image and [let us know](https://github.com/Animan-AI/DuckBuddy/issues) if it expires.

<img src="docs/media/wechat-group-2.png" width="260" alt="WeChat QR code for DuckBuddy group 2">

</details>

**Animan and the DuckBuddy contributors** · [Build checks](https://github.com/Animan-AI/DuckBuddy/actions/workflows/ci.yml) · [Software · Apache-2.0](LICENSE) · [Documentation · CC BY 4.0 and exceptions](NOTICE)

DuckBuddy is an independent community project based on [Pollen Robotics’ Microduck](https://github.com/pollen-robotics/microduck). It has no affiliation with or endorsement from Pollen Robotics. Thanks to [Rhoban BAM](https://github.com/Rhoban/bam), [Luwu Dynamics for the HD-1910 M6 parameters](training/bam/params/hd1910/) and [KissQY for the adaptation work](https://github.com/kissqy/Microduck-kissqy). [Changes from upstream](UPSTREAM-CHANGES.md)
