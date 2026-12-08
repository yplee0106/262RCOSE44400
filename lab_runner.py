"""Provided Lab 6 simulator. Put your four functions in policies.py."""

import argparse
import csv
from pathlib import Path
from statistics import mean

SERVERS = ("A", "B")


# Provided simulator. Students only edit policies.py.
from policies import SCALE, build_state, choose_lo, choose_lwl, choose_ect

POLICIES = {"lo": choose_lo, "lwl": choose_lwl, "ect": choose_ect}
INPUT_FIELDS = ("id", "arrival_ms", "work_ms")
LOG_FIELDS = INPUT_FIELDS + (
    "server", "start_ms", "end_ms", "wait_ms", "response_ms"
)
STATE_FIELDS = ("running", "queued", "running_left_ms", "queued_work_ms")
DECISION_FIELDS = ("id", "arrival_ms", "work_ms", "server") + tuple(
    f"{s}_{field}" for s in SERVERS
    for field in (*STATE_FIELDS, "outstanding", "work_left_ms")
)
SUMMARY_FIELDS = ("policy", "mean_wait_ms", "mean_response_ms", "last_end_ms")


def read_requests(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != list(INPUT_FIELDS):
            raise ValueError("CSV header must be id,arrival_ms,work_ms.")
        rows = [tuple(int(r[key]) for key in INPUT_FIELDS) for r in reader]
    if not rows:
        raise ValueError("The CSV contains no requests.")
    if any(rid < 0 or t < 0 or work <= 0 for rid, t, work in rows):
        raise ValueError("Use nonnegative IDs and arrivals, and positive work.")
    if len({row[0] for row in rows}) != len(rows):
        raise ValueError("Request IDs must be unique.")
    return sorted(rows, key=lambda r: (r[1], r[0]))


def checked_state(t, jobs):
    stats = build_state(t, jobs)
    if not isinstance(stats, dict) or set(stats) != set(STATE_FIELDS):
        raise ValueError("build_state must return a dict with the four STATE_FIELDS.")
    if any(type(stats[key]) is not int or stats[key] < 0 for key in STATE_FIELDS):
        raise ValueError("build_state values must be nonnegative integers.")
    if stats["running"] > 1:
        raise ValueError("Each FIFO server can run at most one request.")
    return stats


def simulate(requests, policy):
    history = {s: [] for s in SERVERS}
    rows, decisions = [], []
    for rid, t, work in requests:
        state = {s: checked_state(t, history[s].copy()) for s in SERVERS}
        s = POLICIES[policy](t, work, {key: fields.copy() for key, fields in state.items()})
        if s not in SERVERS:
            raise ValueError(f"choose_{policy} must return 'A' or 'B'; got {s!r}.")
        decision = dict(id=rid, arrival_ms=t, work_ms=work, server=s)
        for server, stats in state.items():
            values = dict(stats, outstanding=stats["running"] + stats["queued"],
                          work_left_ms=stats["running_left_ms"] + stats["queued_work_ms"])
            decision.update({f"{server}_{key}": value for key, value in values.items()})
        decisions.append(decision)
        last_end = history[s][-1][1] if history[s] else 0
        start = max(t, last_end)
        end = start + work * SCALE[s]
        history[s].append((start, end))
        result = (rid, t, work, s, start, end, start - t, end - t)
        rows.append(dict(zip(LOG_FIELDS, result)))
    return rows, decisions


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def summarize(policy, rows):
    return dict(
        policy=policy.upper(),
        mean_wait_ms=round(mean(r["wait_ms"] for r in rows), 1),
        mean_response_ms=round(mean(r["response_ms"] for r in rows), 1),
        last_end_ms=max(r["end_ms"] for r in rows),
    )


def gantt_panel(policy, rows, limit):
    x0, width = 70, 815
    svg = [f'<svg viewBox="0 0 925 155" role="img" aria-label="{policy} Gantt chart">']
    for i in range(6):
        ms = limit * i // 5
        x = x0 + width * ms / limit
        svg.append(f'<line class="grid" x1="{x:.1f}" x2="{x:.1f}" y1="18" y2="114"/>')
        svg.append(f'<text x="{x:.1f}" y="137" text-anchor="middle">{ms}</text>')
    for s, y, color in (("A", 27, "#2563a6"), ("B", 77, "#9c4b20")):
        svg.append(f'<text x="18" y="{y + 21}">{s}</text>')
        for r in rows:
            if r["server"] != s:
                continue
            rid, start, end = r["id"], r["start_ms"], r["end_ms"]
            x, w = x0 + width * start / limit, width * (end - start) / limit
            tip = f"Request {rid} | Server {s} | Start {start} ms | End {end} ms"
            svg.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="32" '
                       f'fill="{color}" stroke="white"><title>{tip}</title></rect>')
            if w >= 23:
                svg.append(f'<text class="job" x="{x + w/2:.1f}" y="{y + 21}" '
                           f'text-anchor="middle">R{rid}</text>')
    svg.append('<text x="891" y="137">ms</text></svg>')
    return f"<section><h2>{policy.upper()}</h2>{''.join(svg)}</section>"


def write_gantt(path, logs):
    last = max(r["end_ms"] for rows in logs.values() for r in rows)
    # Tick marks are shared by all policies in this report.
    limit = ((last + 499) // 500) * 500
    panels = "".join(gantt_panel(p, rows, limit) for p, rows in logs.items())
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<title>Lab 6 Gantt charts</title>
<style>
body{font:16px system-ui,sans-serif;max-width:980px;margin:28px auto;padding:0 18px}
section{border-top:1px solid #cbd5e1;padding-top:10px;margin:14px 0}
svg{width:100%;height:auto;font:14px system-ui,sans-serif}
.grid{stroke:#c7cdd5}.job{fill:white;pointer-events:none;font-size:12px}
</style><h1>Lab 6: Routing Gantt charts</h1>
<p>Bars show execution only. Blank time on a row means that server is idle.
Hover over a bar for its request ID and exact times.</p>"""
    path.write_text(page + panels + "</html>\n", encoding="utf-8")


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Lab 6 routing simulator")
    parser.add_argument("policy", nargs="?", default="all",
                        choices=("all", *POLICIES))
    parser.add_argument("--input", type=Path, default=here / "requests.csv")
    args = parser.parse_args()
    selected = tuple(POLICIES) if args.policy == "all" else (args.policy,)
    try:
        requests = read_requests(args.input)
        runs = {p: simulate(requests, p) for p in selected}
        logs = {p: rows for p, (rows, _) in runs.items()}
    except (OSError, TypeError, ValueError, NotImplementedError) as exc:
        parser.exit(1, f"Error: {exc}\n")

    out = here / "results" / args.policy
    out.mkdir(parents=True, exist_ok=True)
    for policy, rows in logs.items():
        write_csv(out / f"{policy}.csv", LOG_FIELDS, rows)
        write_csv(out / f"{policy}_decisions.csv", DECISION_FIELDS, runs[policy][1])
    summary = [summarize(p, rows) for p, rows in logs.items()]
    write_csv(out / "summary.csv", SUMMARY_FIELDS, summary)
    write_gantt(out / "gantt.html", logs)
    for r in summary:
        print(f"{r['policy']}: mean wait={r['mean_wait_ms']:.1f} ms, "
              f"mean response={r['mean_response_ms']:.1f} ms, "
              f"last finish={r['last_end_ms']} ms")
    print(f"{len(requests)} requests per policy. Results: {out}")


if __name__ == "__main__":
    main()
