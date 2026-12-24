from src.models import Process
from src.schedulers.fcfs import FCFSScheduler
from src.engine import SimulationEngine

# Workload: P1 arrives at 0 (burst 5), P2 arrives at 2 (burst 3)
p1 = Process(pid=1, arrival_time=0.0, burst_time=5.0)
p2 = Process(pid=2, arrival_time=2.0, burst_time=3.0)

scheduler = FCFSScheduler()
engine = SimulationEngine(scheduler=scheduler)
engine.load_processes([p1, p2])

completed = engine.run()

for p in completed:
    print(
        f"PID: {p.pid} | "
        f"Start: {p.start_time} | "
        f"Completion: {p.completion_time} | "
        f"Wait: {p.waiting_time} | "
        f"TAT: {p.turnaround_time} | "
        f"Intervals: {p.execution_intervals}"
    )