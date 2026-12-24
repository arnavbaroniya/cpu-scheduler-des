from src.models import Process
from src.schedulers.fcfs import FCFSScheduler
from src.schedulers.rr import RoundRobinScheduler
from src.schedulers.srtf import SRTFScheduler
from src.schedulers.mlfq import MlfqScheduler
from src.engine import SimulationEngine
from src.visualizer import Visualizer


def run_demo():
    # 1. Round Robin (Quantum = 2.0)
    rr_procs = [
        Process(pid=1, arrival_time=0.0, burst_time=5.0),
        Process(pid=2, arrival_time=1.0, burst_time=3.0),
        Process(pid=3, arrival_time=2.0, burst_time=6.0),
    ]
    rr_engine = SimulationEngine(scheduler=RoundRobinScheduler(quantum=2.0))
    rr_engine.load_processes(rr_procs)
    rr_completed = rr_engine.run()

    print("=== ROUND ROBIN (Quantum = 2.0) ===")
    Visualizer.print_ascii_gantt(rr_completed)
    Visualizer.print_metrics_table(rr_completed)
    Visualizer.plot_gantt_chart(
        rr_completed,
        title="Round Robin (q=2.0)",
        save_path="rr_gantt.png",
    )

    # 2. SRTF (Shows mid-burst preemption)
    srtf_procs = [
        Process(pid=1, arrival_time=0.0, burst_time=8.0),
        Process(pid=2, arrival_time=2.0, burst_time=3.0),
        Process(pid=3, arrival_time=3.0, burst_time=1.0),
    ]
    srtf_engine = SimulationEngine(scheduler=SRTFScheduler())
    srtf_engine.load_processes(srtf_procs)
    srtf_completed = srtf_engine.run()

    print("=== SRTF ===")
    Visualizer.print_ascii_gantt(srtf_completed)
    Visualizer.print_metrics_table(srtf_completed)
    Visualizer.plot_gantt_chart(
        srtf_completed,
        title="SRTF (Shortest Remaining Time First)",
        save_path="srtf_gantt.png",
    )

    # 3. Idle Gap Check (FCFS)
    idle_procs = [
        Process(pid=1, arrival_time=0.0, burst_time=2.0),
        Process(pid=2, arrival_time=5.0, burst_time=3.0),
        Process(pid=3, arrival_time=6.0, burst_time=3.0)
    ]
    idle_engine = SimulationEngine(scheduler=FCFSScheduler())
    idle_engine.load_processes(idle_procs)
    idle_completed = idle_engine.run()

    print("=== IDLE GAP CHECK (FCFS) ===")
    Visualizer.print_ascii_gantt(idle_completed)
    Visualizer.print_metrics_table(idle_completed)
    Visualizer.plot_gantt_chart(
        idle_completed,
        title="FCFS (with Idle Gap)",
        save_path="fcfs_gantt.png",
    )

    # 4. MLFQ (Demotion, Higher-Tier Preemption & Priority Boost)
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

    print("\n=== MLFQ (q=[2, 4, 8], boost=10.0) ===")
    Visualizer.print_mlfq_ascii_gantt(
        mlfq_scheduler.slice_history,
        boost_times=mlfq_scheduler.boost_times,
    )
    Visualizer.print_metrics_table(mlfq_completed)
    Visualizer.plot_mlfq_gantt_chart(
        mlfq_scheduler.slice_history,
        boost_times=mlfq_scheduler.boost_times,
        num_queues=mlfq_scheduler.num_queues,
        title="MLFQ (q=[2, 4, 8], boost=10.0)",
        save_path="mlfq_gantt.png",
    )


if __name__ == "__main__":
    run_demo()