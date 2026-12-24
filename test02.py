from src.models import Process
from src.schedulers.fcfs import FCFSScheduler
from src.engine import SimulationEngine

def test_fcfs_idle_and_simultaneous():
    # P1 runs 0 -> 4
    # CPU is IDLE from 4 -> 10
    # P2 and P3 arrive simultaneously at 10
    p1 = Process(pid=1, arrival_time=0.0, burst_time=4.0)
    p2 = Process(pid=2, arrival_time=10.0, burst_time=3.0)
    p3 = Process(pid=3, arrival_time=10.0, burst_time=2.0)

    scheduler = FCFSScheduler()
    engine = SimulationEngine(scheduler=scheduler)
    engine.load_processes([p1, p2, p3])

    completed = engine.run()

    # Sort results by PID for verification
    results = {p.pid: p for p in completed}

    # Assert P1 metrics
    assert results[1].completion_time == 4.0
    assert results[1].waiting_time == 0.0


    # Assert Idle recovery and P2 metrics
    assert results[2].start_time == 10.0
    assert results[2].completion_time == 13.0
    assert results[2].waiting_time == 0.0


    # Assert P3 waited behind P2
    assert results[3].start_time == 13.0
    assert results[3].completion_time == 15.0
    assert results[3].waiting_time == 3.0

    # Assert engine-level stats
    assert engine.current_time == 15.0
    assert engine.cpu_busy_time == 9.0  # 4 + 3 + 2

    print("All FCFS edge-case assertions passed successfully!")

if __name__ == "__main__":
    test_fcfs_idle_and_simultaneous()