from collections import deque
from typing import Optional
from src.models import Process
from src.schedulers.base import BaseScheduler

class FCFSScheduler(BaseScheduler):
    def __init__(self):
        self.ready_queue : deque[Process] = deque()

    def add_process(self, process) -> None:
        self.ready_queue.append(process)

    def get_next_process(self) -> Optional[Process]:
        if self.is_empty():
            return None
        return self.ready_queue.popleft()

    def is_empty(self) -> bool:
        return (len(self.ready_queue) == 0)

    def __len__(self) -> int:
        return len(self.ready_queue)