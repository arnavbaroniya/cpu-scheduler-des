from collections import deque
from dataclasses import dataclass
from typing import Optional
from src.models import Process
from src.schedulers.base import BaseScheduler

@dataclass
class MlfqMetadata:
    """Tracks Mlfq-specific state outside the generic Process model."""

    current_queue: int = 0
    allotment_remaining: float = 0.0


class MlfqScheduler(BaseScheduler):
    def __init__(
        self,
        num_queues: int = 3,
        time_quanta: Optional[list[float]] = None,
        allotments: Optional[list[float]] = None,
        boost_interval: Optional[float] = 50.0,
    ) -> None:
        self.slice_history: list[tuple[int, float, float, int]] = []
        self.boost_times: list[float] = []

        if num_queues < 1:
            raise ValueError("num_queues must be at least 1.")

        if time_quanta is None:
            self.time_quanta: list[float] = [2.0 * (2**i) for i in range(num_queues)]
        else:
            if len(time_quanta) != num_queues:
                raise ValueError("time_quanta length must match num_queues.")
            if any(q <= 0 for q in time_quanta):
                raise ValueError("All time quanta must be strictly positive.")
            self.time_quanta = [float(q) for q in time_quanta]

        if allotments is None:
            self.allotments: list[float] = list(self.time_quanta)
        else:
            if len(allotments) != num_queues:
                raise ValueError("allotments length must match num_queues.")
            if any(a <= 0 for a in allotments):
                raise ValueError("All allotments must be strictly positive.")
            self.allotments = [float(a) for a in allotments]

        if boost_interval is not None and boost_interval <= 0:
            raise ValueError("boost_interval must be strictly positive or None.")

        self.num_queues: int = num_queues
        self.boost_interval: Optional[float] = (
            float(boost_interval) if boost_interval is not None else None
        )
        self.queues: list[deque[Process]] = [deque() for _ in range(num_queues)]
        self.process_meta: dict[int, MlfqMetadata] = {}

    def _ensure_registered(self, process: Process) -> MlfqMetadata:
        """Initializes metadata for a newly seen process in the highest tier (Q0)."""
        if process.pid not in self.process_meta:
            self.process_meta[process.pid] = MlfqMetadata(
                current_queue=0,
                allotment_remaining=self.allotments[0],
            )
        return self.process_meta[process.pid]

    def add_process(self, process: Process) -> None:
        """Enqueues the process at the tail of its current priority tier."""
        meta = self._ensure_registered(process)
        self.queues[meta.current_queue].append(process)

    def get_next_process(self) -> Optional[Process]:
        """Pops and returns the front process from the highest non-empty queue."""
        for queue in self.queues:
            if queue:
                return queue.popleft()
        return None

    def is_empty(self) -> bool:
        """Returns True if every priority queue is empty."""
        return all(len(queue) == 0 for queue in self.queues)

    def get_time_slice(self, process: Process) -> Optional[float]:
        """Caps the run slice to the smaller of the tier quantum and remaining allotment."""
        meta = self._ensure_registered(process)
        return min(self.time_quanta[meta.current_queue], meta.allotment_remaining)

    def should_preempt(
        self,
        running_process: Process,
        new_process: Process,
        current_time: float,
    ) -> bool:
        """Preempts only if the arriving process belongs to a strictly higher tier."""
        running_meta = self.process_meta.get(running_process.pid)
        new_meta = self.process_meta.get(new_process.pid)

        running_q = running_meta.current_queue if running_meta is not None else 0
        new_q = new_meta.current_queue if new_meta is not None else 0

        return new_q < running_q

    def on_process_run(self, process: Process, elapsed: float, expired: bool) -> None:
        """Deducts consumed CPU time and demotes the process once its allotment is spent."""
        meta = self._ensure_registered(process)
        meta.allotment_remaining -= elapsed

        if meta.allotment_remaining <= 1e-9:
            if meta.current_queue < self.num_queues - 1:
                meta.current_queue += 1
            meta.allotment_remaining = self.allotments[meta.current_queue]

    def on_process_complete(self, process: Process) -> None:
        """Clears scheduler metadata once a process terminates."""
        self.process_meta.pop(process.pid, None)

    def get_boost_interval(self) -> Optional[float]:
        """Returns the configured priority boost interval, or None if disabled."""
        return self.boost_interval

    def on_slice_end(self, process: Process, start_time: float, duration: float) -> None:
        """Logs (pid, start, duration, queue_level) before tier updates or cleanup."""
        if duration <= 1e-9:
            return
        meta = self._ensure_registered(process)
        self.slice_history.append((process.pid, start_time, duration, meta.current_queue))

    def boost_all(self, current_time: Optional[float] = None) -> None:
        """Moves all queued processes back to Q0 and resets active allotments."""
        if current_time is not None and self.process_meta:
            self.boost_times.append(current_time)

        for meta in self.process_meta.values():
            meta.current_queue = 0
            meta.allotment_remaining = self.allotments[0]

        for queue in self.queues[1:]:
            while queue:
                self.queues[0].append(queue.popleft())

    @property
    def is_preemptive(self) -> bool:
        return True

    def __len__(self) -> int:
        return sum(len(queue) for queue in self.queues)