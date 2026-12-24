import heapq
from typing import Optional
from src.models import Event, EventType, Process, ProcessState
from src.schedulers.base import BaseScheduler

class SimulationEngine:

    def __init__(self, scheduler : BaseScheduler) -> None:
        self.scheduler : BaseScheduler = scheduler
        self.current_time: float = 0.0
        self.fel: list[Event] = []
        self._event_counter: int = 0

        self.running_process: Optional[Process] = None
        self.completed_processes: list[Process] = []
        self.cpu_busy_time: float = 0.0

    def _next_event_id(self) -> int:
        self._event_counter += 1
        return self._event_counter

    def schedule_event(self, timestamp : float, event_type : EventType, process : Optional[Process]) -> None:
        event = Event(timestamp=timestamp, event_id=self._next_event_id(), event_type=event_type, process=process, generation=process.generation if process else 0,)

        heapq.heappush(self.fel, event)

    def load_processes(self, processes : list[Process]) -> Process:
        for p in processes:
            self.schedule_event(timestamp=p.arrival_time, event_type=EventType.ARRIVAL, process=p)

        boost_interval = self.scheduler.get_boost_interval()
        if boost_interval is not None and boost_interval > 0:
            start = min((p.arrival_time for p in processes), default=0.0)
            self.schedule_event(
                timestamp=start + boost_interval,
                event_type=EventType.PRIORITY_BOOST,
                process=None,
            )


    def run(self) -> list[Process]:
        while self.fel:
            event = heapq.heappop(self.fel)

            self.current_time = event.timestamp

            if event.process and event.generation != event.process.generation:
                continue

            match event.event_type:
                case EventType.ARRIVAL:
                    self._handle_arrival(event.process)
                case EventType.BURST_END:
                    self._handle_burst_end(event.process)
                case EventType.QUANTUM_EXPIRED:
                    self._handle_quantum_expired(event.process)
                case EventType.PRIORITY_BOOST:
                    self._handle_priority_boost()
                case _:
                    pass

        return self.completed_processes


    def _handle_arrival(self, process : Process) -> None:
        process.state = ProcessState.READY

        if self.running_process is None:
            self._dispatch(process)

        else:
            if self.scheduler.should_preempt(self.running_process, process, self.current_time):
                self._preempt_running_process()
                self._dispatch(process)
            else:
                self.scheduler.add_process(process)

    def _handle_burst_end(self, process: Process) -> None:
        elapsed = self.current_time - process.last_dispatch_time
        process.execution_intervals.append((process.last_dispatch_time, elapsed))
        self.cpu_busy_time += elapsed

        self.scheduler.on_slice_end(process, process.last_dispatch_time, elapsed)

        process.remaining_time = 0.0
        process.completion_time = self.current_time
        process.state = ProcessState.TERMINATED
        self.completed_processes.append(process)

        self.scheduler.on_process_complete(process)

        self.running_process = None

        next_process = self.scheduler.get_next_process()
        if next_process is not None:
            self._dispatch(next_process)

    def _handle_quantum_expired(self, process: Process) -> None:
        elapsed = self.current_time - process.last_dispatch_time
        process.execution_intervals.append((process.last_dispatch_time, elapsed))
        self.cpu_busy_time += elapsed

        self.scheduler.on_slice_end(process, process.last_dispatch_time, elapsed)

        process.remaining_time -= elapsed
        process.state = ProcessState.READY
        process.generation += 1

        self.scheduler.on_process_run(process, elapsed, expired=True)

        self.scheduler.add_process(process)
        self.running_process = None

        next_process = self.scheduler.get_next_process()
        if next_process is not None:
            self._dispatch(next_process)

    def _preempt_running_process(self) -> None:
        curr = self.running_process
        elapsed = self.current_time - curr.last_dispatch_time
        curr.execution_intervals.append((curr.last_dispatch_time, elapsed))
        self.cpu_busy_time += elapsed

        self.scheduler.on_slice_end(curr, curr.last_dispatch_time, elapsed)

        curr.remaining_time -= elapsed
        curr.state = ProcessState.READY
        curr.generation += 1

        self.scheduler.on_process_run(curr, elapsed, expired=False)

        self.scheduler.add_process(curr)
        self.running_process = None

    def _dispatch(self, process: Process) -> None:
        self.running_process = process
        process.state = ProcessState.RUNNING
        process.last_dispatch_time = self.current_time

        if process.start_time is None:
            process.start_time = self.current_time

        time_slice = self.scheduler.get_time_slice(process)

        if time_slice is None or time_slice >= process.remaining_time:
            self.schedule_event(
                timestamp=self.current_time + process.remaining_time,
                event_type=EventType.BURST_END,
                process=process
            )
        else:
            self.schedule_event(
                timestamp=self.current_time + time_slice,
                event_type=EventType.QUANTUM_EXPIRED,
                process=process
            )

    def _handle_priority_boost(self) -> None:
        if self.running_process is not None:
            curr = self.running_process
            elapsed = self.current_time - curr.last_dispatch_time
            if elapsed > 1e-9:
              curr.execution_intervals.append((curr.last_dispatch_time, elapsed))
              self.cpu_busy_time += elapsed
              self.scheduler.on_slice_end(curr, curr.last_dispatch_time, elapsed)
              curr.remaining_time -= elapsed
            curr.generation += 1
            self.running_process = None

            if curr.remaining_time <= 1e-9:
                curr.remaining_time = 0.0
                curr.completion_time = self.current_time
                curr.state = ProcessState.TERMINATED
                self.completed_processes.append(curr)
                self.scheduler.on_process_complete(curr)
            else:
                curr.state = ProcessState.READY
                self.scheduler.add_process(curr)

        self.scheduler.boost_all(self.current_time)

        next_process = self.scheduler.get_next_process()
        if next_process is not None:
            self._dispatch(next_process)

        # Only reschedule while work remains, otherwise the FEL loop never terminates
        boost_interval = self.scheduler.get_boost_interval()
        if boost_interval is not None and (self.running_process is not None or self.fel):
            self.schedule_event(
                timestamp=self.current_time + boost_interval,
                event_type=EventType.PRIORITY_BOOST,
                process=None,
            )