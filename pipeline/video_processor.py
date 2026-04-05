import os
import subprocess
import shutil


def cut_clip(video_path: str, start: float, end: float, output_path: str):
    """Stream-copy cut — instant, no re-encode."""
    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start),
        "-to", str(end),
        "-i", video_path,
        "-c", "copy",
        output_path,
    ]
    subprocess.run(cmd, check=True, capture_output=True)


def composite_captions(clip_path: str, frames_txt: str, output_path: str):
    """
    Overlay caption PNGs onto the clip using FFmpeg concat demuxer + overlay filter.
    """
    cmd = [
        "ffmpeg", "-y",
        "-i", clip_path,
        "-f", "concat", "-safe", "0", "-i", frames_txt,
        "-filter_complex",
        "[0:v][1:v]overlay=0:0:shortest=1[outv]",
        "-map", "[outv]",
        "-map", "0:a?",
        "-c:v", "libx264", "-preset", "fast", "-crf", "22",
        "-c:a", "aac", "-b:a", "192k",
        output_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg composite failed:\n{result.stderr[-2000:]}")


def cleanup_frames(frames_dir: str):
    """Delete caption PNGs after compositing."""
    for f in os.listdir(frames_dir):
        if f.endswith(".png"):
            os.remove(os.path.join(frames_dir, f))
    frames_txt = os.path.join(frames_dir, "frames.txt")
    if os.path.exists(frames_txt):
        os.remove(frames_txt)
