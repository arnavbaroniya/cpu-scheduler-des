from src.engine import SimulationEngine
from src.models import Process
from src.schedulers.fcfs import FCFSScheduler
from src.schedulers.mlfq import MlfqScheduler
from src.schedulers.rr import RoundRobinScheduler
from src.schedulers.srtf import SRTFScheduler
from src.visualizer import Visualizer

SHOW_PLOTS = True  # Set to False to save PNGs without opening popup windows


def print_summary(completed: list[Process], engine: SimulationEngine) -> None:
    """Prints average latency metrics and CPU utilization for a completed run."""
    n = len(completed)
    if n == 0:
        return

    avg_wait = sum(p.waiting_time for p in completed) / n
    avg_tat = sum(p.turnaround_time for p in completed) / n
    avg_rt = sum(p.response_time for p in completed) / n
    ntats = [
        p.normalized_turnaround_time
        for p in completed
        if p.normalized_turnaround_time is not None
    ]
    avg_ntat = sum(ntats) / len(ntats) if ntats else 0.0

    # Use final completion time so trailing empty boost events don't skew utilization
    makespan = max(p.completion_time for p in completed)
    cpu_util = (engine.cpu_busy_time / makespan * 100.0) if makespan > 0 else 0.0

    print(
        f"Summary: Avg Wait={avg_wait:.2f} | Avg TAT={avg_tat:.2f} | "
        f"Avg RT={avg_rt:.2f} | Avg NTAT={avg_ntat:.2f} | "
        f"CPU Busy={engine.cpu_busy_time:.1f}/{makespan:.1f} ({cpu_util:.1f}%)\n"
    )


def run_demo() -> None:
    # 1. Round Robin (Quantum = 2.0)
    rr_procs = [
        Process(pid=1, arrival_time=0.0, burst_time=5.0),
        Process(pid=2, arrival_time=1.0, burst_time=3.0),
        Process(pid=3, arrival_time=2.0, burst_time=6.0),
    ]
    rr_engine = SimulationEngine(scheduler=RoundRobinScheduler(quantum=2.0))
    rr_engine.load_processes(rr_procs)
    rr_completed = rr_engine.run()

    # 2. SRTF (Mid-burst preemption)
    srtf_procs = [
        Process(pid=1, arrival_time=0.0, burst_time=8.0),
        Process(pid=2, arrival_time=2.0, burst_time=3.0),
        Process(pid=3, arrival_time=3.0, burst_time=1.0),
    ]
    srtf_engine = SimulationEngine(scheduler=SRTFScheduler())
    srtf_engine.load_processes(srtf_procs)
    srtf_completed = srtf_engine.run()

    # 3. FCFS (With idle gap)
    fcfs_procs = [
        Process(pid=1, arrival_time=0.0, burst_time=2.0),
        Process(pid=2, arrival_time=5.0, burst_time=3.0),
    ]
    fcfs_engine = SimulationEngine(scheduler=FCFSScheduler())
    fcfs_engine.load_processes(fcfs_procs)
    fcfs_completed = fcfs_engine.run()

    # 4. MLFQ (Demotion, higher-tier preemption & priority boost)
    mlfq_procs = [
        Process(pid=1, arrival_time=0.0, burst_time=12.0),
        Process(pid=2, arrival_time=10.5, burst_time=2.0),
        Process(pid=3, arrival_time=3.0, burst_time=1.5),
    ]
    mlfq_scheduler = MlfqScheduler(
        num_queues=3,
        time_quanta=[2.0, 4.0, 8.0],
        boost_interval=10.0,
    )
    mlfq_engine = SimulationEngine(scheduler=mlfq_scheduler)
    mlfq_engine.load_processes(mlfq_procs)
    mlfq_completed = mlfq_engine.run()

    # Print all terminal output first so plt.show() never holds back later logs
    print("=== ROUND ROBIN (q=2.0) ===")
    Visualizer.print_ascii_gantt(rr_completed)
    Visualizer.print_metrics_table(rr_completed)
    print_summary(rr_completed, rr_engine)

    print("=== SRTF (Shortest Remaining Time First) ===")
    Visualizer.print_ascii_gantt(srtf_completed)
    Visualizer.print_metrics_table(srtf_completed)
    print_summary(srtf_completed, srtf_engine)

    print("=== FCFS (with Idle Gap) ===")
    Visualizer.print_ascii_gantt(fcfs_completed)
    Visualizer.print_metrics_table(fcfs_completed)
    print_summary(fcfs_completed, fcfs_engine)

    print("=== MLFQ (q=[2, 4, 8], boost=10.0) ===")
    Visualizer.print_mlfq_ascii_gantt(
        mlfq_scheduler.slice_history,
        boost_times=mlfq_scheduler.boost_times,
    )
    Visualizer.print_metrics_table(mlfq_completed)
    print_summary(mlfq_completed, mlfq_engine)

    # Save and (optionally) display all Gantt charts
    Visualizer.plot_gantt_chart(
        rr_completed,
        title="Round Robin (q=2.0)",
        save_path="rr_gantt.png",
        show_plot=SHOW_PLOTS,
    )
    Visualizer.plot_gantt_chart(
        srtf_completed,
        title="SRTF (Shortest Remaining Time First)",
        save_path="srtf_gantt.png",
        show_plot=SHOW_PLOTS,
    )
    Visualizer.plot_gantt_chart(
        fcfs_completed,
        title="FCFS (with Idle Gap)",
        save_path="fcfs_gantt.png",
        show_plot=SHOW_PLOTS,
    )
    Visualizer.plot_mlfq_gantt_chart(
        mlfq_scheduler.slice_history,
        boost_times=mlfq_scheduler.boost_times,
        num_queues=mlfq_scheduler.num_queues,
        title="MLFQ (q=[2, 4, 8], boost=10.0)",
        save_path="mlfq_gantt.png",
        show_plot=SHOW_PLOTS,
    )


if __name__ == "__main__":
    run_demo()