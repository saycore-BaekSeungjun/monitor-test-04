#!/usr/bin/env python3
import argparse
import os
import statistics
import time
from datetime import datetime

LOG = "/var/log/agent-app/monitor.log"


def parse_args():
    p = argparse.ArgumentParser(description="agent-app resource monitor")
    p.add_argument("--samples", type=int, default=10, help="수집 횟수")
    p.add_argument("--interval", type=float, default=1.0, help="수집 간격(초)")
    p.add_argument("--cpu-limit", type=float, default=20.0)
    p.add_argument("--mem-limit", type=float, default=10.0)
    p.add_argument("--port", type=int, default=15034)
    return p.parse_args()


def sample_cpu():
    def snap():
        with open("/proc/stat") as f:
            parts = [int(x) for x in f.readline().split()[1:8]]
        return parts[3], sum(parts)
    i1, t1 = snap()
    time.sleep(0.2)
    i2, t2 = snap()
    return (1 - (i2 - i1) / (t2 - t1)) * 100 if t2 != t1 else 0.0


def sample_mem():
    vals = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":")
            vals[k.strip()] = float(v.split()[0])
    return (1 - vals["MemAvailable"] / vals["MemTotal"]) * 100


def is_listening(port):
    hexport = format(port, "04X")
    with open("/proc/net/tcp") as f:
        return any(line.split()[1].split(":")[1] == hexport and line.split()[3] == "0A"
                   for line in list(f)[1:])


def summarize(label, series):
    peak = max(series, key=lambda s: s[1])
    low = min(series, key=lambda s: s[1])
    avg = statistics.mean(v for _, v in series)
    print(f"[{label}]")
    print(f"Average : {avg:.1f}%")
    print(f"Maximum : {peak[1]:.1f}% at {peak[0]}")
    print(f"Minimum : {low[1]:.1f}% at {low[0]}")


def main():
    args = parse_args()
    print(f"Checking port {args.port}... {'[OK]' if is_listening(args.port) else '[FAIL]'}")
    cpu_series, mem_series = [], []
    for n in range(args.samples):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cpu, mem = sample_cpu(), sample_mem()
        cpu_series.append((ts, cpu))
        mem_series.append((ts, mem))
        flag = " <- CPU WARNING" if cpu > args.cpu_limit else ""
        flag += " <- MEM WARNING" if mem > args.mem_limit else ""
        print(f"#{n + 1:02d} {ts} CPU {cpu:5.1f}% MEM {mem:5.1f}%{flag}")
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a") as out:
            out.write(f"[{ts}] CPU:{cpu:.1f}% MEM:{mem:.1f}%\n")
        if n + 1 < args.samples:
            time.sleep(args.interval)
    print("\n====== STATISTICS REPORT ======")
    summarize("CPU", cpu_series)
    summarize("Memory", mem_series)
    print("[Samples]")
    print(f"Data Points: {args.samples} samples")


if __name__ == "__main__":
    main()
