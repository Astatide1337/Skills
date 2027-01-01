"""Local T3 v2 elapsed seconds by tool. Rows give count, failed, median, p95, max, sum.
Calls overlap and can include human waits. Sums are not wall time or CPU time.
"""
import argparse
from collections import defaultdict
from datetime import datetime
import json
from math import ceil
import os
from pathlib import Path
import sqlite3
from statistics import median


def report(db, thread):
    sql = """SELECT type, status, payload_json FROM orchestration_v2_projection_turn_items
             WHERE type IN ('command_execution', 'dynamic_tool', 'subagent',
                            'web_search', 'file_search', 'file_change')"""
    if thread:
        sql += " AND thread_id = ?"
    durations = defaultdict(list)
    failed = defaultdict(int)
    excluded = 0
    for kind, status, raw in db.execute(sql, (thread,) if thread else ()):
        try:
            item = json.loads(raw)
            start = datetime.fromisoformat(item["startedAt"])
            end = datetime.fromisoformat(item["completedAt"])
            if end < start:
                raise ValueError("negative duration")
        except (KeyError, TypeError, ValueError):
            excluded += 1
            continue
        name = "shell" if kind == "command_execution" else kind
        if kind == "dynamic_tool":
            name = item.get("toolName") or kind
        durations[name].append((end - start).total_seconds())
        failed[name] += status == "failed"
    tools = {}
    for name, times in sorted(durations.items(), key=lambda pair: -sum(pair[1])):
        times.sort()
        n = len(times)
        tools[name] = [n, failed[name], median(times), times[ceil(n * .95) - 1],
                       times[-1], round(sum(times), 3)]
    return {"excluded": excluded, "tools": tools}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--thread", metavar="THREAD_ID", default=os.getenv("T3CODE_THREAD_ID"),
                       help="select one thread, overriding T3CODE_THREAD_ID")
    scope.add_argument("--all", action="store_true", help="scan all local threads instead of the current one")
    args = parser.parse_args()
    thread = None if args.all else args.thread
    if not thread and not args.all:
        parser.error("provide --thread THREAD_ID when T3CODE_THREAD_ID is absent, or explicitly select --all")
    path = Path.home() / ".t3/userdata/statev2.sqlite"
    try:
        db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        print(json.dumps(report(db, thread), indent=2))
    except sqlite3.Error as error:
        parser.error(str(error))
