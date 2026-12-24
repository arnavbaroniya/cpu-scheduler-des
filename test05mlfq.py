import unittest
from src.models import Process
from src.schedulers.mlfq import MlfqScheduler
from src.engine import SimulationEngine


class TestMlfq(unittest.TestCase):

    def test_Mlfq_invalid_config(self):
        with self.assertRaises(ValueError):
            MlfqScheduler(num_queues=0)
        with self.assertRaises(ValueError):
            MlfqScheduler(num_queues=2, time_quanta=[2.0])
        with self.assertRaises(ValueError):
            MlfqScheduler(num_queues=2, time_quanta=[2.0, 0.0])
        with self.assertRaises(ValueError):
            MlfqScheduler(num_queues=2, allotments=[2.0, -1.0])
        with self.assertRaises(ValueError):
            MlfqScheduler(boost_interval=0.0)

    def test_Mlfq_single_process_demotion(self):
        """
        Quanta/Allotments = [2.0, 4.0, 8.0], no boost.
        P1 (burst=15.0):
          [0.0 - 2.0]: Q0 (rem=13.0) -> demotes to Q1
          [2.0 - 6.0]: Q1 (rem=9.0)  -> demotes to Q2
          [6.0 - 14.0]: Q2 (rem=1.0) -> stays in Q2
          [14.0 - 15.0]: Q2 completes
        """
        p1 = Process(pid=1, arrival_time=0.0, burst_time=15.0)

        scheduler = MlfqScheduler(num_queues=3, time_quanta=[2.0, 4.0, 8.0], boost_interval=None)
        engine = SimulationEngine(scheduler=scheduler)
        engine.load_processes([p1])
        completed = engine.run()

        p = completed[0]
        self.assertEqual(p.execution_intervals, [(0.0, 2.0), (2.0, 4.0), (6.0, 8.0), (14.0, 1.0)])
        self.assertEqual(p.completion_time, 15.0)
        self.assertEqual(p.waiting_time, 0.0)
        self.assertEqual(scheduler.process_meta, {})

    def test_Mlfq_higher_tier_preempts_lower_tier(self):
        """
        P1 runs in Q0 [0-2], demotes to Q1 (allotment=4.0, rem=4.0), runs [2-3].
        At t=3.0, P2 arrives in Q0 and preempts P1 (stale BURST_END at t=6.0 dropped).
        P1 keeps Q1 with 3.0 allotment left, resumes at t=4.0, finishes at t=7.0.
        """
        p1 = Process(pid=1, arrival_time=0.0, burst_time=6.0)
        p2 = Process(pid=2, arrival_time=3.0, burst_time=1.0)

        scheduler = MlfqScheduler(num_queues=3, time_quanta=[2.0, 4.0, 8.0], boost_interval=None)
        engine = SimulationEngine(scheduler=scheduler)
        engine.load_processes([p1, p2])
        completed = {p.pid: p for p in engine.run()}

        self.assertEqual(completed[1].execution_intervals, [(0.0, 2.0), (2.0, 1.0), (4.0, 3.0)])
        self.assertEqual(completed[2].execution_intervals, [(3.0, 1.0)])
        self.assertEqual(completed[2].completion_time, 4.0)
        self.assertEqual(completed[2].waiting_time, 0.0)
        self.assertEqual(completed[1].completion_time, 7.0)
        self.assertEqual(completed[1].waiting_time, 1.0)

    def test_Mlfq_same_tier_no_preemption_rr_order(self):
        """
        P2 arriving at t=1.0 enters Q0 while P1 is still in Q0 -> no preemption.
        At t=2.0, P1 demotes to Q1, so P2 runs next from Q0 before P1 resumes.
        """
        p1 = Process(pid=1, arrival_time=0.0, burst_time=5.0)
        p2 = Process(pid=2, arrival_time=1.0, burst_time=1.5)

        scheduler = MlfqScheduler(num_queues=3, time_quanta=[2.0, 4.0, 8.0], boost_interval=None)
        engine = SimulationEngine(scheduler=scheduler)
        engine.load_processes([p1, p2])
        completed = {p.pid: p for p in engine.run()}

        self.assertEqual(completed[1].execution_intervals, [(0.0, 2.0), (3.5, 3.0)])
        self.assertEqual(completed[2].execution_intervals, [(2.0, 1.5)])
        self.assertEqual(completed[2].completion_time, 3.5)
        self.assertEqual(completed[1].completion_time, 6.5)

    def test_Mlfq_anti_gaming_allotment_demotion(self):
        """
        Q0 has quantum=2.0 but total allotment=3.0.
        P1 stays in Q0 after [0-2] with 1.0 allotment left, hits its cap at t=3.0,
        and demotes to Q1—letting P2 (arrived at t=2.5 in Q0) run ahead of it.
        """
        p1 = Process(pid=1, arrival_time=0.0, burst_time=6.0)
        p2 = Process(pid=2, arrival_time=2.5, burst_time=1.0)

        scheduler = MlfqScheduler(
            num_queues=2,
            time_quanta=[2.0, 4.0],
            allotments=[3.0, 8.0],
            boost_interval=None,
        )
        engine = SimulationEngine(scheduler=scheduler)
        engine.load_processes([p1, p2])
        completed = {p.pid: p for p in engine.run()}

        self.assertEqual(completed[1].execution_intervals, [(0.0, 2.0), (2.0, 1.0), (4.0, 3.0)])
        self.assertEqual(completed[2].execution_intervals, [(3.0, 1.0)])
        self.assertEqual(completed[2].completion_time, 4.0)
        self.assertEqual(completed[1].completion_time, 7.0)

    def test_Mlfq_priority_boost_prevents_starvation(self):
        """
        Without boost at t=10.0, P1 would be in Q2 and P2 (arr=10.5, Q0) would preempt it.
        With boost_interval=10.0, P1 is lifted back to Q0 at t=10.0, so P2 waits in Q0
        until P1 finishes its remaining 2.0 units at t=12.0.
        """
        p1 = Process(pid=1, arrival_time=0.0, burst_time=12.0)
        p2 = Process(pid=2, arrival_time=10.5, burst_time=2.0)

        scheduler = MlfqScheduler(num_queues=3, time_quanta=[2.0, 4.0, 8.0], boost_interval=10.0)
        engine = SimulationEngine(scheduler=scheduler)
        engine.load_processes([p1, p2])
        completed = {p.pid: p for p in engine.run()}

        self.assertEqual(
            completed[1].execution_intervals,
            [(0.0, 2.0), (2.0, 4.0), (6.0, 4.0), (10.0, 2.0)],
        )
        self.assertEqual(completed[2].execution_intervals, [(12.0, 2.0)])
        self.assertEqual(completed[1].completion_time, 12.0)
        self.assertEqual(completed[2].completion_time, 14.0)
        self.assertAlmostEqual(engine.cpu_busy_time, 14.0, places=9)

    def test_Mlfq_conservation_of_work(self):
        procs = [
            Process(pid=1, arrival_time=0.0, burst_time=8.5),
            Process(pid=2, arrival_time=1.0, burst_time=3.2),
            Process(pid=3, arrival_time=2.5, burst_time=5.1),
            Process(pid=4, arrival_time=12.0, burst_time=2.4),
        ]

        scheduler = MlfqScheduler(num_queues=3, time_quanta=[2.0, 4.0, 8.0], boost_interval=10.0)
        engine = SimulationEngine(scheduler=scheduler)
        engine.load_processes(procs)
        completed = engine.run()

        self.assertEqual(len(completed), len(procs))
        self.assertEqual(scheduler.process_meta, {})
        for p in completed:
            total_duration = sum(dur for _, dur in p.execution_intervals)
            self.assertAlmostEqual(total_duration, p.burst_time, places=9)
            self.assertEqual(p.remaining_time, 0.0)
            self.assertEqual(p.state.name, "TERMINATED")
            self.assertAlmostEqual(p.turnaround_time, p.waiting_time + p.burst_time, places=9)


if __name__ == "__main__":
    unittest.main()