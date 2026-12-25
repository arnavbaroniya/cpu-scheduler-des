from dataclasses import dataclass, field
from enum import Enum, auto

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
    arr_time : float
    burst : float
    priority : int = 0

    # dynamic simulation state
    state : ProcessState = field(default = ProcessState.NEW)
    rem_time : float = field(init = False)
    gen : int = 0                                          # 

    # I/O Tracking
    total_io_time : float = 0.0
    io_start_time : float | None = None

    # preemptive and scheduling bookkeeping.
    last_run: float | None = None

    # visual history for the gantt chart.
    slices: list[tuple[float, float]] = field(default_factory=list)

    # evaluation times.
    start_time : float | None = None
    finishTime : float | None = None

    def __post_init__(self) -> None:
        self.rem_time = self.burst

    # evaluation metrics.

    @property
    def tat(self) -> float | None:
        if self.finishTime is None:
            return None

        return (self.finishTime - self.arr_time)

    @property
    def wait_time(self) -> float | None:
        if self.finishTime is None:
            return None

        return (self.tat - self.burst - self.total_io_time)

    @property
    def rt(self) -> float | None:
        # response time
        if self.start_time is None:
            return None

        return (self.start_time - self.arr_time)

    @property
    def ntat(self) -> float | None:
        if self.tat is None or self.burst == 0:
            return None
        return (self.tat / self.burst)


@dataclass(order=True)
class Event:
    time : float
    event_id : int
    event_type : EventType = field(compare=False)
    process: Process | None = field(compare=False, default=None)
    gen : int = field(compare=False, default=0)