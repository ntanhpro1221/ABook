"""Fail closed on the 37-book, 12-selection LibraryTabFramesTest evidence.

Run the instrumentation without `pixels` or `compositions`, pull its frames/cost/
gfxinfo files with a common prefix, then run this script with three prefixes.
The current producer measures any frame after touch, not the target tab's response.
Those runs are diagnostic only. Certification also requires target-frame evidence;
the current instrumentation does not produce it. No device is contacted here.
Gfxinfo covers the complete selection sequence, including revealing clipped tabs.
There is no emulator exemption and no allowance for cold construction frames.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

PAGES = (1, 2, 3, 0, 3, 1, 2, 0, 1, 2, 3, 0)


def number(value, name, minimum=0):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < minimum:
        raise ValueError(f"Invalid {name}: {value!r}")
    return value


def integer(value, name, minimum=0):
    number(value, name, minimum)
    if not isinstance(value, int):
        raise ValueError(f"Invalid integer {name}: {value!r}")
    return value


def evaluate(rows, gfx, cost, hz=60):
    period = 1000 / number(hz, "refresh rate", 1)
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("Expected selection objects")
    if tuple(integer(row.get("page"), "page") for row in rows) != PAGES:
        raise ValueError("Expected the complete 12-selection sequence")
    if not isinstance(cost, dict):
        raise ValueError("Expected probe cost metadata")
    if cost.get("books") != 37:
        raise ValueError("Expected the fixed 37-book library")
    if cost.get("pixels") is not False or cost.get("compositions") is not False:
        raise ValueError("Only clean probes without pixel/composition tracing can pass")
    durations, touches, completions, responses, callbacks, over_deadline = [], [], [], [], 0, 0
    target_measured = cost.get("targetFrameMeasurement") == "rendered-tab"
    for row in rows:
        if row.get("validated") is not True:
            raise ValueError("Every touch must have rendered the requested tab's indicator")
        if row.get("indicatorChangeMs", -1) != -1 or row.get("contentChangeMs", -1) != -1:
            raise ValueError("PixelCopy inside the animation is diagnostic evidence only")
        touches.append(number(row.get("touchToFirstFrameMs"), "touch latency"))
        completions.append(number(row.get("touchToFirstCompletedFrameMs"), "completed-frame latency"))
        if target_measured:
            responses.append(number(row.get("touchToTargetFrameMs"), "target-tab latency"))
            if row.get("targetFrameValidated") is not True:
                raise ValueError("Target-tab frame must be independently validated")
        frames = row.get("frames")
        if not isinstance(frames, list) or not frames:
            raise ValueError("Every selection must contain frame callbacks")
        for frame in frames:
            if not isinstance(frame, dict):
                raise ValueError("Expected frame objects")
            durations.append(number(frame.get("totalNs"), "frame duration") / 1e6)
            deadline = number(frame.get("deadlineNs"), "frame deadline", 1)
            over_deadline += frame["totalNs"] > deadline
            callbacks += integer(frame.get("lostCallbacks"), "lost callbacks")
    patterns = {
        "frames": r"^Total frames rendered: (\d+)\s*$",
        "janky_frames": r"^Janky frames: (\d+)(?: \([\d.]+%\))?\s*$",
        "gfx_p95_ms": r"^95th percentile: (\d+)ms\s*$",
        "missed_vsync": r"^Number Missed Vsync: (\d+)\s*$",
    }
    metrics = {}
    for name, pattern in patterns.items():
        matches = re.findall(pattern, gfx, re.MULTILINE)
        if len(matches) != 1:
            raise ValueError(f"Missing or ambiguous gfxinfo {name}")
        metrics[name] = int(matches[0])
    if metrics["frames"] < len(rows) or metrics["janky_frames"] > metrics["frames"]:
        raise ValueError("Invalid gfxinfo frame counts")
    metrics.update(
        run_started_ns=integer(cost.get("runStartedNs"), "run identity", 1),
        janky_percent=100 * metrics["janky_frames"] / metrics["frames"],
        max_touch_ms=max(touches), max_completed_ms=max(completions), period_ms=period,
        target_frame_measured=target_measured,
        max_target_ms=max(responses) if responses else None,
        measured_frames=len(durations),
        frame_p95_ms=sorted(durations)[math.ceil(.95 * len(durations)) - 1],
        frames_over_period=sum(value > period for value in durations),
        frames_over_deadline=over_deadline,
        lost_callbacks=callbacks,
    )
    failures = []
    if not target_measured:
        failures.append("Target-tab response frame is unmeasured; post-touch frames are diagnostic only")
    for name in ("janky_frames", "missed_vsync", "frames_over_period", "frames_over_deadline", "lost_callbacks"):
        if metrics[name] != 0:
            failures.append(f"{name}={metrics[name]} (required 0)")
    for name in ("gfx_p95_ms", "max_touch_ms", "max_completed_ms", *(('max_target_ms',) if target_measured else ())):
        if metrics[name] > period:
            failures.append(f"{name}={metrics[name]:.3f} > {period:.3f}")
    return dict(metrics=metrics, failures=failures, passed=not failures)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", type=Path, nargs="+")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--hz", type=float, default=60)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    results, environments = [], []
    if args.runs < 1 or len(args.prefix) != args.runs or len({p.resolve() for p in args.prefix}) != args.runs:
        parser.error("Provide exactly --runs distinct sample prefixes (default 3)")
    for prefix in args.prefix:
        try:
            read = lambda suffix: Path(str(prefix) + suffix).read_text(encoding="utf-8-sig")
            result = evaluate(json.loads(read("-frames.json")), read("-gfxinfo.txt"), json.loads(read("-cost.json")), args.hz)
            environment = json.loads(read("-environment.json"))
            if not isinstance(environment, dict) or not re.fullmatch(r"[a-fA-F0-9]{64}", environment.get("apkSha256", "")):
                raise ValueError("Missing installed APK SHA-256")
            for field in ("size", "density", "sdk"):
                if not isinstance(environment.get(field), str) or not environment[field].strip():
                    raise ValueError(f"Missing device {field}")
            environments.append({field: environment[field] for field in ("apkSha256", "size", "density", "sdk")})
            result["environment"] = environments[-1]
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            result = dict(passed=False, failures=[str(error)])
        results.append(dict(sample=str(prefix), **result))
    identities = [result["metrics"]["run_started_ns"] for result in results if "metrics" in result]
    if environments and any(environment != environments[0] for environment in environments[1:]):
        for result in results:
            result["passed"] = False
            result["failures"].append("APK or device configuration changed between runs")
    if len(set(identities)) != len(identities):
        for result in results:
            result["passed"] = False
            result["failures"].append("Repeated run identity: copied evidence is not another run")
    report = dict(passed=all(result["passed"] for result in results), samples=results)
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    print(encoded)
    if args.output:
        args.output.write_text(encoded + "\n", encoding="utf-8")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
