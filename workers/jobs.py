import uuid
import queue
import threading
from typing import Dict, List
from workers.analyzer import analyze_batch

class JobManager:
    def __init__(self):
        self.jobs: Dict[str, queue.Queue] = {}

    def start(self, rows: List[dict]) -> str:
        job_id = uuid.uuid4().hex
        q: queue.Queue = queue.Queue()
        self.jobs[job_id] = q

        def emit(evt: str, payload: dict):
            q.put((evt, payload))

        t = threading.Thread(target=analyze_batch, args=(rows, emit), daemon=True)
        t.start()
        return job_id

    def get_queue(self, job_id: str):
        return self.jobs.get(job_id)

    def cleanup(self, job_id: str):
        try:
            del self.jobs[job_id]
        except Exception:
            pass
