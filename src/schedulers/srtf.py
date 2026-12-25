from src.models import Process
from src.schedulers.base import BaseScheduler
import heapq
from typing import Optional

class SRTFScheduler(BaseScheduler):
    def __init__(self) -> None:
        self.ready_heap : list[tuple[float, float, int, Process]] = []

    @property
    def is_preemptive(self) -> bool:
        return True

    def add_process(self, process : Process) -> None:
        heapq.heappush(self.ready_heap, (process.rem_time, process.arr_time, process.pid, process))

    def get_next_process(self) -> Optional[Process]:
        if self.is_empty():
            return None
        _, _, _, process = heapq.heappop(self.ready_heap)
        return process

    def is_empty(self) -> bool:
        return (len(self.ready_heap) == 0)

    def __len__(self) -> int:
        return len(self.ready_heap)

    def should_preempt(self, running_process : Process, new_process : Process, current_time : float) -> bool:
        elapsed = current_time - running_process.last_run
        activeRemaining = running_process.rem_time - elapsed

        return new_process.rem_time < activeRemaining

    