import threading
import time
from typing import Optional

_jobs = {}
_lock = threading.Lock()
_semaphore = threading.Semaphore(1)  # One job running at a time


class JobState:
    def __init__(self, job_id: str, style_id: str, url: str):
        self.job_id = job_id
        self.status = "queued"
        self.progress = 0
        self.message = "Queued..."
        self.error = None
        self.url = url
        self.style_id = style_id
        self.video_path = None
        self.audio_path = None
        self.transcript = None
        self.clips_metadata = None
        self.video_duration = None
        self.video_width = None
        self.video_height = None
        self.created_at = time.time()
        self.thread = None

    def to_dict(self):
        return {
            "job_id": self.job_id,
            "status": self.status,
            "progress": self.progress,
            "message": self.message,
            "error": self.error,
            "style_id": self.style_id,
            "clips_metadata": self.clips_metadata,
        }


def create_job(job_id: str, style_id: str, url: str) -> JobState:
    state = JobState(job_id, style_id, url)
    with _lock:
        _jobs[job_id] = state
    return state


def update_job(job_id: str, **kwargs):
    with _lock:
        job = _jobs.get(job_id)
        if job:
            for k, v in kwargs.items():
                setattr(job, k, v)


def get_job(job_id: str) -> Optional[JobState]:
    with _lock:
        return _jobs.get(job_id)


def delete_job(job_id: str):
    with _lock:
        _jobs.pop(job_id, None)


def cleanup_old_jobs(max_age_hours: int = 24):
    cutoff = time.time() - max_age_hours * 3600
    with _lock:
        stale = [jid for jid, j in _jobs.items() if j.created_at < cutoff]
    for jid in stale:
        import shutil, os
        from config import TEMP_DIR, OUTPUT_DIR
        for d in [os.path.join(TEMP_DIR, jid), os.path.join(OUTPUT_DIR, jid)]:
            if os.path.exists(d):
                shutil.rmtree(d, ignore_errors=True)
        delete_job(jid)
