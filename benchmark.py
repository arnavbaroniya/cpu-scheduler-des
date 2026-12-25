from copy import deepcopy
from dataclasses import dataclass
from src.engine import SimulationEngine
from src.models import Process
from src.schedulers.fcfs import FCFSScheduler
from src.schedulers.mlfq import MlfqScheduler
from src.schedulers.rr import RoundRobinScheduler
from src.schedulers.srtf import SRTFScheduler
from src.visualizer import Visualizer

###################################################################################
# feel free to change stuff here.

SELECTED_SCHEDULERS = ["fcfs", "rr", "srtf", "mlfq"]
SHOW_PROCESS_TABLES = False  # True prints a per-process table under each timeline

RR_QUANTUM = 2.0
MLFQ_QUANTA = [2.0, 4.0, 8.0]
MLFQ_BOOST_INTERVAL: float | None = 10.0

BASE_DATASET = [
    Process(pid=1, arr_time=0.0, burst=12.0),
    Process(pid=2, arr_time=2.0, burst=3.0),
    Process(pid=3, arr_time=4.0, burst=1.0),
    Process(pid=4, arr_time=11.0, burst=2.0),
]

###################################################################################

@dataclass
class RunMetrics:
    name: str
    avg_wait: float
    avg_tat: float
    avg_rt: float
    avg_ntat: float
    cpu_util: float
    throughput: float


def compute_metrics(name: str, completed: list[Process], engine: SimulationEngine) -> RunMetrics:
    n = len(completed)
    avg_wait = sum(p.wait_time for p in completed) / n
    avg_tat = sum(p.tat for p in completed) / n
    avg_rt = sum(p.rt for p in completed) / n
    ntats = [p.ntat for p in completed if p.ntat is not None]
    avg_ntat = sum(ntats) / len(ntats) if ntats else 0.0

    # using final job completion here
    makespan = max(p.finishTime for p in completed)
    cpu_util = (engine.busy_time / makespan * 100.0) if makespan > 0 else 0.0
    throughput = n / makespan if makespan > 0 else 0.0
    return RunMetrics(name, avg_wait, avg_tat, avg_rt, avg_ntat, cpu_util, throughput)


def print_comparison_table(rows: list[RunMetrics]) -> None:
    header = f"{'Scheduler':<24} | {'Avg Wait':>8} | {'Avg TAT':>8} | {'Avg RT':>7} | {'Avg NTAT':>8} | {'CPU Util':>8} | {'Throughput':>10}"
    sep = "-" * len(header)
    print("\n" + sep)
    print(header)
    print(sep)
    for m in rows:
        print(f"{m.name:<24} | {m.avg_wait:>8.2f} | {m.avg_tat:>8.2f} | {m.avg_rt:>7.2f} | {m.avg_ntat:>8.2f} | {m.cpu_util:>7.1f}% | {m.throughput:>10.2f}")
    print(sep + "\n")


def build_schedulers():
    q_str = ",".join(f"{q:g}" for q in MLFQ_QUANTA)
    b_str = f"{MLFQ_BOOST_INTERVAL:g}" if MLFQ_BOOST_INTERVAL is not None else "None"
    return {
        "fcfs": ("FCFS", lambda: FCFSScheduler()),
        "rr": (f"RR (q={RR_QUANTUM:g})", lambda: RoundRobinScheduler(quantum=RR_QUANTUM)),
        "srtf": ("SRTF", lambda: SRTFScheduler()),
        "mlfq": (
            f"MLFQ (q=[{q_str}], b={b_str})",
            lambda: MlfqScheduler(levels=len(MLFQ_QUANTA), quanta=list(MLFQ_QUANTA), boost_every=MLFQ_BOOST_INTERVAL),
        ),
    }


def run_benchmark(selected=SELECTED_SCHEDULERS, dataset=BASE_DATASET, show_tables=SHOW_PROCESS_TABLES) -> None:
    configs = build_schedulers()
    rows = []
    results = []

    for key in selected:
        name, make_sched = configs[key.lower()]
        sched = make_sched()
        engine = SimulationEngine(sched)
        engine.load_processes(deepcopy(dataset))
        completed = engine.run()

        rows.append(compute_metrics(name, completed, engine))
        results.append((name, sched, completed))

    print_comparison_table(rows)

    for name, sched, completed in results:
        print(f"=== {name} ===")
        if isinstance(sched, MlfqScheduler):
            Visualizer.mlfqASCII(sched.slice_history, boosts=sched.boosts)
        else:
            Visualizer.ASCII(completed)

        if show_tables:
            Visualizer.metrics(completed)
        print()


if __name__ == "__main__":
    run_benchmark()