"""Resource accounting and evaluation against manually annotated clips."""
import os
import sys
from difflib import SequenceMatcher
from threading import Event, Thread


class ResourceSampler:
    """Sample the current process and descendants, including short-lived encoders."""
    def __init__(self):
        self.stop = Event()
        self.peak = 0
        self.cpu = {}
        self.thread = None

    def __enter__(self):
        try:
            import psutil
        except ImportError:
            return self
        parent = psutil.Process()
        baseline = sum(parent.cpu_times()[:2])

        def sample():
            while True:
                rss = 0
                for process in [parent, *parent.children(recursive=True)]:
                    try:
                        rss += process.memory_info().rss
                        total = sum(process.cpu_times()[:2])
                        self.cpu[(process.pid,process.create_time())] = total - (baseline if process == parent else 0)
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue
                self.peak = max(self.peak,rss)
                if self.stop.wait(0.05):
                    break
        self.thread = Thread(target=sample,daemon=True)
        self.thread.start()
        return self

    def __exit__(self,*args):
        self.stop.set()
        if self.thread:
            self.thread.join()


def peak_memory():
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_ = [("cb",wintypes.DWORD),("faults",wintypes.DWORD)] + [
                (name,ctypes.c_size_t) for name in ("peak","working","pp","p","np","n","page","peakpage")]
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        if ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(-1),ctypes.byref(counters),counters.cb):
            return counters.peak
        return None
    import resource
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss if sys.platform == "darwin" else rss*1024


def distance(reference, hypothesis):
    row = list(range(len(hypothesis)+1))
    for i, a in enumerate(reference,1):
        next_row = [i]
        for j,b in enumerate(hypothesis,1):
            next_row.append(min(next_row[-1]+1,row[j]+1,row[j-1]+(a != b)))
        row = next_row
    return row[-1]


def evaluate(clips, reference):
    if len(reference) != len(clips):
        raise ValueError("Reference must contain one annotated word list per clip")
    errors = count = timed = 0
    timing_error = 0.0
    for clip, truth in zip(clips,reference):
        target = [w["text"].casefold() for w in truth]
        cues = clip.get("captions",[])
        actual = " ".join(c["text"] for c in cues).casefold().split()
        count += len(target)
        errors += distance(target,actual)
        words = [w for c in cues for w in c.get("words",[]) if w.get("timing") == "audio-aligned"]
        matches = SequenceMatcher(None,target,[w["text"].casefold() for w in words],autojunk=False)
        for a,b,n in matches.get_matching_blocks():
            for ref, hyp in zip(truth[a:a+n], words[b:b+n]):
                timing_error += abs(ref["start"]-hyp["start"]) + abs(ref["end"]-hyp["end"])
                timed += 1
    return dict(referenceWords=count,wordErrorRate=errors/count if count else None,
                matchedTimedWords=timed,wordBoundaryMaeSeconds=timing_error/(2*timed) if timed else None)
