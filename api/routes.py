import os
import shutil
import uuid

from flask import Blueprint, request, jsonify, send_from_directory

from config import OUTPUT_DIR, TEMP_DIR
from jobs import job_manager
from styles.presets import list_presets

bp = Blueprint("api", __name__)


@bp.route("/api/presets", methods=["GET"])
def get_presets():
    return jsonify(list_presets())


@bp.route("/api/submit", methods=["POST"])
def submit():
    data = request.get_json(force=True)
    url = (data.get("url") or "").strip()
    style_id = data.get("style_id", "bold_white")

    if not url:
        return jsonify({"error": "URL is required"}), 400

    # Basic URL sanity check
    if not (url.startswith("http://") or url.startswith("https://")):
        return jsonify({"error": "Invalid URL — must start with http:// or https://"}), 400

    job_id = str(uuid.uuid4())
    job_manager.create_job(job_id, style_id, url)

    # Import here to avoid circular at module level
    from app import run_pipeline
    import threading
    t = threading.Thread(target=run_pipeline, args=(job_id,), daemon=True)
    job_manager.update_job(job_id, thread=t)
    t.start()

    return jsonify({"job_id": job_id})


@bp.route("/api/job/<job_id>/status", methods=["GET"])
def job_status(job_id):
    job = job_manager.get_job(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    return jsonify(job.to_dict())


@bp.route("/api/job/<job_id>/clips", methods=["GET"])
def job_clips(job_id):
    job = job_manager.get_job(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    if job.status != "done":
        return jsonify({"error": f"Job not done yet (status: {job.status})"}), 400
    return jsonify(job.clips_metadata or [])


@bp.route("/api/job/<job_id>/rerender", methods=["POST"])
def rerender(job_id):
    job = job_manager.get_job(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    if job.transcript is None:
        return jsonify({"error": "Transcript not available yet"}), 400

    data = request.get_json(force=True)
    new_style_id = data.get("style_id", "bold_white")
    job_manager.update_job(job_id, style_id=new_style_id, status="rendering", progress=70)

    from app import run_render_only
    import threading
    t = threading.Thread(target=run_render_only, args=(job_id,), daemon=True)
    t.start()

    return jsonify({"job_id": job_id, "style_id": new_style_id})


@bp.route("/api/job/<job_id>", methods=["DELETE"])
def delete_job(job_id):
    for d in [os.path.join(TEMP_DIR, job_id), os.path.join(OUTPUT_DIR, job_id)]:
        if os.path.exists(d):
            shutil.rmtree(d, ignore_errors=True)
    job_manager.delete_job(job_id)
    return jsonify({"deleted": job_id})


@bp.route("/outputs/<job_id>/<filename>")
def serve_output(job_id, filename):
    directory = os.path.join(OUTPUT_DIR, job_id)
    return send_from_directory(directory, filename)
