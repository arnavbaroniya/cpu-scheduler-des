from src.models import Process
from src.schedulers.base import BaseScheduler
from collections import deque
from typing import Optional

class RoundRobinScheduler(BaseScheduler):
    def __init__(self, quantum : float = 2.0) -> None:
        if quantum <= 0:
            raise ValueError("Time Quantum for Round Robin must be strictly positive.")
        
        self.quantum = quantum
        self.ready_queue : deque[Process] = deque()

    def add_process(self, process : Process) -> None:
        self.ready_queue.append(process)

    def get_next_process(self) -> Optional[Process]:
        if self.is_empty():
            return None
        return self.ready_queue.popleft()

    def is_empty(self) -> bool:
        return (len(self.ready_queue) == 0)

    def get_time_slice(self, process : Process) -> Optional[float]:
        return self.quantum

    @property
    def is_preemptive(self) -> bool:
        return True

    def __len__(self) -> int:
        return len(self.ready_queue)