"""Frame-based timeline mapping for ordered cuts from one immutable source."""
from dataclasses import dataclass
from fractions import Fraction

from .captions import WORD_TIMINGS


def timecode(value):
    if type(value) not in (int, float):
        raise ValueError("Expected a finite timestamp")
    try:
        return Fraction(str(value))
    except ValueError as exc:
        raise ValueError("Expected a finite timestamp") from exc


@dataclass(frozen=True)
class Cut:
    id: str
    source_start: Fraction
    source_end: Fraction
    first_frame: int
    end_frame: int
    fps: int

    @property
    def frames(self):
        return self.end_frame - self.first_frame

    @property
    def duration(self):
        return Fraction(self.frames, self.fps)

    @property
    def speed(self):
        return (self.source_end - self.source_start) / self.duration

    def relative(self, source):
        return (source - self.source_start) / self.speed

    def to_output(self, source):
        source = timecode(source)
        if not self.source_start <= source <= self.source_end:
            raise ValueError("Source timestamp is outside the selected segment")
        return Fraction(self.first_frame, self.fps) + self.relative(source)

    def describe(self, order):
        return dict(id=self.id, order=order, sourceStartSeconds=float(self.source_start),
                    sourceEndSeconds=float(self.source_end), outputStartFrame=self.first_frame,
                    outputEndFrame=self.end_frame, outputStartSeconds=self.first_frame/self.fps,
                    outputEndSeconds=self.end_frame/self.fps, durationSeconds=float(self.duration),
                    effectiveSpeed=float(self.speed))

    def captions(self, cues):
        for cue in cues:
            start = max(self.source_start, timecode(cue["start"]))
            end = min(self.source_end, timecode(cue["end"]))
            if start >= end:
                continue
            mapped = dict(cue, start=float(self.relative(start)), end=float(self.relative(end)))
            if start != timecode(cue["start"]) or end != timecode(cue["end"]):
                # A partial cue keeps the corrected line as text without animating unheard words.
                mapped.pop("words", None)
            elif isinstance(cue.get("words"), list):
                mapped["words"] = []
                for word in cue["words"]:
                    pair = word_times(word)
                    if pair is not None and start <= pair[0] < pair[1] <= end:
                        a,b = pair
                        mapped["words"].append(dict(word,start=float(self.relative(a)),end=float(self.relative(b))))
            yield mapped

    def framing(self, framing):
        points = framing.get("keyframes", [])
        if not points:
            return framing
        keys = [(timecode(at), centre) for at, centre in points]

        def centre_at(at):
            if at <= keys[0][0]:
                return keys[0][1]
            for (a, left), (b, right) in zip(keys, keys[1:]):
                if at <= b:
                    return left + (right-left)*float((at-a)/(b-a))
            return keys[-1][1]

        times = [self.source_start, *(at for at,_ in keys if self.source_start<at<self.source_end),
                 self.source_end]
        return dict(framing, keyframes=[[float(self.relative(at)), centre_at(at)] for at in times])


class TimelineMap:
    def __init__(self, segments, fps):
        self.fps = fps
        self.cuts = {}
        frame = 0
        for segment in segments:
            start, end = map(timecode, (segment["startSeconds"], segment["endSeconds"]))
            speed = timecode(segment.get("playbackSpeed", 1))
            frames = int((end-start)*fps/speed + Fraction(1,2))
            if frames < 1:
                raise ValueError("Each segment must cover at least one output frame")
            cut = Cut(segment["id"],start,end,frame,frame+frames,fps)
            self.cuts[cut.id] = cut
            frame = cut.end_frame
        self.frames = frame

    @property
    def duration(self):
        return Fraction(self.frames,self.fps)

    def to_source(self, output):
        output = timecode(output)
        for cut in self.cuts.values():
            first = Fraction(cut.first_frame,self.fps)
            if first <= output < Fraction(cut.end_frame,self.fps):
                return cut.id, cut.source_start+(output-first)*cut.speed
        raise ValueError("Output timestamp is outside the story")

    def describe(self):
        return dict(fps=self.fps, frames=self.frames, durationSeconds=float(self.duration),
                    segments=[cut.describe(index) for index,cut in enumerate(self.cuts.values(),1)])


def source_annotations(cues, offset):
    """Lift existing clip-relative captions into source time during migration or reuse."""
    def move(item):
        return dict(item, start=float(timecode(offset)+timecode(item["start"])),
                    end=float(timecode(offset)+timecode(item["end"])))

    result = []
    for cue in cues:
        shifted = move(cue)
        if isinstance(cue.get("words"),list):
            shifted["words"] = [move(word) for word in cue["words"] if word_times(word) is not None]
        result.append(shifted)
    return result


def word_times(word):
    if isinstance(word,dict) and word.get("timing") in WORD_TIMINGS:
        try:
            return timecode(word.get("start")), timecode(word.get("end"))
        except ValueError:
            return None
