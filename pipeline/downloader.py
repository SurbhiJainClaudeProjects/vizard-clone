import os
import re
import subprocess
import json
import shutil
import sys

_ANSI_ESCAPE = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')


def _ytdlp_cmd():
    """Return yt-dlp command — falls back to 'python -m yt_dlp' if not in PATH."""
    if shutil.which("yt-dlp"):
        return ["yt-dlp"]
    return [sys.executable, "-m", "yt_dlp"]


def check_ffmpeg():
    if not shutil.which("ffmpeg"):
        raise EnvironmentError(
            "FFmpeg not found in PATH. "
            "Install FFmpeg and add it to your PATH: https://ffmpeg.org/download.html"
        )
    if not shutil.which("ffprobe"):
        raise EnvironmentError(
            "ffprobe not found in PATH. It ships with FFmpeg — reinstall FFmpeg."
        )


def get_video_info(video_path: str) -> dict:
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,duration",
        "-show_entries", "format=duration",
        "-of", "json",
        video_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)
    streams = data.get("streams", [{}])
    fmt = data.get("format", {})
    width = streams[0].get("width", 1920) if streams else 1920
    height = streams[0].get("height", 1080) if streams else 1080
    duration = float(streams[0].get("duration") or fmt.get("duration", 0))
    return {"width": width, "height": height, "duration": duration}


def download(url: str, output_dir: str, progress_callback=None) -> dict:
    """Download video + extract audio WAV. Returns dict with paths and metadata."""
    os.makedirs(output_dir, exist_ok=True)
    video_out_template = os.path.join(output_dir, "raw_video.%(ext)s")

    cmd = _ytdlp_cmd() + [
        "-f", "worst",
        "--no-playlist",
        "--download-sections", "*0-120",
        "--max-filesize", "50m",
        "--no-part",
        "--no-colors",
        "-o", video_out_template,
        "--newline",
        url,
    ]

    process = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace"
    )
    for line in process.stdout:
        line = _ANSI_ESCAPE.sub("", line).strip()
        if progress_callback and "[download]" in line and "%" in line:
            try:
                pct_str = line.split("%")[0].split()[-1]
                pct = float(pct_str)
                # Map 0-100% download to 2-30% overall progress
                progress_callback(max(2, int(pct * 0.30)), f"Downloading... {pct:.0f}%")
            except (ValueError, IndexError):
                pass
    process.wait()
    if process.returncode != 0:
        raise RuntimeError(f"yt-dlp failed (exit {process.returncode}). Check the URL and try again.")

    # Find the output file
    video_path = None
    for f in os.listdir(output_dir):
        if f.startswith("raw_video"):
            video_path = os.path.join(output_dir, f)
            break
    if not video_path:
        raise RuntimeError("Download completed but output file not found.")

    if progress_callback:
        progress_callback(13, "Extracting audio...")

    # Extract 16kHz mono WAV for Whisper
    audio_path = os.path.join(output_dir, "audio.wav")
    subprocess.run(
        ["ffmpeg", "-i", video_path, "-vn", "-acodec", "pcm_s16le",
         "-ar", "16000", "-ac", "1", audio_path, "-y"],
        check=True, capture_output=True
    )

    info = get_video_info(video_path)
    return {
        "video_path": video_path,
        "audio_path": audio_path,
        "duration": info["duration"],
        "width": info["width"],
        "height": info["height"],
    }
