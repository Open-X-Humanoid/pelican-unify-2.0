# WorldArena video examples

All four examples are generated videos. Each MP4 contains 193 frames at 24 fps. The task captions are shortened for display.

| Episode | Task | What the red box shows |
| --- | --- | --- |
| [WA283](wa283.mp4) | Put the cube in the brown tray, then move the mouse beside the keyboard. | Model prediction for each subtask, shown on the left |
| [WA172](wa172.mp4) | Place the mouse and the remote on opposite sides of the keyboard. | Model prediction for each subtask, shown on the left |
| [WA235](wa235.mp4) | Arrange the mouse and remote around the illuminated keyboard. | Tracking overlay added to the right video for visualization |
| [WA450](wa450.mp4) | Place the glue dispenser and soap in the blue box. | Tracking overlay added to the right video for visualization |

In WA283 and WA172, the two subtasks share a boundary frame at 4 seconds. The model uses that frame to locate the next object. The left panel holds each predicted reference still while the generated motion plays on the right.

WA235 and WA450 compare different checkpoints. The joint model predicts a localization map for the first target only. The moving boxes were added afterward to help viewers follow both objects. WA235 uses the same task prompt on both sides. WA450 uses the original instruction on the left and a structured prompt on the right. These examples illustrate behavior and do not isolate the effect of grounding.
