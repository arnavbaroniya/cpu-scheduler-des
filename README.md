# cpu-scheduler-des

A discrete-event CPU scheduling simulator written in pure Python. It runs FCFS, Round Robin, SRTF, and MLFQ against the same set of jobs, prints a comparison table, and draws ASCII timelines right in the terminal. I originally used matplotlib for the Gantt charts, then dropped it for ASCII so the whole thing runs on the standard library with nothing to install.

## Running it

Needs Python 3.10+ (uses `match`/`case` and `| None` type syntax). No external packages.

```bash
git clone [https://github.com/scrambleddEggs/cpu-scheduler-des.git](https://github.com/scrambleddEggs/cpu-scheduler-des.git)
cd cpu-scheduler-des
python3 benchmark.py
```

All the knobs are at the top of `benchmark.py`:

- `SELECTED_SCHEDULERS`: pick any subset of `["fcfs", "rr", "srtf", "mlfq"]`
- `SHOW_PROCESS_TABLES`: set to `True` to print the per-process metrics table under each timeline
- `RR_QUANTUM`: time slice for Round Robin
- `MLFQ_QUANTA`: per-queue time slices (also sets the number of queue levels)
- `MLFQ_BOOST_INTERVAL`: how often MLFQ bumps everything back to Q0 (`None` turns boosts off)
- `BASE_DATASET`: list of `Process(pid, arr_time, burst)` jobs to run

## Sample output

Running `python3 benchmark.py` with the default dataset (`P1: 0/12`, `P2: 2/3`, `P3: 4/1`, `P4: 11/2`, RR quantum `2`, MLFQ quanta `[2, 4, 8]`, boost every `10`):

```text
-------------------------------------------------------------------------------------------
Scheduler                | Avg Wait |  Avg TAT |  Avg RT | Avg NTAT | CPU Util | Throughput
-------------------------------------------------------------------------------------------
FCFS                     |     6.50 |    11.00 |    6.50 |     5.21 |   100.0% |       0.22
RR (q=2)                 |     3.00 |     7.50 |    0.75 |     2.00 |   100.0% |       0.22
SRTF                     |     1.75 |     6.25 |    0.25 |     1.38 |   100.0% |       0.22
MLFQ (q=[2,4,8], b=10)   |     3.00 |     7.50 |    0.25 |     1.67 |   100.0% |       0.22
-------------------------------------------------------------------------------------------

=== FCFS ===
+------------------+------+----+----+
|        P1        |  P2  | P3 | P4 |
+------------------+------+----+----+
0                  12     15   16   18
Process Intervals:
  P1: [0 -> 12]
  P2: [12 -> 15]
  P3: [15 -> 16]
  P4: [16 -> 18]

=== RR (q=2) ===
+----+----+----+----+----+----+----+----+----+----+
| P1 | P2 | P1 | P3 | P2 | P1 | P1 | P4 | P1 | P1 |
+----+----+----+----+----+----+----+----+----+----+
0    2    4    6    7    8    10   12   14   16   18
Process Intervals:
  P1: [0 -> 2], [4 -> 6], [8 -> 10], [10 -> 12], [14 -> 16], [16 -> 18]
  P2: [2 -> 4], [7 -> 8]
  P3: [6 -> 7]
  P4: [12 -> 14]

=== SRTF ===
+----+------+----+----------+----+----------+
| P1 |  P2  | P3 |    P1    | P4 |    P1    |
+----+------+----+----------+----+----------+
0    2      5    6          11   13         18
Process Intervals:
  P1: [0 -> 2], [6 -> 11], [13 -> 18]
  P2: [2 -> 5]
  P3: [5 -> 6]
  P4: [11 -> 13]

=== MLFQ (q=[2,4,8], b=10) ===
+--------+--------+--------+--------+--------+--------+--------+--------+
| P1(Q0) | P2(Q0) | P3(Q0) | P1(Q1) | P2(Q1) | P1(Q0) | P4(Q0) | P1(Q1) |
+--------+--------+--------+--------+--------+--------+--------+--------+
0        2        4        5        9        10       12       14       18
Priority boosts at: t=10
Process Intervals:
  P1: [0 -> 2](Q0), [5 -> 9](Q1), [10 -> 12](Q0), [14 -> 18](Q1)
  P2: [2 -> 4](Q0), [9 -> 10](Q1)
  P3: [4 -> 5](Q0)
  P4: [12 -> 14](Q0)
```

## How it works

Instead of ticking forward one unit at a time, `SimulationEngine` jumps between events (`ARRIVAL`, `BURST_END`, `QUANTUM_EXPIRED`, `PRIORITY_BOOST`) stored in a `heapq` min-heap.

- When a preemption or priority boost invalidates a queued event, the engine increments a `gen` counter on that process rather than scanning the heap to delete it. Stale events get skipped when they pop.
- Every scheduler subclasses `BaseScheduler`, which exposes optional hooks (`on_slice_end`, `on_process_run`, `on_process_complete`, `get_boost_every`, `boost_all`) so the engine itself stays free of algorithm-specific branches.
- `FCFSScheduler` and `RoundRobinScheduler` use `deque`. `SRTFScheduler` uses a min-heap keyed on `(rem_time, arr_time, pid, process)`.
- `MlfqScheduler` keeps per-process queue level and remaining allotment in a separate `MlfqMetadata` dict so `Process` stays generic. Arriving jobs in a strictly higher queue preempt the running job, and periodic boosts move active jobs back to Q0 with fresh allotments.
- `visualizer.py` drops zero-length slices, fills gaps with `IDLE` blocks, and scales box widths so the timeline stays readable in a terminal.

## Other workloads to try

The default dataset keeps the CPU busy the whole time, so if you want to check idle gaps, convoy effect, or deeper MLFQ demotion, paste one of these over the config block in `benchmark.py`:

```python
# idle gaps between jobs
SELECTED_SCHEDULERS = ["fcfs", "rr", "srtf", "mlfq"]
SHOW_PROCESS_TABLES = True

RR_QUANTUM = 2.0
MLFQ_QUANTA = [2.0, 4.0, 8.0]
MLFQ_BOOST_INTERVAL: float | None = 15.0

BASE_DATASET = [
    Process(pid=1, arr_time=0.0, burst=3.0),
    Process(pid=2, arr_time=7.0, burst=4.0),
    Process(pid=3, arr_time=9.0, burst=2.0),
    Process(pid=4, arr_time=18.0, burst=3.0),
]
```

```python
# convoy effect (long job arrives first, MLFQ boosts off)
SELECTED_SCHEDULERS = ["fcfs", "rr", "srtf", "mlfq"]
SHOW_PROCESS_TABLES = True

RR_QUANTUM = 2.0
MLFQ_QUANTA = [2.0, 4.0, 8.0]
MLFQ_BOOST_INTERVAL: float | None = None

BASE_DATASET = [
    Process(pid=1, arr_time=0.0, burst=20.0),
    Process(pid=2, arr_time=1.0, burst=2.0),
    Process(pid=3, arr_time=2.0, burst=1.0),
    Process(pid=4, arr_time=3.0, burst=2.0),
]
```

```python
# MLFQ demotion down to Q2 followed by a boost at t=11
SELECTED_SCHEDULERS = ["fcfs", "rr", "srtf", "mlfq"]
SHOW_PROCESS_TABLES = False

RR_QUANTUM = 2.0
MLFQ_QUANTA = [2.0, 4.0, 8.0]
MLFQ_BOOST_INTERVAL: float | None = 11.0

BASE_DATASET = [
    Process(pid=1, arr_time=0.0, burst=20.0),
    Process(pid=2, arr_time=6.0, burst=3.0),
    Process(pid=3, arr_time=8.0, burst=3.0),
    Process(pid=4, arr_time=10.0, burst=3.0),
    Process(pid=5, arr_time=14.0, burst=2.0),
]
```

## Layout

```text
benchmark.py          # config, metrics table, and runner
src/
  models.py           # Process and Event dataclasses, enums, metric properties
  engine.py           # discrete-event simulation loop
  visualizer.py       # ASCII Gantt charts, interval lists, and metrics table
  schedulers/
    base.py           # BaseScheduler ABC and lifecycle hooks
    fcfs.py           # First-Come, First-Served
    rr.py             # Round Robin
    srtf.py           # Shortest Remaining Time First
    mlfq.py           # Multi-Level Feedback Queue
```

## Limitations

- Single CPU only, with no context-switch overhead modeled between slices.
- `IO_REQUEST`, `IO_COMPLETION`, and the I/O fields on `Process` are stubbed in `src/models.py`, but `src/engine.py` doesn't handle I/O bursts yet.
- If two jobs arrive at the exact same timestamp and SRTF immediately preempts the first one, the first job still gets `start_time` stamped before it actually runs.
- No CLI arguments or separate test suite yet; everything is driven through `benchmark.py`.