import pytest
from src.models import Process
from src.schedulers.srtf import SRTFScheduler
from src.engine import SimulationEngine


def test_srtf_preemption_and_resumption():
    """
    P1 arrives at 0.0 with burst 8.0.
    P2 arrives at 2.0 with burst 3.0.

    At t = 2.0:
      - P1 elapsed = 2.0, remaining = 6.0.
      - P2 burst = 3.0 (< 6.0) -> PREEMPTS P1.
    At t = 5.0:
      - P2 completes.
      - P1 resumes and completes at 11.0.
    """
    p1 = Process(pid=1, arrival_time=0.0, burst_time=8.0)
    p2 = Process(pid=2, arrival_time=2.0, burst_time=3.0)

    scheduler = SRTFScheduler()
    engine = SimulationEngine(scheduler=scheduler)
    engine.load_processes([p1, p2])
    completed = {p.pid: p for p in engine.run()}

    # Verify execution slices
    assert completed[1].execution_intervals == [(0.0, 2.0), (5.0, 6.0)]
    assert completed[2].execution_intervals == [(2.0, 3.0)]

    # Timestamps
    assert completed[2].start_time == 2.0
    assert completed[2].completion_time == 5.0
    assert completed[1].start_time == 0.0
    assert completed[1].completion_time == 11.0

    # Metrics
    assert completed[2].waiting_time == 0.0
    assert completed[1].waiting_time == 3.0
    assert completed[1].turnaround_time == 11.0
    assert completed[2].turnaround_time == 3.0


def test_srtf_no_preemption_when_incoming_is_longer_or_equal():
    """
    P1 arrives at 0.0 with burst 8.0.
    P2 arrives at 5.0 with burst 4.0.
    P3 arrives at 6.0 with burst 2.0.

    At t = 5.0:
      - P1 elapsed = 5.0, remaining = 3.0.
      - P2 burst = 4.0 (> 3.0) -> NO PREEMPTION. P2 queued.
    At t = 6.0:
      - P1 elapsed = 6.0, remaining = 2.0.
      - P3 burst = 2.0 (== 2.0) -> NO PREEMPTION (strict inequality check).
    At t = 8.0:
      - P1 finishes.
      - Ready queue contains P2 (rem=4.0) and P3 (rem=2.0).
      - P3 runs 8.0 -> 10.0.
      - P2 runs 10.0 -> 14.0.
    """
    p1 = Process(pid=1, arrival_time=0.0, burst_time=8.0)
    p2 = Process(pid=2, arrival_time=5.0, burst_time=4.0)
    p3 = Process(pid=3, arrival_time=6.0, burst_time=2.0)

    scheduler = SRTFScheduler()
    engine = SimulationEngine(scheduler=scheduler)
    engine.load_processes([p1, p2, p3])
    completed = {p.pid: p for p in engine.run()}

    assert completed[1].execution_intervals == [(0.0, 8.0)]
    assert completed[3].execution_intervals == [(8.0, 2.0)]
    assert completed[2].execution_intervals == [(10.0, 4.0)]

    assert completed[1].completion_time == 8.0
    assert completed[3].completion_time == 10.0
    assert completed[2].completion_time == 14.0


def test_srtf_cascade_preemption():
    """
    Tests nested preemptions:
    P1: Arr=0, Burst=10
    P2: Arr=2, Burst=5  (At t=2, P1 rem=8 > 5 -> P2 preempts P1)
    P3: Arr=3, Burst=1  (At t=3, P2 rem=4 > 1 -> P3 preempts P2)

    Timeline:
      [0.0 - 2.0]: P1 runs (rem: 8.0) -> Preempted by P2
      [2.0 - 3.0]: P2 runs (rem: 4.0) -> Preempted by P3
      [3.0 - 4.0]: P3 runs (rem: 0.0) -> Terminates
      [4.0 - 8.0]: P2 resumes (rem: 0.0) -> Terminates
      [8.0 - 16.0]: P1 resumes (rem: 0.0) -> Terminates
    """
    p1 = Process(pid=1, arrival_time=0.0, burst_time=10.0)
    p2 = Process(pid=2, arrival_time=2.0, burst_time=5.0)
    p3 = Process(pid=3, arrival_time=3.0, burst_time=1.0)

    scheduler = SRTFScheduler()
    engine = SimulationEngine(scheduler=scheduler)
    engine.load_processes([p1, p2, p3])
    completed = {p.pid: p for p in engine.run()}

    assert completed[3].execution_intervals == [(3.0, 1.0)]
    assert completed[2].execution_intervals == [(2.0, 1.0), (4.0, 4.0)]
    assert completed[1].execution_intervals == [(0.0, 2.0), (8.0, 8.0)]

    assert completed[3].completion_time == 4.0
    assert completed[2].completion_time == 8.0
    assert completed[1].completion_time == 16.0


def test_srtf_simultaneous_arrival_behaves_as_sjf():
    """
    Zero-delay arrivals: when all jobs arrive at t=0, SRTF must run them
    in strictly ascending order of burst duration without interruptions.
    """
    p1 = Process(pid=1, arrival_time=0.0, burst_time=6.0)
    p2 = Process(pid=2, arrival_time=0.0, burst_time=2.0)
    p3 = Process(pid=3, arrival_time=0.0, burst_time=4.0)

    scheduler = SRTFScheduler()
    engine = SimulationEngine(scheduler=scheduler)
    engine.load_processes([p1, p2, p3])
    completed_order = [p.pid for p in engine.run()]

    assert completed_order == [2, 3, 1]


def test_srtf_conservation_of_work():
    """
    Conservation Invariant:
    Sum of interval durations must equal burst time, remaining time must hit 0,
    and Turnaround Time must equal Waiting Time + Burst Time.
    """
    procs = [
        Process(pid=1, arrival_time=0.0, burst_time=7.5),
        Process(pid=2, arrival_time=1.0, burst_time=2.5),
        Process(pid=3, arrival_time=2.0, burst_time=1.2),
        Process(pid=4, arrival_time=8.0, burst_time=3.0),
    ]

    scheduler = SRTFScheduler()
    engine = SimulationEngine(scheduler=scheduler)
    engine.load_processes(procs)
    completed = engine.run()

    for p in completed:
        total_duration = sum(dur for _, dur in p.execution_intervals)
        assert total_duration == pytest.approx(p.burst_time)
        assert p.remaining_time == 0.0
        assert p.turnaround_time == pytest.approx(p.waiting_time + p.burst_time)

print("All test cases passed.")