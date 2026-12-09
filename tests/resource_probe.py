"""Memory sampling for local-workload measurements (EDT-013, INF-010). Measurement only: it changes nothing it watches.

    with Sampler(roots=[pid, ...]) as sampler:
        ...
    sampler.report()

Every `interval` seconds it records the resident memory of each root and everything under it, the system's available
memory and swap, and on macOS the kernel memory pressure level. Every `footprint_every` samples it also records each
process's physical footprint with `/usr/bin/footprint`, which counts GPU (Metal) memory that resident size may miss.
"""
import platform
import re
import subprocess
import threading
import time

import psutil

FOOTPRINT = re.compile(r"Footprint:\s+(\d+)\s+B")


def pressure():
    """macOS memory pressure level: 1 normal, 2 warning, 4 critical. None elsewhere."""
    if platform.system() != "Darwin":
        return None
    try:
        return int(subprocess.run(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True, text=True,
                                  timeout=5).stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def footprint(pid):
    if platform.system() != "Darwin":
        return None
    try:
        out = subprocess.run(["/usr/bin/footprint", "-f", "bytes", "-p", str(pid)], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    match = FOOTPRINT.search(out)
    return int(match.group(1)) if match else None


def tree(pid):
    try:
        root = psutil.Process(pid)
        return [root, *root.children(recursive=True)]
    except psutil.Error:
        return []


class Sampler:
    def __init__(self, roots=(), names=(), interval=0.5, footprint_every=4):
        self.roots, self.names, self.interval, self.footprint_every = list(roots), list(names), interval, footprint_every
        self.samples, self.stop_flag, self.thread, self.remote = [], threading.Event(), None, set()

    def watched(self):
        found = {}
        for pid in self.roots:
            for process in tree(pid):
                found[process.pid] = process
        if self.names:
            for process in psutil.process_iter(["name"]):
                if any(name in (process.info["name"] or "") for name in self.names):
                    for item in tree(process.pid):
                        found[item.pid] = item
        return found

    def sample(self, count):
        processes = self.watched()
        rss, names = {}, {}
        for pid, process in processes.items():
            try:
                rss[pid] = process.memory_info().rss
                names[pid] = process.name()
            except psutil.Error:
                pass
        for pid, process in processes.items():
            try:
                for connection in process.net_connections(kind="inet"):
                    if connection.raddr and not str(connection.raddr.ip).startswith(("127.", "::1")):
                        self.remote.add(f"{names.get(pid, '?')}->{connection.raddr.ip}:{connection.raddr.port}")
            except psutil.Error:
                pass
        memory, swap = psutil.virtual_memory(), psutil.swap_memory()
        entry = dict(t=time.time(), rss=sum(rss.values()), processes=len(rss), available=memory.available, swapUsed=swap.used,
                     pressure=pressure())
        if count % self.footprint_every == 0:
            prints = {pid: footprint(pid) for pid in rss}
            entry["footprint"] = sum(value for value in prints.values() if value)
            entry["top"] = sorted(((names.get(pid, "?"), value) for pid, value in prints.items() if value), key=lambda item: -item[1])[:5]
        self.samples.append(entry)

    def run(self):
        count = 0
        while not self.stop_flag.is_set():
            started = time.monotonic()
            try:
                self.sample(count)
            except Exception as exc:                       # a measurement failure must not stop the work measured
                self.samples.append(dict(t=time.time(), error=str(exc)))
            count += 1
            self.stop_flag.wait(max(0.0, self.interval-(time.monotonic()-started)))

    def add(self, pid):
        self.roots.append(pid)

    def __enter__(self):
        self.baseline = dict(available=psutil.virtual_memory().available, swapUsed=psutil.swap_memory().used, pressure=pressure(),
                             total=psutil.virtual_memory().total)
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.stop_flag.set()
        self.thread.join(30)

    def report(self):
        good = [entry for entry in self.samples if "error" not in entry]
        peak = lambda key: max((entry.get(key) or 0 for entry in good), default=None)
        fp = [entry for entry in good if "footprint" in entry]
        top = max(fp, key=lambda entry: entry["footprint"])["top"] if fp else []
        return dict(samples=len(good), errors=len(self.samples)-len(good), seconds=round(good[-1]["t"]-good[0]["t"], 1) if good else 0,
                    peakRssBytes=peak("rss"), peakFootprintBytes=peak("footprint"), footprintAtPeak=top,
                    minAvailableBytes=min((entry["available"] for entry in good), default=None),
                    swapUsedDeltaBytes=(max((entry["swapUsed"] for entry in good), default=0)-self.baseline["swapUsed"]),
                    worstPressure=max((entry["pressure"] or 0 for entry in good), default=None), baseline=self.baseline,
                    remoteConnections=sorted(self.remote))
