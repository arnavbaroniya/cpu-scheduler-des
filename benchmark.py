from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional
from src.engine import SimulationEngine
from src.models import Process
from src.schedulers.base import BaseScheduler
from src.schedulers.fcfs import FCFSScheduler
from src.schedulers.mlfq import MlfqScheduler
from src.schedulers.rr import RoundRobinScheduler
from src.schedulers.srtf import SRTFScheduler
from src.visualizer import Visualizer

# --- Config (edit these directly in code) ---
PLOT_MODE = "both"  # "combined", "individual", "both", or "none"
SELECTED_SCHEDULERS = ["fcfs", "rr", "srtf", "mlfq"]  # remove any to skip
SHOW_PLOTS = True   # True opens popup windows; False saves PNGs silently
SAVE_DIR = "."      # output folder for PNGs (e.g. "charts")

RR_QUANTUM = 2.0
MLFQ_QUANTA = [2.0, 4.0, 8.0]
MLFQ_BOOST_INTERVAL: Optional[float] = 10.0

BASE_DATASET = [
    Process(pid=1, arr_time=0.0, burst=12.0),
    Process(pid=2, arr_time=2.0, burst=3.0),
    Process(pid=3, arr_time=4.0, burst=1.0),
    Process(pid=4, arr_time=11.0, burst=2.0),
]
# --------------------------------------------

VALID_MODES = ("combined", "individual", "both", "none")


@dataclass
class SimulationMetrics:
    scheduler_name: str
    avg_wait_time: float
    avg_tat: float
    avg_rt: float
    avg_ntat: float
    cpu_utilization: float
    throughput: float
    makespan: float


def compute_metrics(
    name: str, completed: list[Process], engine: SimulationEngine
) -> SimulationMetrics:
    n = len(completed)
    if n == 0:
        raise ValueError(f"No completed processes for scheduler {name!r}.")

    avg_wait = sum(p.wait_time for p in completed) / n
    avg_tat = sum(p.tat for p in completed) / n
    avg_rt = sum(p.rt for p in completed) / n
    ntats = [p.ntat for p in completed if p.ntat is not None]
    avg_ntat = sum(ntats) / len(ntats) if ntats else 0.0

    # Use final completion time so trailing empty boost events do not skew stats
    makespan = max(p.finishTime for p in completed)
    cpu_util = (engine.busy_time / makespan * 100.0) if makespan > 0 else 0.0
    throughput = n / makespan if makespan > 0 else 0.0

    return SimulationMetrics(
        scheduler_name=name,
        avg_wait_time=avg_wait,
        avg_tat=avg_tat,
        avg_rt=avg_rt,
        avg_ntat=avg_ntat,
        cpu_utilization=cpu_util,
        throughput=throughput,
        makespan=makespan,
    )


def print_comparison_table(metrics_list: list[SimulationMetrics]) -> None:
    header = (
        f"{'Scheduler':<24} | {'Avg Wait':>8} | {'Avg TAT':>8} | "
        f"{'Avg RT':>7} | {'Avg NTAT':>8} | {'CPU Util':>8} | {'Throughput':>10}"
    )
    divider = "-" * len(header)
    print("\n" + divider)
    print("SCHEDULER BENCHMARK COMPARISON (SHARED DATASET)")
    print(divider)
    print(header)
    print(divider)
    for m in metrics_list:
        print(
            f"{m.scheduler_name:<24} | "
            f"{m.avg_wait_time:>8.2f} | "
            f"{m.avg_tat:>8.2f} | "
            f"{m.avg_rt:>7.2f} | "
            f"{m.avg_ntat:>8.2f} | "
            f"{m.cpu_utilization:>7.1f}% | "
            f"{m.throughput:>10.2f}"
        )
    print(divider + "\n")


def _build_configs() -> dict[str, tuple[str, Callable[[], BaseScheduler]]]:
    quanta_str = ",".join(f"{q:g}" for q in MLFQ_QUANTA)
    boost_str = f"{MLFQ_BOOST_INTERVAL:g}" if MLFQ_BOOST_INTERVAL is not None else "None"
    return {
        "fcfs": ("FCFS", lambda: FCFSScheduler()),
        "rr": (f"RR (q={RR_QUANTUM:g})", lambda: RoundRobinScheduler(quantum=RR_QUANTUM)),
        "srtf": ("SRTF", lambda: SRTFScheduler()),
        "mlfq": (
            f"MLFQ (q=[{quanta_str}], b={boost_str})",
            lambda: MlfqScheduler(
                levels=len(MLFQ_QUANTA),
                quanta=list(MLFQ_QUANTA),
                boost_every=MLFQ_BOOST_INTERVAL,
            ),
        ),
    }


def _plot_individual(
    slug: str,
    name: str,
    scheduler: BaseScheduler,
    completed: list[Process],
    out_dir: Path,
    show_plot: bool,
) -> None:
    save_path = str(out_dir / f"{slug}_gantt.png")
    title = f"{name} - Shared Dataset"

    if isinstance(scheduler, MlfqScheduler):
        Visualizer.plot_mlfq_gantt_chart(
            scheduler.slice_history,
            boosts=scheduler.boosts,
            levels=scheduler.levels,
            title=title,
            save_path=save_path,
            show_plot=show_plot,
        )
    else:
        Visualizer.plot_gantt_chart(
            completed,
            title=title,
            save_path=save_path,
            show_plot=show_plot,
        )


def run_benchmark(
    plot_mode: str = PLOT_MODE,
    selected: Optional[list[str]] = None,
    show_plot: bool = SHOW_PLOTS,
    save_dir: str = SAVE_DIR,
    dataset: Optional[list[Process]] = None,
) -> None:
    if plot_mode not in VALID_MODES:
        raise ValueError(f"PLOT_MODE must be one of {VALID_MODES}, got {plot_mode!r}.")

    target_dataset = BASE_DATASET if dataset is None else dataset
    if not target_dataset:
        raise ValueError("BASE_DATASET cannot be empty.")

    configs = _build_configs()
    target_selected = SELECTED_SCHEDULERS if selected is None else selected
    slugs = [s.lower() for s in target_selected]
    if not slugs:
        raise ValueError("SELECTED_SCHEDULERS cannot be empty.")
    unknown = [s for s in slugs if s not in configs]
    if unknown:
        raise ValueError(
            f"Unknown scheduler(s): {unknown}. Choose from {list(configs.keys())}."
        )

    metrics_list: list[SimulationMetrics] = []
    results: list[tuple[str, str, BaseScheduler, list[Process]]] = []
    chart_runs: list[
        tuple[
            str,
            list[Process],
            Optional[list[tuple[int, float, float, int]]],
            Optional[list[float]],
        ]
    ] = []

    for slug in slugs:
        name, factory = configs[slug]
        scheduler = factory()
        engine = SimulationEngine(scheduler=scheduler)
        engine.load_processes(deepcopy(target_dataset))
        completed = engine.run()

        metrics_list.append(compute_metrics(name, completed, engine))
        results.append((slug, name, scheduler, completed))

        slice_history = (
            scheduler.slice_history if isinstance(scheduler, MlfqScheduler) else None
        )
        boosts = scheduler.boosts if isinstance(scheduler, MlfqScheduler) else None
        short_label = name.split(" (")[0] if name.startswith("MLFQ") else name
        chart_runs.append((short_label, completed, slice_history, boosts))

    # Print all terminal output first so plt.show() never blocks later logs
    print_comparison_table(metrics_list)

    if plot_mode in ("individual", "both"):
        for _, name, scheduler, completed in results:
            print(f"=== {name} ===")
            if isinstance(scheduler, MlfqScheduler):
                Visualizer.print_mlfq_ascii_gantt(
                    scheduler.slice_history,
                    boosts=scheduler.boosts,
                )
            else:
                Visualizer.print_ascii_gantt(completed)
            print()

    out_dir = Path(save_dir)
    if plot_mode != "none":
        out_dir.mkdir(parents=True, exist_ok=True)

    if plot_mode in ("combined", "both"):
        if len(target_dataset) <= 6:
            summary = ", ".join(
                f"P{p.pid}:{p.arr_time:g}/{p.burst:g}" for p in target_dataset
            )
            comparison_title = f"CPU Scheduling Comparison ({summary})"
        else:
            comparison_title = "CPU Scheduling Comparison (Shared Dataset)"

        Visualizer.plot_comparison_gantt(
            chart_runs,
            title=comparison_title,
            save_path=str(out_dir / "comparison_gantt.png"),
            show_plot=show_plot,
        )

    if plot_mode in ("individual", "both"):
        for slug, name, scheduler, completed in results:
            _plot_individual(slug, name, scheduler, completed, out_dir, show_plot)


if __name__ == "__main__":
    run_benchmark()