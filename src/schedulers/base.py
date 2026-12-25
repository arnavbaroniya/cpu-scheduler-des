from abc import ABC, abstractmethod
from typing import Optional
from src.models import Process

# base interface that every scheduling algorithm inherits from
class BaseScheduler(ABC):

    @abstractmethod
    def add_process(self, process: Process) -> None:
        # put a ready process into the scheduler's queue/structure
        pass

    @abstractmethod
    def get_next_process(self) -> Optional[Process]:
        # pick the next process to run, or return None if nothing is waiting
        pass

    @abstractmethod
    def is_empty(self) -> bool:
        # check if there are any processes left waiting
        pass

    @property
    def is_preemptive(self) -> bool:
        # override to True for schedulers that can interrupt a running process
        return False
    
    def should_preempt(self, running_process: Process, new_process: Process, current_time: float) -> bool:
        # decides if a newly arrived process should interrupt
        return False
    
    def get_time_slice(self, process: Process) -> Optional[float]:
        # max time the process can run before yielding; None means run to completion
        return None

    def on_process_run(self, process: Process, elapsed: float, expired: bool) -> None:
        # called after a process uses some CPU time and yields or gets preempted
        pass

    def on_process_complete(self, process: Process) -> None:
        # called when a process finishes, cleans up extra metadata...
        pass

    def on_slice_end(self, process: Process, start_time: float, duration: float) -> None:
        # called right after a run slice ends, before any demotion or cleanup happens
        pass

    def get_boost_interval(self) -> Optional[float]:
        # how often to trigger a priority boost (for MLFQ) (None will disable this)
        return None

    def boost_all(self, current_time: Optional[float] = None) -> None:
        # move all active processes back to top priority (does nothing by default)
        pass