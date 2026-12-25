import heapq
from typing import Optional
from src.models import Event, EventType, Process, ProcessState
from src.schedulers.base import BaseScheduler


class SimulationEngine:
    def __init__(self, scheduler: BaseScheduler) -> None:
        self.scheduler: BaseScheduler = scheduler
        self.currTime: float = 0.0
        self.fel: list[Event] = []  # future event list
        self._ecounter: int = 0

        self.curr: Optional[Process] = None
        self.done: list[Process] = []
        self.busy_time: float = 0.0

    def _next_event_id(self) -> int:
        self._ecounter += 1
        return self._ecounter

    def schedule_event(self, time: float, event_type: EventType, process: Optional[Process] = None) -> None:
        gen = process.gen if process else 0
        event = Event(time=time, event_id=self._next_event_id(), event_type=event_type, process=process, gen=gen)
        heapq.heappush(self.fel, event)

    def load_processes(self, processes: list[Process]) -> None:
        for p in processes:
            self.schedule_event(time=p.arr_time, event_type=EventType.ARRIVAL, process=p)

        # schedule the first priority boost if the scheduler uses one
        boost_every = self.scheduler.get_boost_every()
        if boost_every is not None and boost_every > 0:
            start = min((p.arr_time for p in processes), default=0.0)
            self.schedule_event(time=start + boost_every, event_type=EventType.PRIORITY_BOOST, process=None)

    def run(self) -> list[Process]:
        while self.fel:
            event = heapq.heappop(self.fel)
            self.currTime = event.time

            # skip stale events invalidated by a preemption or boost
            if event.process and event.gen != event.process.gen:
                continue

            match event.event_type:
                case EventType.ARRIVAL:
                    self._on_arrival(event.process)
                case EventType.BURST_END:
                    self._on_finish(event.process)
                case EventType.QUANTUM_EXPIRED:
                    self._on_quantum(event.process)
                case EventType.PRIORITY_BOOST:
                    self._on_boost()
                case _:
                    pass

        return self.done

    def _on_arrival(self, process: Process) -> None:
        process.state = ProcessState.READY

        if self.curr is None:
            self._dispatch(process)
        elif self.scheduler.should_preempt(self.curr, process, self.currTime):
            self._preempt_curr()
            self._dispatch(process)
        else:
            self.scheduler.add_process(process)

    def _on_finish(self, process: Process) -> None:
        dt = self.currTime - process.last_run
        process.slices.append((process.last_run, dt))
        self.busy_time += dt
        self.scheduler.on_slice_end(process, process.last_run, dt)

        process.rem_time = 0.0
        process.finishTime = self.currTime
        process.state = ProcessState.TERMINATED
        self.done.append(process)
        self.scheduler.on_process_complete(process)
        self.curr = None

        nxt = self.scheduler.get_next_process()
        if nxt is not None:
            self._dispatch(nxt)

    def _on_quantum(self, process: Process) -> None:
        dt = self.currTime - process.last_run
        process.slices.append((process.last_run, dt))
        self.busy_time += dt
        self.scheduler.on_slice_end(process, process.last_run, dt)

        process.rem_time -= dt
        process.state = ProcessState.READY
        process.gen += 1

        self.scheduler.on_process_run(process, dt, expired=True)
        self.scheduler.add_process(process)
        self.curr = None

        nxt = self.scheduler.get_next_process()
        if nxt is not None:
            self._dispatch(nxt)

    def _preempt_curr(self) -> None:
        curr = self.curr
        dt = self.currTime - curr.last_run
        curr.slices.append((curr.last_run, dt))
        self.busy_time += dt
        self.scheduler.on_slice_end(curr, curr.last_run, dt)

        curr.rem_time -= dt
        curr.state = ProcessState.READY
        curr.gen += 1

        self.scheduler.on_process_run(curr, dt, expired=False)
        self.scheduler.add_process(curr)
        self.curr = None

    def _dispatch(self, process: Process) -> None:
        self.curr = process
        process.state = ProcessState.RUNNING
        process.last_run = self.currTime

        if process.start_time is None:
            process.start_time = self.currTime

        # run to completion if there's no slice limit or it fits inside the slice
        q = self.scheduler.get_time_slice(process)
        if q is None or q >= process.rem_time:
            self.schedule_event(time=self.currTime + process.rem_time, event_type=EventType.BURST_END, process=process)
        else:
            self.schedule_event(time=self.currTime + q, event_type=EventType.QUANTUM_EXPIRED, process=process)

    def _on_boost(self) -> None:
        if self.curr is not None:
            curr = self.curr
            dt = self.currTime - curr.last_run
            if dt > 1e-9:
                curr.slices.append((curr.last_run, dt))
                self.busy_time += dt
                self.scheduler.on_slice_end(curr, curr.last_run, dt)
                curr.rem_time -= dt
            curr.gen += 1
            self.curr = None

            if curr.rem_time <= 1e-9:
                curr.rem_time = 0.0
                curr.finishTime = self.currTime
                curr.state = ProcessState.TERMINATED
                self.done.append(curr)
                self.scheduler.on_process_complete(curr)
            else:
                curr.state = ProcessState.READY
                self.scheduler.add_process(curr)

        self.scheduler.boost_all(self.currTime)

        nxt = self.scheduler.get_next_process()
        if nxt is not None:
            self._dispatch(nxt)

        # only keep scheduling boosts while work remains, otherwise the loop runs forever
        boost_every = self.scheduler.get_boost_every()
        if boost_every is not None and (self.curr is not None or self.fel):
            self.schedule_event(time=self.currTime + boost_every, event_type=EventType.PRIORITY_BOOST, process=None)