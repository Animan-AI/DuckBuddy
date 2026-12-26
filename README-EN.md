<h1 align="center">DuckBuddy</h1>

<p align="center"><b>An open-source embodied AI robot duck — it walks, hears, sees, and has a life of its own.</b></p>

<p align="center">🦆 <b>Make DuckBuddy your real-life buddy duck.</b> <i>让 DuckBuddy 成为你真正的生活伙伴鸭。</i></p>

<p align="center">
<a href="https://github.com/Animan-AI/DuckBuddy/actions/workflows/ci.yml"><img src="https://github.com/Animan-AI/DuckBuddy/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
<img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="Apache-2.0">
<img src="https://img.shields.io/badge/board-Orange%20Pi%20Zero%203W-orange" alt="Orange Pi Zero 3W">
<img src="https://img.shields.io/badge/servos-HL--2915%20(3S)%20%7C%20HD--1910%20(2S)-green" alt="Feetech HL-2915 / HD-1910">
</p>

<p align="center">🌐 <a href="https://animan-ai.github.io/DuckBuddy/"><b>Project page</b></a> (in Chinese): <a href="https://animan-ai.github.io/DuckBuddy/bom.html">BOM</a> · <a href="https://animan-ai.github.io/DuckBuddy/assembly.html">assembly</a> · <a href="https://animan-ai.github.io/DuckBuddy/tutorial.html">getting started</a> · <a href="https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r16">r16 system image</a> · <a href="https://github.com/Animan-AI/DuckBuddy/tree/main/deploy/opi-image/r16">Rebuild &amp; upgrade r16</a> · <a href="https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r14">r14 archive</a></p>

<p align="center"><b>Assembly and calibration manual for both r16 variants (61 pages, Chinese)</b> · <a href="https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/site/downloads/duckbuddy-r16-assembly-guide.pdf">Download PDF</a> · <a href="https://github.com/Animan-AI/DuckBuddy/raw/refs/heads/main/site/downloads/duckbuddy-r16-assembly-guide.docx">Editable Word document</a></p>

<p align="center"><a href="README.md">中文</a> | English</p>

https://github.com/user-attachments/assets/7dd5c290-7b48-4f87-a991-7aab6c25632f

<p align="center"><sub>A string of spoken instructions, done one move after another (recorded on the robot, 2026-10-17; it has sound — unmute the player).</sub></p>

<details>
<summary>📱 No video in the GitHub app? Open the GIF</summary>

<p align="center"><img src="docs/media/demo.gif" width="480" alt="Demo GIF (3× speed)"></p>

<p align="center"><sub>3× speed, no sound. The full video: <a href="https://github.com/Animan-AI/DuckBuddy/raw/main/docs/media/demo.mp4">download demo.mp4</a> (5.7 MB), or open this page in a browser.</sub></p>

</details>

This is not just another robot duck. DuckBuddy brings **motion, perception, voice and a life layer** together
in one open system that you can **build and improve** — and all of it runs on the robot itself, without a
phone or the cloud.

<sub>DuckBuddy is built on [Pollen Robotics' Microduck](https://github.com/pollen-robotics/microduck). It is an independent community project, **not** affiliated with or endorsed by Pollen Robotics; "Microduck" is their name for their robot. See [NOTICE](NOTICE).</sub>

## What makes DuckBuddy special?

- 🦆 **Full dual-platform motion** — Supports both **Feetech HL-2915 (3S)** and **HD-1910 (2S)** with hardware-verified policies for **walking, supine/prone stand-up, sit/stand, contact ground-pick, and forward roll**. The 50 Hz `robotd` loop adds 1:1 direct standing head control, staged seated rest (`head_pitch` → `neck_pitch`), and fall, thermal, battery, and deadman guards
- 🕹️ **4-tab web console (`:8088`)** — Runs on desktop or phone with walking & dedicated head-look joysticks, 16 expressions & duck sounds, live camera preview & HD photos, per-servo telemetry for all 15 joints, and live persona / LLM / TTS settings
- 👂 **Hearing** — Offline speech recognition (SenseVoice) with denoising and voice detection; two microphones in the head tell which side a voice came from, so it turns to look when you call it
- 👀 **Vision** — Notices faces and motion; supports phone hotspot Wi-Fi setup and Wi-Fi QR scan; "what is this?" answered by a multimodal model when online
- 🧭 **Autonomy & life layer** — Plans and runs spoken action sequences; tracks drives, moods, and thermal budgets; switches cleanly between duck-speak and TTS voices, with name and character editable live in the web console

## Architecture

One picture of how it fits together: **perception** (hearing, vision, distance) reports events to the
**life layer**, `lifed`, which decides where to look, what to do and what to say, and hands its intents to
**robotd**, the only process that drives the servos. The gamepad outranks `lifed`. Online, `lifed` asks a
**brain server** (a multimodal LLM) through an frp tunnel; offline, its own small brain answers. Every
service runs on its own on the Orange Pi and they talk JSON over local Unix sockets.

<p align="center"><img src="docs/media/arch-software-en.png" width="900" alt="Software architecture"></p>

<details>
<summary>For developers: the editable Mermaid diagram</summary>

```mermaid
flowchart TB
  subgraph ROBOT["On the robot · Orange Pi (Linux)"]
    subgraph SENSE["Senses"]
      VOICED["voiced · Python<br/>denoise · VAD · SenseVoice offline ASR<br/>sound direction from two mics"]
      VISIOND["visiond · Python + duckcam<br/>faces (YuNet) · motion · Wi-Fi QR · photos"]
      TOFD["tofd · Rust<br/>8×8 ranging"]
    end
    LIFED["lifed · Python · the life layer<br/>states · drives and moods · attention<br/>missions · offline small brain · head · voice prompts"]
    PERSONA[("persona JSON<br/>name · character · voice")]
    DUCKWEB["duckweb · Python<br/>phone page :8088"]
    PADD["padd · Rust<br/>Xbox pad"]
    ROBOTD["robotd · Rust · 50 Hz<br/>ONNX policies: walk · stand up · sit · roll<br/>safety: falls · heat · battery · deadman"]
  end
  HW["15 servos · IMU · speaker"]
  BRAIN["duckbrain · GPU server (optional)<br/>multimodal LLM: talk · look · judge"]
  TRAIN["Training · GPU<br/>mjlab · BAM actuator identification"]

  VOICED -- "calls / speech (with direction)" --> LIFED
  VISIOND -- "faces · motion · QR codes" --> LIFED
  TOFD -- "distance ahead" --> LIFED
  TOFD -- "someone close" --> VISIOND
  LIFED -- "watch · scan · snap" --> VISIOND
  PERSONA -.-> VOICED
  PERSONA -.-> LIFED
  DUCKWEB <-- "state · volume · missions" --> LIFED
  LIFED -- "JSON-RPC: move · skills · head · sounds · rest" --> ROBOTD
  ROBOTD -- "pose · temperatures · battery · odometry" --> LIFED
  PADD -- "JSON-RPC: driving" --> ROBOTD
  ROBOTD -- "Feetech bus · 500 kbps" --> HW
  LIFED <-. "frp tunnel: talk · look" .-> BRAIN
  PERSONA -.-> BRAIN
  TRAIN -. "ONNX policies" .-> ROBOTD
```

</details>

## Hardware & Software

### Hardware at a glance

| | Microduck | DuckBuddy |
|---|---|---|
| Main board | Radxa Zero 3W (RK3566, 1 GB) | **Orange Pi Zero 3W** (Allwinner A733: 2×A76 + 6×A55, 4 GB, 3 TOPS NPU) |
| Servos | 15 × Dynamixel XL330 (2S) | 15 × **Feetech HL-2915** (3S) or 15 × **Feetech HD-1910** (2S), both verified on hardware |
| Carrier boards | Pollen's hat | our **HAT** (audio codec, two microphones, speaker amp, ToF, 5 V supply, servo bus) and **PDB/IMU** (power distribution + an IMU on the servo bus) |
| Sensors | IMU | IMU, two microphones, IMX219 camera, 8×8 ToF ranging |
| Policies | Pollen's | **retrained for both HL-2915 and HD-1910** (5 skills each), in `training/` |
| Behaviour | a gamepad or the app | a **life layer** on the robot, in `tools/lifed` |

The battery plugs into the PDB/IMU board in the body, which splits it three ways — left leg, right leg,
head — each branch carrying power and the servo bus. The HAT sits on the Orange Pi in the head: it brings
the battery down to 5 V for the Orange Pi, puts its UART on the servo bus, and does the sound (two
microphones in, a speaker out). The 15 servos and the IMU share one bus.

<p align="center"><img src="docs/media/arch-hardware-en.png" width="900" alt="Hardware architecture"></p>

<details>
<summary>For developers: the editable Mermaid diagram</summary>

```mermaid
flowchart LR
  BAT["Battery 3S<br/>LiPo / LiHV"] --> PROT
  subgraph PDB["PDB/IMU board · body"]
    PROT["TVS + branch fuses"]
    IMU["IMU<br/>STM32G031 + LSM6DSV16X<br/>on the bus · ID 200"]
  end
  PROT -- "J4 · power + bus" --> LLEG["Left leg<br/>5 × HL-2915"]
  PROT -- "J6 · power + bus" --> RLEG["Right leg<br/>5 × HL-2915"]
  PROT --- IMU
  PROT == "J5 ⇄ J2 · power + bus" ==> PWR
  subgraph HEAD["Head"]
    subgraph HAT["HAT board"]
      PWR["Reverse protection · soft start<br/>5 V buck LMR51450"]
      XCV["Half-duplex bus transceiver"]
      CODEC["Audio codec<br/>TLV320AIC3104"]
      AMP["Amplifier<br/>TPA2005D1"]
    end
    OPI["Orange Pi Zero 3W<br/>Allwinner A733 · 4 GB · 3 TOPS NPU"]
    HSERVO["Head 5 × HL-2915<br/>neck · head · beak"]
    MIC["Microphones × 2<br/>left / right"]
    SPK["Speaker"]
    TOF["ToF 8×8<br/>VL53L5CX"]
    CAM["Camera<br/>IMX219"]
  end
  PWR -- "5 V" --> OPI
  OPI -- "UART7 · 500 kbps" --> XCV
  XCV -- "servo bus" --> HSERVO
  XCV -. "bus data · via J2/J5" .-> PROT
  OPI -- "I2S" --> CODEC
  OPI -- "I²C" --> CODEC
  OPI -- "I²C" --> TOF
  CAM -- "MIPI CSI" --> OPI
  MIC --> CODEC
  CODEC --> AMP --> SPK
  OPI -. "Wi-Fi / Bluetooth" .-> EXT["Phone page · Xbox pad<br/>brain server (optional)"]
```

</details>

Our two boards, the HAT and the PDB/IMU:

<p align="center"><img src="docs/media/boards-en.png" width="900" alt="What is new in the HAT and the PDB/IMU"></p>

Connect PDB J5 to HAT J2 with a 300 mm reversed PH2.0 3-pin cable. Check all three wires against the [wiring diagram](https://animan-ai.github.io/DuckBuddy/assembly.html#pdb-hat-wiring) before powering on.

### Software stack

| Service | Language | What it does |
|---|---|---|
| `robotd` | Rust | the 50 Hz control loop unifying HL-2915 / HD-1910 with 5 ONNX skills; per-joint Kp overrides, direct standing head control, closed-loop roulade handoff, staged deep-rest release, and battery/heat/fall guards |
| `lifed` | Python | the life layer: state machine, drives and moods, attention, missions, an offline small brain, head motion |
| `voiced` | Python | denoising, voice detection, offline recognition (SenseVoice), sound direction from two microphones |
| `visiond` | Python | the camera (`vision_console.py`): faces (YuNet), motion, Wi-Fi QR scan, live web console preview & HD photos |
| `tofd` | Rust | 8×8 ToF ranging: distance ahead, someone close |
| `padd` | Rust | Xbox gamepad over Bluetooth; outranks `lifed` |
| `duckweb` | Python | 4-tab web console (`:8088`, `duckconsole.py`): walking & head-look joysticks, 16 expressions, AI chat, 15-servo monitor, persona & LLM/TTS settings |
| `duckbrain` | Python | cloud or local OpenAI-compatible multimodal LLM & TTS (Zhipu, Qwen, Ark, DeepSeek, OpenRouter, Edge/GLM/CosyVoice) with live persona updates |
| `persona` | JSON | who the duck is — name, character, how it talks — editable from the web console, separate from code |

### Verified platforms

| Combination | Status |
|---|---|
| Orange Pi Zero 3W 4 GB + 15 × HL-2915 + 3S battery (LiPo 1500 mAh / LiHV 2800 mAh) | ✅ verified on hardware (`6149` walk / `10250` supine stand-up / `3999` sit-stand / `8200` contact pick / `13200` roulade, with `head_pitch=12`) |
| Orange Pi Zero 3W 4 GB + 15 × HD-1910 + 2S battery (8.4 V full) | ✅ verified on hardware, r16 factory default (`9497` walk / `13995` clearance stand-up / `8997` sit-stand / `8497` pick / `11497` roulade) |
| Original Microduck (Radxa Zero 3W + Dynamixel XL330) | ⚪ the Dynamixel bus driver is unchanged; not tested by us |

### Progress

| When | Done |
|---|---|
| 2026-08 | Started from Microduck |
| 2026-09 | Designed the HAT (R3E) and PDB/IMU (R2f) boards; fabricated and assembled |
| 2026-10 | Feetech HL-2915 (3S) driver, IMU firmware, BAM identification, walk/stand-up/sit policies; Bluetooth gamepad, life layer, offline ASR, dual-mic DOA, Wi-Fi QR, battery ID, open-source launch; started HD-1910 (2S) |
| 2026-11 | Brought **HD-1910 (2S)** to full hardware operation (0.65 mA/count, per-joint PD, 5 full skills); added **phone hotspot Wi-Fi setup**, full **bring-up web workbench (`tools/bringup`)** (model switching, batch ID, 2048 centering, mode-4 fix, 6-item health check), and the **HD-1910 classroom training pack** |
| 2026-12 | Shipped **`r16` dual-model full image & lossless `r9–r15` in-place upgrade tarball**: new **4-tab web console (`:8088`)** with dedicated head-look joystick, 16 expressions, live camera preview/photo, 15-servo monitor, and dynamic persona/LLM config; unified ARM64 `robotd` (direct standing head control, staged deep-rest release, closed-loop roulade handoff); finalized **HL-2915** `10250` supine stand-up, `8200` contact ground-pick, `13200` roulade, and `head_pitch=12` |

| Area | What | Status |
|---|---|---|
| Dual-model 5 skills | Hardware-verified walk, stand-up, sit/stand, ground-pick, and forward roll on both HL-2915 (3S) and HD-1910 (2S) | ✅ done |
| Web console & bring-up | 4-tab `:8088` console, bring-up workbench, hotspot Wi-Fi setup, and lossless `r9–r15 → r16` upgrade | ✅ done |
| Omni-directional walk | HL-2915 `P10/D0` low-speed reverse and lateral strafe fine-tuning | 🚧 in progress |
| Roller mode | On-hardware skating validation for HD-1910; HL-2915 roller training queued | 🚧 in progress |
| Spatial navigation | Camera + 8×8 ToF obstacle avoidance and room-level localisation | 🚧 in R&D |
| NPU & on-device VLM | Local object detection and offline vision on the A733 NPU | 📋 planned |
| Voice | Wake word, noisy rooms, two-mic beamforming | 📋 planned |
| Docs | English translations and community guides | 📋 planned |

## Build Your Own DuckBuddy

| Step | Where | Status |
|---|---|---|
| 1. Get the parts | the parts list below and the [BOM page](https://animan-ai.github.io/DuckBuddy/bom.html) | ✅ |
| 2. Print | [hardware/print](hardware/print/README.md): Bambu Studio project `DuckBuddy.3mf`, 6 plates, PETG + TPU, settings included | ✅ |
| 3. Carrier boards | interfaces (pinouts, power, bus): [docs/hardware/INTERFACE-CN.md](docs/hardware/INTERFACE-CN.md). The PCB design files are not public; assembled boards are available from the maintainer, or design your own to the interface | ✅ interface |
| 4. Flash the IMU | [firmware/imu-feetech](firmware/imu-feetech/README.md): ST-Link on the PDB's J2, one `probe-rs` command (or via the workbench) | ✅ |
| 5. Flash image / upgrade | Flash the [r16 full image](https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r16) (with hotspot Wi-Fi & one-click model switch), or upgrade calibrated `r9–r15` cards losslessly with `duckbuddy-r16-upgrade.tar.gz` | ✅ |
| 6. Servos, zero pose, whole-robot test | [tools/bringup](tools/bringup/README.md): web workbench on your computer — model switch, batch IDs, joint mapping, 2048 zeroing, gamepad pairing, 6-item self-test | ✅ |
| 7. Policies | Dual-model 5+5 verified policies are pre-installed in r16; training code in [training](training) | ✅ |
| 8. Give it a character | Configure name, personality, and LLM/TTS visually in the web console's Settings tab, or edit [tools/persona](tools/persona/README.md) | ✅ |
| 9. Assembly guide & tutorial | Illustrated assembly & getting-started guide on the [project page](https://animan-ai.github.io/DuckBuddy/tutorial.html) | ✅ |

### Parts list

| Part | Qty | Notes |
|---|---|---|
| Feetech HL-2915 / HD-1910 servo | 15 | HL-2915 for 3S, HD-1910 for 2S (r16 default); 2 × 5 in the legs, 5 in the head (neck, head, beak), M2×6 self-tapping screws |
| Orange Pi Zero 3W | 1 | the 4 GB version recommended |
| HAT | 1 | in the head, stacked on the Orange Pi |
| PDB/IMU board | 1 | in the body |
| IMX219 camera module | 1 | MIPI CSI, in the face |
| 8×8 ToF module (VL53L7CX / VL53L5CX) | 1 | in the face |
| Small speaker | 1 | on the HAT's amplifier |
| 3S / 2S battery | 1 | 3S LiPo/LiHV for HL-2915, 2S LiPo (8.4 V) for HD-1910; robotd identifies it |
| PETG and TPU filament | | TPU for the soft parts (soles, beak) |
| Xbox gamepad | 1 | optional, Bluetooth |

### FAQ

- **2S or 3S?** The HL-2915 runs on 3S. The HD-1910 runs on 2S, and the HAT needs one resistor changed
  (R11); nothing else. robotd identifies the pack at start-up and refuses to power the servos if it does
  not match the configuration.
- **The servos have power but don't move?** Feetech HLS servos stay still while their target current and
  running speed registers are 0. robotd writes them at start-up; set them in your own test scripts.
- **It stops answering the stick after a while?** Most likely the head servos' heat guard. The head has
  little cooling, and the life layer budgets its movement and rest by temperature.
- **Does the original Microduck run this software?** In software terms yes — the Dynamixel bus driver is
  unchanged — but we have not tested it on the original hardware.

## Join the Community

[Issues](https://github.com/Animan-AI/DuckBuddy/issues) and pull requests are welcome; see
[CONTRIBUTING.md](CONTRIBUTING.md) for building and testing. Places we'd love help with:

- new motion skills and roller-mode tuning on HL-2915 / HD-1910;
- NPU object detection and on-device multimodal vision;
- visual odometry, ToF obstacle avoidance, and room-level navigation;
- English translations of the guides and community extensions.

<details>
<summary>Repository layout</summary>

| Path | What |
|---|---|
| `robotd`, `duck-control`, `kinematics`, `padd`, `robotctl`, … | the Rust workspace (from Microduck, extended) |
| `tools/` | the Python services: `lifed`, `voiced`, `visiond`, `duckweb`, `duckbrain`, `persona`, the bring-up workbench `bringup`, robot test scripts |
| `firmware/imu-feetech` | the IMU board's firmware (STM32G031 + LSM6DSV16X, speaks the Feetech protocol) |
| `training/` | **Complete HL-2915 (3S) & HD-1910 (2S) training pack** ([`training/README.md`](training/README.md)): one-command `mjlab` installer, BAM actuator parameters, all 10 `r16` skill recipes, and trained ONNX weights |
| `hardware/` | the print project (`hardware/print`), the robot model used for training (`hardware/rev-a/mjcf`) |
| `docs/` | the hardware interface (`docs/hardware`), and Microduck's own design notes and guides |

</details>

Join us on WeChat to talk about assembling, tuning, and training your duck. Group 1 is full — please scan the QR code below to join Group 2:

<p align="center"><img src="docs/media/wechat-group-2.png" width="280" alt="DuckBuddy WeChat Group 2 QR code"></p>

The expiration date is on the image. If the code has expired, please open a [GitHub issue](https://github.com/Animan-AI/DuckBuddy/issues).

---

<sub>License: software Apache-2.0 (as Microduck), documentation CC-BY-4.0; some components carry their own licences — see [NOTICE](NOTICE).</sub>
