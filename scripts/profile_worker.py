"""Time each stage of the REAL worker: a drop-in worker with timers.

    python scripts/demo_session.py local              # then, instead of its worker:
    docker stop novaflow-demo-worker-1
    docker compose -p novaflow-demo --env-file .env.demo -f compose.yaml -f compose.demo.yaml \
        run --rm -v ./scripts:/prof:ro worker python /prof/profile_worker.py --jobs 2

Runs the normal worker code and prints one JSON line per finished job: seconds
and calls per stage, plus what the model runtime reports about itself (load,
prompt, answer). Changes no behaviour. Stages can overlap, so they need not
add up to the total.
"""
import argparse
import asyncio
import collections
import functools
import json
import sys
import threading
import time

sys.path.insert(0, "/app")

STAGES = {
    "source_store.fetch_source": "download",
    "extractor.probe_media": "probe",
    "extractor.audio_activity": "audio activity",
    "extractor.extract_frames": "frame extraction",
    "extractor.probe_frames": "text-probe extraction",
    "extractor.scene_cuts": "scene cuts",
    "pipeline.add_brief_text": "text probe (extraction and OCR)",
    "pipeline._put_frame": "frame storage",
    "pipeline.frame_repeats": "repeat detection",
    "media_text._ocr": "OCR engine load",
    "media_text.recognize_text": "OCR",
    "media_text._asr": "speech model load",
    "media_text.transcribe": "speech recognition",
    "playback.transcode": "playback copy",
    "local_llm.chat": "vision model",
    "tracking.track": "tracking",
    "reconstruction.reconstruct": "correction render",
}
totals: dict = collections.defaultdict(lambda: [0.0, 0])
lock = threading.Lock()


def add(name: str, seconds: float) -> None:
    with lock:
        totals[name][0] += seconds
        totals[name][1] += 1


def timed(function, name: str):
    @functools.wraps(function)
    def run(*args, **kwargs):
        started = time.perf_counter()
        try:
            result = function(*args, **kwargs)
        finally:
            add(name, time.perf_counter() - started)
        if name == "vision model":
            for key in ("load_duration", "prompt_eval_duration", "eval_duration"):
                add(f"vision model: {key.removesuffix('_duration')}", (result.get(key) or 0) / 1e9)
            if (result.get("load_duration") or 0) > 1e9:  # a warm call reports milliseconds
                add(f"vision model: weights loaded (num_ctx {kwargs.get('num_ctx')})", result["load_duration"] / 1e9)
        return result
    return run


async def main(jobs: int) -> None:
    import importlib

    for path, name in STAGES.items():
        module, attribute = path.rsplit(".", 1)
        module = importlib.import_module(module)
        setattr(module, attribute, timed(getattr(module, attribute), name))
    import worker

    instance, done = worker.Worker(), 0
    while done < jobs:
        started = time.perf_counter()
        if await instance.run_once():
            done += 1
            print(json.dumps({"job": done, "total": round(time.perf_counter() - started, 1),
                              "stages": {k: {"seconds": round(s, 2), "calls": n} for k, (s, n) in
                                         sorted(totals.items(), key=lambda i: -i[1][0])}}), flush=True)
        else:
            await asyncio.sleep(1)
        totals.clear()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1)
    asyncio.run(main(parser.parse_args().jobs))
