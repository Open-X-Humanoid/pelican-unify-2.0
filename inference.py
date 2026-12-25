"""Pelican-Unify 2.0: single-request video inference."""
import argparse
import json
from pathlib import Path
import subprocess


def save_video(path, rgb, fps):
    from imageio_ffmpeg import get_ffmpeg_exe

    path.parent.mkdir(parents=True, exist_ok=True)
    h, w = rgb.shape[1:3]
    subprocess.run([
        get_ffmpeg_exe(), "-loglevel", "error", "-n",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
        "-framerate", str(fps), "-i", "pipe:0", "-an",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path),
    ], input=memoryview(rgb).cast("B"), check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, choices=["2b", "8b"])
    parser.add_argument("--weights", type=Path, help="Bundle directory (default: weights/<model>)")
    parser.add_argument("--image", type=Path, help="First frame; omit only for 2B text-to-video")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--prompt")
    group.add_argument("--prompt-file", type=Path, help="UTF-8 text or serialized JSON")
    parser.add_argument("--negative", default="")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sampler", choices=["unipc", "euler"], default="unipc")
    parser.add_argument("--attention", choices=["flash2", "sdpa"], default="flash2")
    parser.add_argument("--layout", type=Path, help="2B camera-layout JSON")
    for name in ("width", "height", "frames", "steps"):
        parser.add_argument("--" + name, type=int)
    for name in ("fps", "guidance", "shift"):
        parser.add_argument("--" + name, type=float)
    args = parser.parse_args()
    if args.model == "8b" and (not args.image or args.layout):
        parser.error("8B requires --image and does not accept --layout")
    if args.output.exists() or args.output.suffix.lower() != ".mp4":
        parser.error("Choose a new .mp4 output path")
    prompt = args.prompt if args.prompt_file is None else args.prompt_file.read_bytes().decode("utf-8")
    layout = json.loads(args.layout.read_text()) if args.layout else None

    from Src.pipeline import Pipeline

    pipe = Pipeline.from_pretrained(args.model, args.weights or Path("weights") / args.model, args.attention)
    rgb = pipe.generate(
        prompt, args.image, negative=args.negative, seed=args.seed, width=args.width,
        height=args.height, frames=args.frames, fps=args.fps, steps=args.steps,
        guidance=args.guidance, shift=args.shift, sampler=args.sampler, layout=layout,
    )
    save_video(args.output, rgb, pipe.sampling["fps"] if args.fps is None else args.fps)


if __name__ == "__main__":
    main()
