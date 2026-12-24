from typing import Optional
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import matplotlib.pyplot as plt
from src.models import Process


class Visualizer:
    """Console tables, ASCII timelines, and Matplotlib Gantt charts."""

    @staticmethod
    def _create_subplots(
        nrows: int,
        figsize: tuple[float, float],
        sharex: bool = False,
        layout: Optional[str] = None,
        show_plot: bool = True,
    ):
        if show_plot:
            plt.close("all")
            kwargs: dict = {"sharex": sharex, "figsize": figsize}
            if layout is not None:
                kwargs["layout"] = layout
            return plt.subplots(nrows, 1, **kwargs)

        fig = (
            Figure(figsize=figsize, layout=layout)
            if layout is not None
            else Figure(figsize=figsize)
        )
        FigureCanvasAgg(fig)
        axes = fig.subplots(nrows, 1, sharex=sharex)
        return fig, axes

    @staticmethod
    def _finalize_figure(
        fig: Figure,
        save_path: Optional[str],
        show_plot: bool,
        label: str,
    ) -> None:
        try:
            if save_path:
                fig.savefig(save_path, dpi=300, bbox_inches="tight")
                print(f"{label} saved to: {save_path}")
            if show_plot:
                plt.show()
        finally:
            if show_plot:
                plt.close(fig)

    @staticmethod
    def print_ascii_gantt(processes: list[Process]) -> None:
        """Renders a chronological ASCII Gantt chart directly to the console."""
        all_slices: list[tuple[float, float, int]] = []
        for p in processes:
            for start, dur in p.execution_intervals:
                all_slices.append((start, start + dur, p.pid))

        all_slices.sort(key=lambda s: s[0])
        if not all_slices:
            print("No execution intervals to display.")
            return

        bar = "|"
        timeline = f"{all_slices[0][0]:.1f}"
        prev_end = all_slices[0][0]

        for i, (start, end, pid) in enumerate(all_slices):
            if i > 0 and start > prev_end + 1e-9:
                bar += " [IDLE] |"
                pad = max(1, (len(bar) - 1) - len(timeline))
                timeline += " " * pad + f"{start:.1f}"

            label = f" P{pid} "
            bar += f"{label}|"
            pad = max(1, (len(bar) - 1) - len(timeline))
            timeline += " " * pad + f"{end:.1f}"
            prev_end = max(prev_end, end)

        print("Timeline (ASCII):")
        print(bar)
        print(timeline)

    @staticmethod
    def print_metrics_table(processes: list[Process]) -> None:
        """Prints a formatted per-process metrics table sorted by PID."""
        sorted_procs = sorted(processes, key=lambda p: p.pid)
        divider = "-" * 80
        print("\n" + divider)
        print("SIMULATION EXECUTION METRICS")
        print(divider)
        print(
            f"{'PID':<5} | {'Arrival':<8} | {'Burst':<6} | {'Start':<6} | "
            f"{'Finish':<7} | {'Wait':<6} | {'TAT':<6} | {'RT':<6} | {'NTAT':<6}"
        )
        print(divider)

        for p in sorted_procs:
            start = f"{p.start_time:.1f}" if p.start_time is not None else "N/A"
            finish = f"{p.completion_time:.1f}" if p.completion_time is not None else "N/A"
            wait = f"{p.waiting_time:.1f}" if p.waiting_time is not None else "N/A"
            tat = f"{p.turnaround_time:.1f}" if p.turnaround_time is not None else "N/A"
            rt = f"{p.response_time:.1f}" if p.response_time is not None else "N/A"
            ntat = (
                f"{p.normalized_turnaround_time:.2f}"
                if p.normalized_turnaround_time is not None
                else "N/A"
            )
            print(
                f"{p.pid:<5} | {p.arrival_time:<8.1f} | {p.burst_time:<6.1f} | "
                f"{start:<6} | {finish:<7} | {wait:<6} | {tat:<6} | {rt:<6} | {ntat:<6}"
            )
        print(divider + "\n")

    @classmethod
    def plot_gantt_chart(
        cls,
        processes: list[Process],
        title: str = "CPU Scheduling Timeline",
        save_path: Optional[str] = None,
        show_plot: bool = True,
    ) -> None:
        """Renders an individual PID-colored Gantt chart with shaded idle gaps."""
        all_intervals = sorted(
            (start, start + dur)
            for p in processes
            for start, dur in p.execution_intervals
        )
        if not all_intervals:
            print("Visualizer: No execution intervals to plot.")
            return

        sorted_procs = sorted(processes, key=lambda p: p.pid, reverse=True)
        palette = ["#2563EB", "#B45309", "#047857", "#DC2626", "#7C3AED", "#0F766E"]
        y_ticks = [idx * 10 + 4 for idx in range(len(sorted_procs))]
        y_labels = [f"P{p.pid}" for p in sorted_procs]
        max_time = max(end for _, end in all_intervals)

        fig, ax = cls._create_subplots(
            1,
            figsize=(10, max(4.2, len(sorted_procs) * 1.0 + 1.2)),
            show_plot=show_plot,
        )

        # Shade CPU idle gaps
        prev_end = 0.0
        has_idle = False
        for start, end in all_intervals:
            if start > prev_end + 1e-9:
                has_idle = True
                ax.axvspan(prev_end, start, color="lightgray", alpha=0.35, hatch="//", zorder=0)
                ax.text(
                    (prev_end + start) / 2,
                    len(sorted_procs) * 10 - 1,
                    "IDLE",
                    ha="center",
                    va="bottom",
                    color="dimgray",
                    fontsize=8,
                    fontweight="bold",
                )
            prev_end = max(prev_end, end)

        for idx, p in enumerate(sorted_procs):
            y_pos = idx * 10
            color = palette[p.pid % len(palette)]

            for start, dur in p.execution_intervals:
                ax.broken_barh(
                    [(start, dur)],
                    (y_pos, 8),
                    facecolors=color,
                    edgecolor="black",
                    linewidth=1.2,
                    alpha=0.92,
                    zorder=2,
                )
                if max_time > 0 and (dur / max_time) >= 0.045:
                    ax.text(
                        start + dur / 2,
                        y_pos + 4,
                        f"{dur:.1f}",
                        ha="center",
                        va="center",
                        color="white",
                        fontweight="bold",
                        fontsize=8,
                        zorder=3,
                    )

        top_pad = 6 if has_idle else 4
        ax.set_ylim(-4, len(sorted_procs) * 10 + top_pad)
        ax.set_xlim(0, max_time + 0.6)
        ax.set_xlabel("Virtual Simulation Time", fontsize=11, fontweight="bold")
        ax.set_ylabel("Process", fontsize=11, fontweight="bold")
        ax.set_yticks(y_ticks)
        ax.set_yticklabels(y_labels, fontsize=10, fontweight="bold")
        ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
        ax.grid(axis="x", linestyle="--", alpha=0.5)

        fig.tight_layout()
        cls._finalize_figure(fig, save_path, show_plot, "Gantt chart")

    @staticmethod
    def print_mlfq_ascii_gantt(
        slice_history: list[tuple[int, float, float, int]],
        boost_times: Optional[list[float]] = None,
    ) -> None:
        """Prints a chronological ASCII Gantt chart annotated with MLFQ queue tiers."""
        ordered = sorted(
            ((start, start + dur, pid, tier) for pid, start, dur, tier in slice_history),
            key=lambda s: s[0],
        )
        if not ordered:
            print("No MLFQ execution slices to display.")
            return

        bar = "|"
        timeline = f"{ordered[0][0]:.1f}"
        prev_end = ordered[0][0]

        for i, (start, end, pid, tier) in enumerate(ordered):
            if i > 0 and start > prev_end + 1e-9:
                bar += " [IDLE] |"
                pad = max(1, (len(bar) - 1) - len(timeline))
                timeline += " " * pad + f"{start:.1f}"

            label = f" P{pid}(Q{tier}) "
            bar += f"{label}|"
            pad = max(1, (len(bar) - 1) - len(timeline))
            timeline += " " * pad + f"{end:.1f}"
            prev_end = max(prev_end, end)

        print("Timeline (MLFQ ASCII):")
        print(bar)
        print(timeline)
        if boost_times:
            formatted = ", ".join(f"t={bt:.1f}" for bt in boost_times)
            print(f"Priority boosts at: {formatted}")

    @classmethod
    def plot_mlfq_gantt_chart(
        cls,
        slice_history: list[tuple[int, float, float, int]],
        boost_times: Optional[list[float]] = None,
        num_queues: Optional[int] = None,
        title: str = "MLFQ CPU Scheduling Timeline",
        save_path: Optional[str] = None,
        show_plot: bool = True,
    ) -> None:
        """Renders a tier-colored MLFQ Gantt chart with priority-boost markers."""
        if not slice_history:
            print("Visualizer: MLFQ slice history is empty.")
            return

        ordered = sorted(slice_history, key=lambda s: s[1])
        pids = sorted({pid for pid, _, _, _ in ordered}, reverse=True)
        pid_to_y = {pid: idx * 10 for idx, pid in enumerate(pids)}
        y_ticks = [idx * 10 + 4 for idx in range(len(pids))]
        y_labels = [f"P{pid}" for pid in pids]

        tier_colors = ["#2563EB", "#B45309", "#DC2626", "#7C3AED", "#0F766E"]
        max_time = max(start + dur for _, start, dur, _ in ordered)
        seen_tiers = sorted({tier for _, _, _, tier in ordered})
        legend_tiers = (
            list(range(num_queues))
            if num_queues is not None
            else list(range(max(seen_tiers) + 1))
        )

        fig, ax = cls._create_subplots(
            1,
            figsize=(10, max(4.5, len(pids) * 1.1 + 1.5)),
            show_plot=show_plot,
        )

        # Shade CPU idle gaps
        prev_end = 0.0
        for _, start, dur, _ in ordered:
            end = start + dur
            if start > prev_end + 1e-9:
                ax.axvspan(prev_end, start, color="lightgray", alpha=0.35, hatch="//", zorder=0)
                ax.text(
                    (prev_end + start) / 2,
                    len(pids) * 10 - 1,
                    "IDLE",
                    ha="center",
                    va="bottom",
                    color="dimgray",
                    fontsize=8,
                    fontweight="bold",
                )
            prev_end = max(prev_end, end)

        for pid, start, dur, tier in ordered:
            y_pos = pid_to_y[pid]
            color = tier_colors[tier % len(tier_colors)]

            ax.broken_barh(
                [(start, dur)],
                (y_pos, 8),
                facecolors=color,
                edgecolor="black",
                linewidth=1.2,
                alpha=0.92,
                zorder=2,
            )

            ratio = dur / max_time if max_time > 0 else 0.0
            if ratio >= 0.06:
                label = f"Q{tier}\n{dur:.1f}"
            elif ratio >= 0.03:
                label = f"Q{tier}"
            else:
                label = ""

            if label:
                ax.text(
                    start + dur / 2,
                    y_pos + 4,
                    label,
                    ha="center",
                    va="center",
                    color="white",
                    fontweight="bold",
                    fontsize=8,
                    zorder=3,
                )

        valid_boosts = [bt for bt in (boost_times or []) if 0.0 <= bt <= max_time + 1e-9]
        for bt in valid_boosts:
            ax.axvline(bt, color="#1F2937", linestyle="--", linewidth=1.6, zorder=4)
            ax.text(
                bt,
                len(pids) * 10 + 0.5,
                f"Boost\nt={bt:.1f}",
                ha="center",
                va="bottom",
                color="#1F2937",
                fontsize=8,
                fontweight="bold",
                zorder=5,
            )

        handles = [
            Patch(facecolor=tier_colors[t % len(tier_colors)], edgecolor="black", label=f"Q{t}")
            for t in legend_tiers
        ]
        if valid_boosts:
            handles.append(
                Line2D([0], [0], color="#1F2937", linestyle="--", linewidth=1.6, label="Priority Boost")
            )

        top_pad = 10 if valid_boosts else 4
        ax.set_ylim(-4, len(pids) * 10 + top_pad)
        ax.set_xlim(0, max_time + 0.8)
        ax.set_xlabel("Virtual Simulation Time", fontsize=11, fontweight="bold")
        ax.set_ylabel("Process", fontsize=11, fontweight="bold")
        ax.set_yticks(y_ticks)
        ax.set_yticklabels(y_labels, fontsize=10, fontweight="bold")
        ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
        ax.grid(axis="x", linestyle="--", alpha=0.5)
        ax.legend(
            handles=handles,
            loc="upper center",
            bbox_to_anchor=(0.5, -0.18),
            ncol=len(handles),
            frameon=True,
        )

        fig.tight_layout()
        cls._finalize_figure(fig, save_path, show_plot, "MLFQ Gantt chart")

    @classmethod
    def plot_comparison_gantt(
        cls,
        runs: list[
            tuple[
                str,
                list[Process],
                Optional[list[tuple[int, float, float, int]]],
                Optional[list[float]],
            ]
        ],
        title: str = "CPU Scheduling Comparison (Shared Dataset)",
        save_path: Optional[str] = None,
        show_plot: bool = True,
    ) -> None:
        """
        Plots all schedulers stacked on a single shared time axis.
        Each entry in `runs` is (label, completed_processes, slice_history, boost_times).
        """
        if not runs:
            print("Visualizer: No simulation runs provided.")
            return

        all_ends = [
            start + dur
            for _, procs, _, _ in runs
            for p in procs
            for start, dur in p.execution_intervals
        ]
        if not all_ends:
            print("Visualizer: No execution intervals to plot.")
            return

        all_pids = sorted({p.pid for _, procs, _, _ in runs for p in procs})
        palette = ["#2563EB", "#B45309", "#047857", "#DC2626", "#7C3AED", "#0F766E"]
        pid_to_color = {pid: palette[i % len(palette)] for i, pid in enumerate(all_pids)}
        max_time = max(all_ends)

        n = len(runs)
        fig, axes = cls._create_subplots(
            n,
            figsize=(11, max(4.4, n * 1.25 + 1.5)),
            sharex=True,
            layout="constrained",
            show_plot=show_plot,
        )
        axes_list = [axes] if n == 1 else list(axes)

        has_boosts = False
        for ax, (label, procs, slice_history, boost_times) in zip(axes_list, runs):
            if slice_history is not None:
                slices: list[tuple[float, float, int, Optional[int]]] = sorted(
                    ((start, dur, pid, tier) for pid, start, dur, tier in slice_history),
                    key=lambda s: s[0],
                )
            else:
                slices = sorted(
                    (
                        (start, dur, p.pid, None)
                        for p in procs
                        for start, dur in p.execution_intervals
                    ),
                    key=lambda s: s[0],
                )

            prev_end = 0.0
            for start, dur, _, _ in slices:
                end = start + dur
                if start > prev_end + 1e-9:
                    ax.axvspan(
                        prev_end, start, color="lightgray", alpha=0.35, hatch="//", zorder=0
                    )
                prev_end = max(prev_end, end)

            for start, dur, pid, tier in slices:
                ax.broken_barh(
                    [(start, dur)],
                    (0.0, 0.62),
                    facecolors=pid_to_color[pid],
                    edgecolor="black",
                    linewidth=1.1,
                    alpha=0.92,
                    zorder=2,
                )
                if max_time > 0 and (dur / max_time) >= 0.05:
                    text = f"P{pid}\nQ{tier}" if tier is not None else f"P{pid}"
                    ax.text(
                        start + dur / 2,
                        0.31,
                        text,
                        ha="center",
                        va="center",
                        color="white",
                        fontsize=8,
                        fontweight="bold",
                        zorder=3,
                    )

            valid_boosts = [bt for bt in (boost_times or []) if 0.0 <= bt <= max_time + 1e-9]
            if valid_boosts:
                has_boosts = True
            for bt in valid_boosts:
                ax.axvline(bt, color="#1F2937", linestyle="--", linewidth=1.6, zorder=4)
                ax.text(
                    bt,
                    0.68,
                    f"Boost t={bt:g}",
                    ha="center",
                    va="bottom",
                    color="#1F2937",
                    fontsize=8,
                    fontweight="bold",
                    zorder=5,
                )

            ax.set_ylim(-0.18, 1.0 if valid_boosts else 0.82)
            ax.set_yticks([0.31])
            ax.set_yticklabels([label], fontsize=10, fontweight="bold")
            ax.grid(axis="x", linestyle="--", alpha=0.45)

        if max_time <= 12:
            step = 1
        elif max_time <= 30:
            step = 2
        elif max_time <= 60:
            step = 5
        else:
            step = 10

        axes_list[-1].set_xticks(list(range(0, int(max_time) + step, step)))
        axes_list[-1].set_xlim(0, max_time + 0.4)
        axes_list[-1].set_xlabel("Virtual Simulation Time", fontsize=11, fontweight="bold")

        handles = [
            Patch(facecolor=pid_to_color[pid], edgecolor="black", label=f"P{pid}")
            for pid in all_pids
        ]
        if has_boosts:
            handles.append(
                Line2D(
                    [0], [0], color="#1F2937", linestyle="--", linewidth=1.6, label="Priority Boost"
                )
            )

        fig.suptitle(title, fontsize=13, fontweight="bold")
        fig.legend(
            handles=handles,
            loc="outside lower center",
            ncol=len(handles),
            frameon=True,
        )

        cls._finalize_figure(fig, save_path, show_plot, "Comparison Gantt chart")