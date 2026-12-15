<h1 align="center">Pelican-Unify 2.0</h1>
<p align="center"><b>Grounded Video Generation for Embodied Intelligence</b></p>
<p align="center">
  Beijing Innovation Center of Humanoid Robotics (X-Humanoid)
</p>
<p align="center">
  <a href="#ground2imagine"><img src="https://img.shields.io/badge/Method-Ground2Imagine-0A7B83?style=for-the-badge" alt="Ground2Imagine"></a>
  <a href="#video-gallery"><img src="https://img.shields.io/badge/Demos-WorldArena-365C9A?style=for-the-badge" alt="Video gallery"></a>
  <a href="#benchmarks"><img src="https://img.shields.io/badge/RBench-0.788-B45309?style=for-the-badge" alt="RBench results"></a>
  <a href="#release"><img src="https://img.shields.io/badge/Model_%26_Code-Coming_soon-374151?style=for-the-badge" alt="Model and code coming soon"></a>
</p>

<p align="center">
  <a href="assets/wa283.mp4"><img src="assets/wa283.gif" width="100%" alt="The model locates the cube and moves it into the tray, then locates the mouse and moves it beside the keyboard."></a>
  <br>
  <em>Put the cube in the brown tray, then move the mouse beside the keyboard.</em><br>
  <a href="assets/wa283.mp4">Watch the full video</a> · <a href="#video-gallery">More examples</a>
</p>

**Pelican-Unify 2.0** is a video generation model for embodied tasks. Given an image and an instruction, it generates a video of a robot carrying out the requested actions. In the example above, the target changes from the cube to the mouse while the cube stays in the tray.

> **Abstract.** A manipulation video can look plausible even when the robot picks up the wrong object. We introduce **Ground2Imagine**, a visual chain-of-thought approach that makes the target of each action explicit. A shared multimodal diffusion transformer (MMDiT) jointly predicts a localization map and the motion of the scene. The predicted map guides the rest of the generation process and can be inspected separately from the video. For a sequence of instructions, the model locates each new target in the scene left by the preceding action.

### Highlights

- **One backbone for image and video generation.** Pelican-Unify learns from text-to-image, text-to-video and image-to-video tasks before specializing in robot manipulation.
- **Two ways to specify a target.** The model can locate an object from language or accept an annotated reference image when a user wants to select a specific instance.
- **A visible intermediate prediction.** Each subtask produces a separate view of the selected object. This lets viewers distinguish a targeting error from a failed grasp or placement.

## News

- **2026-12-15** — Added the Ground2Imagine architecture and four [WorldArena examples](#video-gallery), including two sequences with model-predicted localization maps.
- **2026-12-15** — Pelican-Unify 2.0 Nano ranks **first** on the [RBench Qwen leaderboard](https://huggingface.co/spaces/DAGroup-PKU/RBench-Leaderboard/blob/main/leaderboard_qwen.json) with an average score of **0.788** as of this date.

## Ground2Imagine

<p align="center">
  <a href="assets/ground2imagine.png"><img src="assets/ground2imagine.png" width="100%" alt="Shared MMDiT architecture with a video branch, a localization residual, predicted or external visual references, and joint attention masks."></a>
  <br>
  <em>Ground2Imagine architecture and attention masks. Blue traces the video path and orange traces the localization path.</em>
</p>

1. **Locate the target.** The transformer processes the instruction, the first frame and the noisy video tokens. It predicts a residual relative to the first-frame latent to represent the target location.
2. **Guide the motion.** The model reuses the predicted localization latent as a visual reference while continuing the same video sampling trajectory. An externally supplied reference can also guide generation.
3. **Update the scene.** The final frame becomes the input for the next subtask. The model predicts a new target in that updated scene, so the next instruction can refer to a different object.

## Video gallery

### Two actions in one scene

<p align="center">
  <a href="assets/wa172.mp4"><img src="assets/wa172.gif" width="100%" alt="The robot places a mouse and a white remote control on opposite sides of the keyboard."></a>
  <br>
  <em>Place the mouse on one side of the keyboard and the white remote on the other.</em><br>
  <a href="assets/wa172.mp4">Watch the full video</a>
</p>

In both animated examples, the **left** panel shows the model's predicted target at the start of each subtask. The **right** panel shows the generated video. At four seconds, the next prediction uses the scene produced by the first action.

### Side-by-side comparisons

| Mouse and remote · WA235 | Glue dispenser and soap · WA450 |
| :---: | :---: |
| [![Mouse and remote comparison](assets/wa235.jpg)](assets/wa235.mp4) | [![Glue dispenser and soap comparison](assets/wa450.jpg)](assets/wa450.mp4) |
| [Watch the keyboard task](assets/wa235.mp4) | [Watch the blue box task](assets/wa450.mp4) |

The baseline is on the left in each comparison. The moving red boxes on the right were **added for visualization**. These clips compare different checkpoints, and WA450 also uses different prompt formats. See the [example notes](assets/README.md) for details.

## Benchmarks

The [RBench leaderboard](https://huggingface.co/spaces/DAGroup-PKU/RBench-Leaderboard) evaluates instruction following across manipulation and reasoning tasks. The table shows the three highest published averages in the [Qwen results](https://huggingface.co/spaces/DAGroup-PKU/RBench-Leaderboard/blob/main/leaderboard_qwen.json) on December 15, 2026.

| Model | Overall ↑ | Manipulation | Spatial relations | Multi-entity collaboration | Long-horizon planning | Visual reasoning |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Pelican-Unify 2.0 Nano** | **0.788** | 0.868 | **0.930** | **0.932** | 0.802 | **0.818** |
| Veo 3 | 0.784 | **0.897** | 0.740 | 0.924 | **0.854** | 0.750 |
| Wan 2.5 | 0.781 | 0.888 | 0.825 | 0.916 | 0.738 | 0.744 |

Overall scores are reported directly by RBench. The Nano entry evaluates the model as a whole. The gallery illustrates Ground2Imagine separately.

<a id="release"></a>
## 🤗 Model Zoo

| Model | Weights | Inference code | Fine-tuning code |
| :--- | :---: | :---: | :---: |
| Pelican-Unify 2.0 Nano | Coming soon | Coming soon | Coming soon |

Installation instructions and runnable examples will accompany the code release.

## Acknowledgements

We thank the WorldArena team for the task scenes and instructions used in the examples, and the [RBench team](https://huggingface.co/spaces/DAGroup-PKU/RBench-Leaderboard) for the evaluation benchmark.

Related work from X-Humanoid · [Pelican-Sim 1.0](https://github.com/Open-X-Humanoid/Pelican-Sim1.0)
