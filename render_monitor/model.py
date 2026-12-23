"""Pure render measurements. Times are monotonic seconds."""
import re
from dataclasses import dataclass, field

SAMPLES = re.compile(r"\b(?:Sample|Rendering)\s+(\d+)\s*/\s*(\d+)", re.I)
LEFT = re.compile(r"Remaining:\s*((?:\d+:){1,2}\d+(?:\.\d+)?)", re.I)


@dataclass
class Session:
    project: str
    scene: str
    engine: str
    folder: str
    start: int
    end: int
    step: int
    frame: int
    began: float
    animation: bool | None = None
    status: str = "Rendering"
    history: list[tuple[int, float]] = field(default_factory=list)
    written: int = 0
    outputs: dict[int, str] = field(default_factory=dict)
    frame_samples: dict[int, tuple[int,int]] = field(default_factory=dict)
    preparation: dict[int, float] = field(default_factory=dict)
    since: float | None = None
    stopped: float | None = None
    sample: int = 0
    limit: int = 0
    remaining: float | None = None

    def begin_frame(self, frame: int, now: float):
        if self.history:
            self.animation = True
        self.frame, self.since = frame, now
        self.sample = self.limit = 0
        self.remaining = None
        self.preparation.pop(frame, None)

    def stats(self, line: str, now: float | None = None):
        if self.since is None:
            return
        if match := SAMPLES.search(line):
            self.sample, self.limit = map(int, match.groups())
            if now is not None and self.frame not in self.preparation:
                self.preparation[self.frame] = max(0., now - self.since)
            self.remaining = None
        if match := LEFT.search(line):
            value = 0.
            for part in match[1].split(":"):
                value = value * 60 + float(part)
            self.remaining = value

    def post(self, now: float):
        if self.since is not None:
            if self.limit:
                self.frame_samples[self.frame] = (self.sample, self.limit)
            self.history.append((self.frame, now - self.since))
            self.since = None
            self.remaining = 0.

    def finish(self, now: float, success: bool):
        self.stopped = now
        self.status = "Complete" if success else "Cancelled / error"
        if success and self.animation is None and len(self.history) == 1:
            self.animation = False

    @property
    def total(self):
        if hasattr(self,"job_total"):
            return self.job_total
        if self.animation is None:
            return None
        return len(range(self.start, self.end + 1, self.step)) if self.animation else 1

    @property
    def fraction(self):
        if self.since is None and self.history:
            return 1.
        return min(1., self.sample / self.limit) if self.limit else None

    @property
    def progress(self):
        if self.status == "Complete":
            return 1.
        if self.total:
            partial = (self.fraction or 0.) if self.since is not None else 0.
            return min(1., (len(self.history) + partial) / self.total)

    def elapsed(self, now):
        return (self.stopped if self.stopped is not None else now) - self.began

    def split_time(self, frame: int, now: float):
        """Observable sampling boundary, not a pure render-engine timer."""
        total = dict(self.history).get(frame)
        if total is None and frame == self.frame and self.since is not None:
            total = self.frame_time(now)
        if total is None:
            return None, None, None
        preparation = self.preparation.get(frame)
        if preparation is None:
            return None, None, total
        preparation = min(preparation, total)
        return preparation, total - preparation, total

    def chart_times(self, show_preparation: bool):
        """Switch only the graph. Keep history and ETA based on full durations."""
        return {frame: total if show_preparation else max(0., total-self.preparation.get(frame, 0.))
                for frame, total in self.history}

    def frame_time(self, now):
        if self.since is not None:
            return self.began + self.elapsed(now) - self.since
        return self.history[-1][1] if self.history else 0.

    def eta(self, now):
        if self.stopped is not None or not self.total:
            return None
        durations = self.history[max(1, len(self.history)-8):] or self.history
        mean = sum(t for _, t in durations)/len(durations) if durations else None
        count = self.total - len(self.history)
        left = 0.
        if self.since is not None:
            count -= 1
            if self.remaining is not None:
                left = self.remaining
            elif mean:
                left = max(0., mean - self.frame_time(now))
            else:
                return None
        if count <= 0:
            return left
        if mean:
            return left + count * mean

    def chart_frames(self, capacity: int) -> range:
        """Keep individual frame slots, even across skipped or retried frames."""
        if not self.animation:
            return range(self.frame, self.frame + 1)
        frames = range(self.start, self.end + 1, self.step)
        capacity = max(1, capacity)
        current = (self.frame - self.start) // self.step
        first = max(0, min(current - capacity // 2, len(frames) - capacity))
        return frames[first:first + capacity]
