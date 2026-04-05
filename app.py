import os
import shutil
import sys

import eventlet
eventlet.monkey_patch()

from flask import Flask, render_template
from flask_socketio import SocketIO

from config import TEMP_DIR, OUTPUT_DIR, WHISPER_MODEL_SIZE, PORT, DEBUG
from jobs import job_manager

app = Flask(__name__)
app.config["SECRET_KEY"] = "vizard-clone-secret"
socketio = SocketIO(app, async_mode="eventlet", cors_allowed_origins="*")

# Register routes and socket events
from api.routes import bp as api_bp
from api.socket_events import register_socket_events

app.register_blueprint(api_bp)
register_socket_events(socketio)


@app.route("/")
def index():
    return render_template("index.html")


def emit_progress(job_id: str, stage: str, pct: int, message: str):
    job_manager.update_job(job_id, status=stage, progress=pct, message=message)
    socketio.emit("progress", {"stage": stage, "pct": pct, "message": message}, room=job_id)


def run_pipeline(job_id: str):
    """Full pipeline: download → transcribe → analyze → render."""
    from jobs.job_manager import _semaphore
    job = job_manager.get_job(job_id)
    if not job:
        return

    job_temp_dir = os.path.join(TEMP_DIR, job_id)
    job_output_dir = os.path.join(OUTPUT_DIR, job_id)
    os.makedirs(job_temp_dir, exist_ok=True)
    os.makedirs(job_output_dir, exist_ok=True)

    _semaphore.acquire()
    try:
        # Stage 1: Download
        emit_progress(job_id, "downloading", 2, "Starting download...")
        from pipeline.downloader import download
        result = download(
            job.url,
            job_temp_dir,
            progress_callback=lambda pct, msg: emit_progress(job_id, "downloading", pct, msg),
        )
        job_manager.update_job(
            job_id,
            video_path=result["video_path"],
            audio_path=result["audio_path"],
            video_duration=result["duration"],
            video_width=result["width"],
            video_height=result["height"],
        )
        emit_progress(job_id, "downloading", 30, "Download complete.")

        # Stage 2: Transcribe
        emit_progress(job_id, "transcribing", 31, "Loading Whisper model...")
        from pipeline.transcriber import transcribe, save_transcript

        job = job_manager.get_job(job_id)

        def transcribe_progress(seg_pct, msg):
            overall = 31 + int(seg_pct * 0.29)  # 31-60%
            emit_progress(job_id, "transcribing", overall, msg)

        words = transcribe(job.audio_path, WHISPER_MODEL_SIZE, progress_callback=transcribe_progress)
        transcript_path = os.path.join(job_temp_dir, "transcript.json")
        save_transcript(words, transcript_path)
        job_manager.update_job(job_id, transcript=words)
        emit_progress(job_id, "transcribing", 60, f"Transcribed {len(words)} words.")

        # Stage 3: Analyze
        emit_progress(job_id, "analyzing", 62, "Identifying engaging clips...")
        from pipeline.clip_selector import select_clips
        job = job_manager.get_job(job_id)
        clips = select_clips(words, job.video_duration)
        if not clips:
            raise RuntimeError("No suitable clips found in this video. Try a longer video with clear speech.")
        emit_progress(job_id, "analyzing", 70, f"Found {len(clips)} clips.")

        # Store clips metadata in job (without word lists to keep it lean for socket emit)
        run_render(job_id, clips, job_temp_dir, job_output_dir)

    except Exception as e:
        error_msg = str(e)
        job_manager.update_job(job_id, status="error", error=error_msg)
        socketio.emit("job_error", {"message": error_msg}, room=job_id)
    finally:
        _semaphore.release()


def run_render(job_id: str, clips: list, job_temp_dir: str, job_output_dir: str):
    """Render stage: cut clips + composite captions."""
    from pipeline.video_processor import cut_clip, composite_captions, cleanup_frames
    from pipeline.caption_renderer import render_captions
    from styles.presets import get_preset

    job = job_manager.get_job(job_id)
    style = get_preset(job.style_id)

    clips_metadata = []
    total = len(clips)

    for i, clip in enumerate(clips):
        base_pct = 70 + int((i / total) * 28)
        emit_progress(job_id, "rendering", base_pct, f"Rendering clip {i + 1}/{total}...")

        clip_temp = os.path.join(job_temp_dir, f"clip_{i}")
        os.makedirs(clip_temp, exist_ok=True)

        raw_clip = os.path.join(clip_temp, "raw.mp4")
        final_clip = os.path.join(job_output_dir, f"clip_{i}.mp4")

        # Cut raw clip (stream copy)
        cut_clip(job.video_path, clip["start"], clip["end"], raw_clip)

        # Render caption PNGs
        frames_dir = os.path.join(clip_temp, "frames")
        frames_txt = render_captions(
            clip["words"], style,
            job.video_width, job.video_height,
            frames_dir,
        )

        if frames_txt:
            composite_captions(raw_clip, frames_txt, final_clip)
            cleanup_frames(frames_dir)
        else:
            # No captions (empty transcript for clip) — just copy
            import shutil as sh
            sh.copy2(raw_clip, final_clip)

        clips_metadata.append({
            "clip_id": i,
            "start_time": clip["start"],
            "end_time": clip["end"],
            "duration": clip["duration"],
            "score": clip["score"],
            "title_excerpt": clip["title_excerpt"],
            "preview_url": f"/outputs/{job_id}/clip_{i}.mp4",
            "filename": f"clip_{i}.mp4",
        })

    job_manager.update_job(job_id, status="done", progress=100, clips_metadata=clips_metadata)
    emit_progress(job_id, "done", 100, "All clips ready!")
    socketio.emit("clips_ready", clips_metadata, room=job_id)


def run_render_only(job_id: str):
    """Re-render with a new style (transcript + raw clips already exist)."""
    job = job_manager.get_job(job_id)
    if not job or not job.transcript:
        return

    job_temp_dir = os.path.join(TEMP_DIR, job_id)
    job_output_dir = os.path.join(OUTPUT_DIR, job_id)

    from pipeline.clip_selector import select_clips
    clips = select_clips(job.transcript, job.video_duration)
    if not clips:
        job_manager.update_job(job_id, status="error", error="No clips found during re-render.")
        socketio.emit("job_error", {"message": "No clips found during re-render."}, room=job_id)
        return

    try:
        run_render(job_id, clips, job_temp_dir, job_output_dir)
    except Exception as e:
        job_manager.update_job(job_id, status="error", error=str(e))
        socketio.emit("job_error", {"message": str(e)}, room=job_id)


def check_dependencies():
    missing = []
    if not shutil.which("ffmpeg"):
        missing.append("ffmpeg")
    if not shutil.which("ffprobe"):
        missing.append("ffprobe")
    # yt-dlp can run as 'python -m yt_dlp' even if not in PATH
    ytdlp_ok = shutil.which("yt-dlp") or __import__("importlib.util", fromlist=["find_spec"]).find_spec("yt_dlp")
    if not ytdlp_ok:
        missing.append("yt-dlp")
    if missing:
        print(f"\n[ERROR] Missing required tools: {', '.join(missing)}")
        print("  - FFmpeg: https://ffmpeg.org/download.html  (add bin/ folder to PATH)")
        print("  - yt-dlp: pip install --user yt-dlp")
        print("Add them to your PATH and restart.\n")
        sys.exit(1)


if __name__ == "__main__":
    check_dependencies()
    os.makedirs(TEMP_DIR, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    job_manager.cleanup_old_jobs()
    print(f"\n  Vizard Clone running at http://localhost:{PORT}\n")
    socketio.run(app, host="0.0.0.0", port=PORT, debug=DEBUG)
