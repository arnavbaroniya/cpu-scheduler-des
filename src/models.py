from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional


class ProcessState(Enum):
    NEW = auto()
    READY = auto()
    RUNNING = auto()
    WAITING = auto()
    TERMINATED = auto()

class EventType(Enum):
    ARRIVAL = auto()
    BURST_END = auto()
    QUANTUM_EXPIRED = auto()
    IO_REQUEST = auto()
    IO_COMPLETION = auto()
    PRIORITY_BOOST = auto()


@dataclass
class Process:

    # invariant specs
    pid : int
    arrival_time : float
    burst_time : float
    priority : int = 0

    # dynamic simulation state
    state : ProcessState = field(default = ProcessState.NEW)
    remaining_time : float = field(init = False)
    generation : int = 0                                          # 

    # I/O Tracking
    total_io_time : float = 0.0
    io_start_time : Optional[float] = None

    # preemptive and scheduling bookkeeping.
    last_dispatch_time: Optional[float] = None

    # visual history for the gantt chart.
    execution_intervals: list[tuple[float, float]] = field(default_factory=list)

    # evaluation timestamps.
    start_time : Optional[float] = None
    completion_time : Optional[float] = None

    def __post_init__(self) -> None:
        self.remaining_time = self.burst_time

    # evaluation metrics.

    @property
    def turnaround_time(self) -> Optional[float]:
        if self.completion_time is None:
            return None

        return (self.completion_time - self.arrival_time)

    @property
    def waiting_time(self) -> Optional[float]:
        if self.completion_time is None:
            return None

        return (self.turnaround_time - self.burst_time - self.total_io_time)

    @property
    def response_time(self) -> Optional[float]:
        if self.start_time is None:
            return None

        return (self.start_time - self.arrival_time)

    @property
    def normalized_turnaround_time(self) -> Optional[float]:
        if self.turnaround_time is None or self.burst_time == 0:
            return None
        return (self.turnaround_time / self.burst_time)


@dataclass(order=True)
class Event:
    timestamp : float
    event_id : int
    event_type : EventType = field(compare=False)
    process: Optional[Process] = field(compare=False, default=None)
    generation : int = field(compare=False, default=0)