# Sample Test Cases

Copy any block below over the config section at the top of `benchmark.py` and run it. I highly recommend modifying these according to any particular case you would like to work out :P

---

## 1. Default

Baseline run with no idle gaps. Everything arrives while the CPU is already busy, so CPU utilization stays at 100% from `t=0` to `t=18` across all four schedulers.

- **What to look for:** FCFS shows a mild convoy behind `P1`, RR cuts response time down, SRTF wins on average wait, and MLFQ triggers a boost at `t=10` while `P1` and `P2` are both in `Q1` (`P3` finishes in `Q0` before getting demoted).

```python
SELECTED_SCHEDULERS = ["fcfs", "rr", "srtf", "mlfq"]
SHOW_PROCESS_TABLES = False

RR_QUANTUM = 2.0
MLFQ_QUANTA = [2.0, 4.0, 8.0]
MLFQ_BOOST_INTERVAL: float | None = 10.0

BASE_DATASET = [
    Process(pid=1, arr_time=0.0, burst=12.0),
    Process(pid=2, arr_time=2.0, burst=3.0),
    Process(pid=3, arr_time=4.0, burst=1.0),
    Process(pid=4, arr_time=11.0, burst=2.0),
]
```

---

## 2. Idle gaps and a boost during idle time

The default dataset never leaves the CPU empty, so this one checks idle-gap handling in both `engine.py` and `visualizer.py`.

- **What to look for:** `IDLE` blocks at `3 -> 7` and `13 -> 18`, and CPU utilization dropping to `57.1%` (`12 / 21`). Even though `MLFQ_BOOST_INTERVAL` is `15.0`, you will not see `Priority boosts at: t=15` printed—the boost event still fires at `t=15`, but since no jobs are active during `13 -> 18` (`process_meta` is empty), `boost_all` skips logging it. Also, `makespan` uses the last job's `finishTime` (`21`), so the trailing boost scheduled at `t=30` doesn't skew utilization.

```python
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

---

## 3. Convoy effect (long job first, boosts off)

A 20-unit job is added first, followed immediately by three short jobs, with MLFQ priority boosts disabled.

- **What to look for:** FCFS stalls all three short jobs behind `P1` (average wait shoots up to `14.75`), while RR, SRTF, and MLFQ get the short jobs out of the way early (`3.00`, `1.75`, and `2.50` average wait). With boosts set to `None`, `P1` sinks to `Q2` at `t=11` and stays there for the rest of its run.

```python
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

---

## 4. MLFQ starvation and priority boost

A steady stream of short `Q0` jobs keeps preempting a long job so you can watch `P1` fall to `Q2` and get rescued by periodic boosts.

- **What to look for:** At `t=6`, `P2` arrives in `Q0` and preempts `P1` right as `P1` finishes its 4-unit `Q1` allotment, dropping `P1` into `Q2`. `P3` (`t=8`) and `P4` (`t=10`) keep `P1` waiting until the boost at `t=11` pulls `P1` (plus `P2` and `P3`) back to `Q0` behind `P4`. A second boost hits at `t=22` while `P1` is in `Q1`, resetting it to `Q0` again before it finishes at `t=31`. Try toggling `MLFQ_BOOST_INTERVAL = None` to see `P1` sit longer behind `P5`.

```python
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