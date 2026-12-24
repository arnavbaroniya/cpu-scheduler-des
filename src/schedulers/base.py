from abc import ABC, abstractmethod
from typing import Optional
from src.models import Process

class BaseScheduler(ABC):
    # an abstract interface for all scheduling algorithms.

    @abstractmethod
    def add_process(self, process : Process) -> None:
        pass

    @abstractmethod
    def get_next_process(self) -> Optional[Process]:
        pass

    @abstractmethod
    def is_empty(self) -> bool:
        pass

    def get_time_slice(self, process: Process) -> Optional[float]:
        return None

    def should_preempt(self, running_process: Process, new_process: Process, current_time : float) -> bool:
        return False

    @property
    def is_preemptive(self) -> bool:
        return False

    def on_process_run(self, process: Process, elapsed: float, expired: bool) -> None:
        """Called when a process yields/preempts after consuming `elapsed` CPU time."""
        pass

    def on_process_complete(self, process: Process) -> None:
        """Called when a process terminates so stateful schedulers can drop its metadata."""
        pass

    def get_boost_interval(self) -> Optional[float]:
        """Returns the periodic priority-boost interval S, or None if unused."""
        return None

    def boost_all(self) -> None:
        """Resets all active jobs to the highest priority tier (no-op by default)."""
        pass

    def on_slice_end(self, process: Process, start_time: float, duration: float) -> None:
        """Called right after a slice completes, before demotion or metadata cleanup."""
        pass

    def boost_all(self, current_time: Optional[float] = None) -> None:
        """Resets all active jobs to the highest priority tier (no-op by default)."""
        pass