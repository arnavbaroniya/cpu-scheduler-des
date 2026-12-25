from collections import deque
from dataclasses import dataclass
from typing import Optional
from src.models import Process
from src.schedulers.base import BaseScheduler

# keeps MLFQ-specific state out of the generic Process dataclass.
@dataclass
class MlfqMetadata:
    currQueue: int = 0
    remAllotment: float = 0.0


class MlfqScheduler(BaseScheduler):
    def __init__(self, levels: int = 3, quanta: Optional[list[float]] = None, allotments: Optional[list[float]] = None, boost_every: Optional[float] = 50.0) -> None:
        self.slice_history: list[tuple[int, float, float, int]] = []
        self.boosts: list[float] = []

        if levels < 1:
            raise ValueError("levels must be at least 1.")

        if quanta is None:
            self.quanta: list[float] = [2.0 * (2**i) for i in range(levels)]
        else:
            if len(quanta) != levels:
                raise ValueError("quanta length must match levels.")
            if any(q <= 0 for q in quanta):
                raise ValueError("All time quanta must be strictly positive.")
            self.quanta = [float(q) for q in quanta]

        if allotments is None:
            self.allotments: list[float] = list(self.quanta)
        else:
            if len(allotments) != levels:
                raise ValueError("allotments length must match levels.")
            if any(a <= 0 for a in allotments):
                raise ValueError("All allotments must be strictly positive.")
            self.allotments = [float(a) for a in allotments]

        if boost_every is not None and boost_every <= 0:
            raise ValueError("boost_every must be strictly positive or None.")

        self.levels: int = levels
        self.boost_every: Optional[float] = float(boost_every) if boost_every is not None else None
        self.queues: list[deque[Process]] = [deque() for _ in range(levels)]
        self.process_meta: dict[int, MlfqMetadata] = {}

    def checkReg(self, process: Process) -> MlfqMetadata:
        # register new processes at top priority (Q0) with a full allotment
        if process.pid not in self.process_meta:
            self.process_meta[process.pid] = MlfqMetadata(currQueue=0, remAllotment=self.allotments[0])
        return self.process_meta[process.pid]

    def add_process(self, process: Process) -> None:
        meta = self.checkReg(process)
        self.queues[meta.currQueue].append(process)

    def get_next_process(self) -> Optional[Process]:
        # grabbing the front job from the highest non-empty queue
        for queue in self.queues:
            if queue:
                return queue.popleft()
        return None

    def is_empty(self) -> bool:
        return all(len(queue) == 0 for queue in self.queues)

    @property
    def is_preemptive(self) -> bool:
        return True

    def __len__(self) -> int:
        return sum(len(queue) for queue in self.queues)

    def get_time_slice(self, process: Process) -> Optional[float]:
        # cap the run slice by whichever runs out first: tier quantum or allotment
        meta = self.checkReg(process)
        return min(self.quanta[meta.currQueue], meta.remAllotment)

    def should_preempt(self, running_process: Process, new_process: Process, current_time: float) -> bool:
        # only preempt if the arriving job sits in a strictly higher tier
        cur_m = self.process_meta.get(running_process.pid)
        new_m = self.process_meta.get(new_process.pid)

        cur_lvl = cur_m.currQueue if cur_m is not None else 0
        new_lvl = new_m.currQueue if new_m is not None else 0
        return new_lvl < cur_lvl

    def on_process_run(self, process: Process, elapsed: float, expired: bool) -> None:
        # subtract CPU time used and demote once the tier allotment is spent
        meta = self.checkReg(process)
        meta.remAllotment -= elapsed

        if meta.remAllotment <= 1e-9:
            if meta.currQueue < self.levels - 1:
                meta.currQueue += 1
            meta.remAllotment = self.allotments[meta.currQueue]

    def on_process_complete(self, process: Process) -> None:
        self.process_meta.pop(process.pid, None)

    def get_boost_every(self) -> Optional[float]:
        return self.boost_every

    def on_slice_end(self, process: Process, start_time: float, duration: float) -> None:
        # adds slice to history before demotion or cleanup
        if duration <= 1e-9:
            return
        meta = self.checkReg(process)
        self.slice_history.append((process.pid, start_time, duration, meta.currQueue))

    def boost_all(self, current_time: Optional[float] = None) -> None:
        # move all active jobs back to Q0 and reset their allotments
        if current_time is not None and self.process_meta:
            self.boosts.append(current_time)

        for meta in self.process_meta.values():
            meta.currQueue = 0
            meta.remAllotment = self.allotments[0]

        for q in self.queues[1:]:
            while q:
                self.queues[0].append(q.popleft())