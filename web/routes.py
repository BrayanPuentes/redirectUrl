import json
from flask import render_template, request, jsonify, Response, stream_with_context, abort
from web import web_bp
from workers.jobs import JobManager

job_manager = JobManager()

@web_bp.get("/")
def index():
    return render_template("index.html")

@web_bp.post("/start")
def start_job():
    data = request.get_json(silent=True) or {}
    rows = [r for r in (data.get("rows") or []) if isinstance(r, dict)]
    # Validar esquema mínimo: client_id, url, attack_type
    clean_rows = []
    for r in rows:
        cid = (r.get("client_id") or "").strip()
        url = (r.get("url") or "").strip()
        atk = (r.get("attack_type") or "").strip()
        if cid and url and atk:
            clean_rows.append({"client_id": cid, "url": url, "attack_type": atk})
    if not clean_rows:
        return jsonify({"error": "no_rows"}), 400

    job_id = job_manager.start(clean_rows)
    return jsonify({"job_id": job_id})

@web_bp.get("/events/<job_id>")
def sse_events(job_id: str):
    q = job_manager.get_queue(job_id)
    if not q:
        abort(404)

    def gen():
        while True:
            evt, payload = q.get()
            yield f"event: {evt}\n"
            yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
            if evt == "done":
                job_manager.cleanup(job_id)
                break

    headers = {
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
        "Content-Type": "text/event-stream; charset=utf-8",
        "Connection": "keep-alive",
    }
    return Response(stream_with_context(gen()), headers=headers)
