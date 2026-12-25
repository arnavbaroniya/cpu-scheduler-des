import pytest
from src.models import Process
from src.schedulers.rr import RoundRobinScheduler
from src.engine import SimulationEngine


def test_rr_invalid_quantum():
    """Verify that quantum must be strictly positive."""
    with pytest.raises(ValueError):
        RoundRobinScheduler(quantum=0.0)
    with pytest.raises(ValueError):
        RoundRobinScheduler(quantum=-1.5)


def test_rr_single_process_multiple_quanta():
    """
    Edge Case: Single process needing multiple quanta.
    Should run back-to-back without artificial delays or corrupted intervals.
    """
    # P1: Burst = 5.0, Quantum = 2.0 -> Runs 0-2, 2-4, 4-5
    p1 = Process(pid=1, arrival_time=0.0, burst_time=5.0)

    scheduler = RoundRobinScheduler(quantum=2.0)
    engine = SimulationEngine(scheduler=scheduler)
    engine.load_processes([p1])
    completed = engine.run()

    p = completed[0]
    assert p.completion_time == 5.0
    assert p.turnaround_time == 5.0
    assert p.waiting_time == 0.0
    assert p.response_time == 0.0
    assert p.execution_intervals == [(0.0, 2.0), (2.0, 2.0), (4.0, 1.0)]


def test_rr_standard_interleaving():
    """
    Standard textbook interleaved execution trace.
    P1: Arr=0, Burst=5 | P2: Arr=0, Burst=3 | Quantum=2.0
    Timeline:
      [0.0 - 2.0]: P1 runs (remaining: 3.0)
      [2.0 - 4.0]: P2 runs (remaining: 1.0)
      [4.0 - 6.0]: P1 runs (remaining: 1.0)
      [6.0 - 7.0]: P2 finishes (remaining: 0.0)
      [7.0 - 8.0]: P1 finishes (remaining: 0.0)
    """
    p1 = Process(pid=1, arrival_time=0.0, burst_time=5.0)
    p2 = Process(pid=2, arrival_time=0.0, burst_time=3.0)

    scheduler = RoundRobinScheduler(quantum=2.0)
    engine = SimulationEngine(scheduler=scheduler)
    engine.load_processes([p1, p2])
    completed = {p.pid: p for p in engine.run()}

    # Intervals check
    assert completed[1].execution_intervals == [(0.0, 2.0), (4.0, 2.0), (7.0, 1.0)]
    assert completed[2].execution_intervals == [(2.0, 2.0), (6.0, 1.0)]

    # Metrics check
    assert completed[1].completion_time == 8.0
    assert completed[1].turnaround_time == 8.0
    assert completed[1].waiting_time == 3.0
    assert completed[1].response_time == 0.0

    assert completed[2].completion_time == 7.0
    assert completed[2].turnaround_time == 7.0
    assert completed[2].waiting_time == 4.0
    assert completed[2].response_time == 2.0


def test_rr_quantum_greater_than_burst():
    """
    When quantum >= max(burst_time), RR must behave identically to FCFS.
    """
    p1 = Process(pid=1, arrival_time=0.0, burst_time=3.0)
    p2 = Process(pid=2, arrival_time=1.0, burst_time=2.0)

    scheduler = RoundRobinScheduler(quantum=10.0)
    engine = SimulationEngine(scheduler=scheduler)
    engine.load_processes([p1, p2])
    completed = {p.pid: p for p in engine.run()}

    assert completed[1].execution_intervals == [(0.0, 3.0)]
    assert completed[2].execution_intervals == [(3.0, 2.0)]
    assert completed[1].completion_time == 3.0
    assert completed[2].completion_time == 5.0
    assert completed[2].waiting_time == 2.0  # Arrived at 1.0, ran at 3.0


def test_rr_staggered_arrivals_and_idle_recovery():
    """
    Tests:
    1. A new process arriving while current process is mid-quantum.
    2. Complete CPU idle state between execution blocks.
    Timeline:
      [0.0 - 2.0]: P1 runs (P2 arrives at 1.0 -> enqueued behind P1)
      [2.0 - 3.0]: P1 completes (Burst=3.0). P2 dispatched.
      [3.0 - 5.0]: P2 runs (Burst=2.0, completes at 5.0).
      [5.0 - 10.0]: CPU IDLE.
      [10.0 - 11.5]: P3 runs (Arr=10.0, Burst=1.5).
    """
    p1 = Process(pid=1, arrival_time=0.0, burst_time=3.0)
    p2 = Process(pid=2, arrival_time=1.0, burst_time=2.0)
    p3 = Process(pid=3, arrival_time=10.0, burst_time=1.5)

    scheduler = RoundRobinScheduler(quantum=2.0)
    engine = SimulationEngine(scheduler=scheduler)
    engine.load_processes([p1, p2, p3])
    completed = {p.pid: p for p in engine.run()}

    # P1: runs 0-2 (expired), P2 was queued at 1.0. At t=2, P1 re-queues behind P2.
    # Wait, let's trace carefully:
    # At t=0: P1 dispatches, scheduled QUANTUM_EXPIRED at t=2.0.
    # At t=1: P2 ARRIVAL. CPU is busy, so P2 is appended to ready queue.
    # At t=2: P1 expires, re-appended to queue behind P2. Ready queue: [P2, P1].
    # At t=2: P2 dispatches. Remaining=2.0. Finishes at t=4.0.
    # At t=4: P1 dispatches. Remaining=1.0. Finishes at t=5.0.
    # At t=5 to 10: CPU IDLE.
    # At t=10: P3 arrives and finishes at 11.5.

    assert completed[1].execution_intervals == [(0.0, 2.0), (4.0, 1.0)]
    assert completed[2].execution_intervals == [(2.0, 2.0)]
    assert completed[3].execution_intervals == [(10.0, 1.5)]

    assert completed[2].start_time == 2.0
    assert completed[2].completion_time == 4.0
    assert completed[1].completion_time == 5.0
    assert completed[3].completion_time == 11.5

    assert engine.cpu_busy_time == 6.5  # 3.0 + 2.0 + 1.5


def test_rr_conservation_of_work():
    """
    Mathematical Invariant: Sum of execution interval durations 
    must equal initial burst time for every process.
    """
    procs = [
        Process(pid=1, arrival_time=0.0, burst_time=7.5),
        Process(pid=2, arrival_time=1.5, burst_time=4.2),
        Process(pid=3, arrival_time=3.0, burst_time=6.1),
    ]

    scheduler = RoundRobinScheduler(quantum=1.5)
    engine = SimulationEngine(scheduler=scheduler)
    engine.load_processes(procs)
    completed = engine.run()

    for p in completed:
        total_executed = sum(duration for _, duration in p.execution_intervals)
        assert pytest.approx(total_executed) == p.burst_time
        assert p.remaining_time == 0.0
        assert p.state.name == "TERMINATED"
        # Turnaround = Wait + Burst (no I/O in this test)
        assert pytest.approx(p.turnaround_time) == p.waiting_time + p.burst_time


if __name__ == "__main__":
    test_rr_invalid_quantum()
    test_rr_single_process_multiple_quanta()
    test_rr_standard_interleaving()
    test_rr_quantum_greater_than_burst()
    test_rr_staggered_arrivals_and_idle_recovery()
    test_rr_conservation_of_work()
    print("All Round Robin testbench scenarios passed successfully!")