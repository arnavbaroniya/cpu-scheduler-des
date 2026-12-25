from collections import defaultdict
from typing import Optional
from src.models import Process


def _fmt(t: float) -> str:
    # drop trailing .0 and avoid -0 from float rounding
    t = 0.0 if abs(t) < 1e-9 else round(t, 2)
    return f"{t:g}"

def gantt(blocks: list[tuple[float, float, str]]) -> None:
    # filter zero-length slices and insert explicit IDLE blocks for gaps
    ordered = sorted((s, e, lbl) for s, e, lbl in blocks if e - s > 1e-9)
    if not ordered:
        print("No execution intervals to display.")
        return

    cells = []
    prev_t = 0.0
    for start, end, label in ordered:
        if start > prev_t + 1e-9:
            cells.append((prev_t, start, "IDLE"))
        cells.append((start, end, label))
        prev_t = max(prev_t, end)

    total_span = cells[-1][1] - cells[0][0]
    scale = min(2.0, 60.0 / total_span) if total_span > 0 else 1.0

    # centering each label inside a width scaled roughly to slice duration
    segs = []
    for start, end, label in cells:
        w = max(len(label) + 2, min(18, int(round((end - start) * scale))))
        segs.append(label.center(w))

    border = "+" + "+".join("-" * len(s) for s in segs) + "+"
    bar_row = "|" + "|".join(segs) + "|"

    time_row = _fmt(cells[0][0])
    pipe_pos = 0
    for seg, (_, end, _) in zip(segs, cells):
        pipe_pos += len(seg) + 1
        t_str = _fmt(end)
        time_row += " " * max(1, pipe_pos - len(time_row)) + t_str

    print(border)
    print(bar_row)
    print(border)
    print(time_row)


class Visualizer:

    @staticmethod
    def ASCII(processes: list[Process], show_intervals: bool = True) -> None:
        blocks = [(start, start + dur, f"P{p.pid}") for p in processes for start, dur in p.slices]
        gantt(blocks)

        if show_intervals and blocks:
            print("Process Intervals:")
            for p in sorted(processes, key=lambda x: x.pid):
                if p.slices:
                    spans = ", ".join(f"[{_fmt(s)} -> {_fmt(s + d)}]" for s, d in p.slices)
                    print(f"  P{p.pid}: {spans}")

    @staticmethod
    def mlfqASCII(slice_history: list[tuple[int, float, float, int]], boosts: Optional[list[float]] = None, show_intervals: bool = True) -> None:
        blocks = [(start, start + dur, f"P{pid}(Q{lvl})") for pid, start, dur, lvl in slice_history]
        gantt(blocks)

        if boosts:
            print("Priority boosts at: " + ", ".join(f"t={_fmt(bt)}" for bt in boosts))

        if show_intervals and slice_history:
            per_job = defaultdict(list)
            for pid, start, dur, lvl in sorted(slice_history, key=lambda x: x[1]):
                per_job[pid].append(f"[{_fmt(start)} -> {_fmt(start + dur)}](Q{lvl})")

            print("Process Intervals:")
            for pid in sorted(per_job):
                print(f"  P{pid}: {', '.join(per_job[pid])}")

    @staticmethod
    def metrics(processes: list[Process]) -> None:
        ordered = sorted(processes, key=lambda p: p.pid)
        sep = "-" * 80
        print("\n" + sep)
        print("SIMULATION EXECUTION METRICS")
        print(sep)
        print(f"{'PID':<5} | {'Arrival':<8} | {'Burst':<6} | {'Start':<6} | {'Finish':<7} | {'Wait':<6} | {'TAT':<6} | {'RT':<6} | {'NTAT':<6}")
        print(sep)

        for p in ordered:
            start = f"{p.start_time:.1f}" if p.start_time is not None else "N/A"
            finish = f"{p.finishTime:.1f}" if p.finishTime is not None else "N/A"
            wait = f"{p.wait_time:.1f}" if p.wait_time is not None else "N/A"
            tat = f"{p.tat:.1f}" if p.tat is not None else "N/A"
            rt = f"{p.rt:.1f}" if p.rt is not None else "N/A"
            ntat = f"{p.ntat:.2f}" if p.ntat is not None else "N/A"
            print(f"{p.pid:<5} | {p.arr_time:<8.1f} | {p.burst:<6.1f} | {start:<6} | {finish:<7} | {wait:<6} | {tat:<6} | {rt:<6} | {ntat:<6}")
        print(sep + "\n")