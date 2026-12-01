"""Automated test suite covering Step 10 scenarios and invalid-input validation."""

from datetime import date
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ai import recommendations
import database
from pages import dashboard, progress


class StudyPlannerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test_study_planner.db"
        database.init_db(self.db_path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_subject_crud_and_validation(self) -> None:
        sid = database.add_subject("Artificial Intelligence", "AI fundamentals", db_path=self.db_path)
        subjects = database.get_subjects(db_path=self.db_path)
        self.assertEqual(len(subjects), 1)
        self.assertEqual(subjects[0]["subject_name"], "Artificial Intelligence")

        with self.assertRaises(sqlite3.IntegrityError):
            database.add_subject("Artificial Intelligence", "Duplicate", db_path=self.db_path)

        with self.assertRaises(ValueError):
            database.add_subject("   ", "Empty name", db_path=self.db_path)

        database.update_subject(sid, "AI & ML", "Updated description", db_path=self.db_path)
        updated = database.get_subject_by_id(sid, db_path=self.db_path)
        self.assertEqual(updated["subject_name"], "AI & ML")

        database.delete_subject(sid, db_path=self.db_path)
        self.assertEqual(database.get_subjects(db_path=self.db_path), [])

    def test_task_crud_completion_and_validation(self) -> None:
        sid = database.add_subject("Operating Systems", "OS concepts", db_path=self.db_path)
        tid = database.add_task(
            "OS Assignment", sid, "2026-12-08", priority="High", status="Pending", db_path=self.db_path
        )
        tasks = database.get_tasks(db_path=self.db_path)
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0]["task_name"], "OS Assignment")

        database.update_task(
            tid, "OS Assignment v2", sid, "2026-12-09", "Medium", "Pending", db_path=self.db_path
        )
        self.assertEqual(database.get_tasks(db_path=self.db_path)[0]["priority"], "Medium")

        database.update_task_status(tid, "Completed", db_path=self.db_path)
        self.assertEqual(database.get_tasks(db_path=self.db_path)[0]["status"], "Completed")

        with self.assertRaises(ValueError):
            database.add_task("", sid, "2026-12-10", "High", "Pending", db_path=self.db_path)
        with self.assertRaises(ValueError):
            database.add_task("Bad Priority", sid, "2026-12-10", "Urgent", "Pending", db_path=self.db_path)

        database.delete_task(tid, db_path=self.db_path)
        self.assertEqual(database.get_tasks(db_path=self.db_path), [])

    def test_study_sessions_and_actual_duration(self) -> None:
        sid = database.add_subject("Python", "Programming", db_path=self.db_path)
        ssid = database.add_study_session(
            sid, "2026-12-01", 60, "Practice coding", "08:00", "09:00", None, db_path=self.db_path
        )
        sessions = database.get_study_sessions(db_path=self.db_path)
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["duration"], 60)
        self.assertIsNone(sessions[0]["actual_duration"])

        database.update_study_session(
            ssid, sid, "2026-12-01", 60, "Practice coding", "08:00", "09:00", 75, db_path=self.db_path
        )
        self.assertEqual(database.get_study_sessions(db_path=self.db_path)[0]["actual_duration"], 75)

        with self.assertRaises(ValueError):
            database.add_study_session(sid, "2026-12-01", 0, "Invalid duration", db_path=self.db_path)
        with self.assertRaises(ValueError):
            database.add_study_session(sid, "2026-12-01", 30, "   ", db_path=self.db_path)

    def test_goals_and_progress_reports(self) -> None:
        sid = database.add_subject("Web Technologies", "Frontend & Backend", db_path=self.db_path)
        database.add_task("Build HTML Page", sid, "2026-12-02", "Low", "Completed", db_path=self.db_path)
        database.add_task("REST API Lab", sid, "2026-12-05", "Medium", "Pending", db_path=self.db_path)
        database.add_study_session(sid, "2026-12-01", 60, "Flask API", actual_duration=90, db_path=self.db_path)
        gid = database.add_goal("Study Web", 10.0, 2.5, db_path=self.db_path)

        with self.assertRaises(ValueError):
            database.add_goal("Bad Goal", 0.0, 0.0, db_path=self.db_path)

        subjects = database.get_subjects(db_path=self.db_path)
        tasks = database.get_tasks(db_path=self.db_path)
        sessions = database.get_study_sessions(db_path=self.db_path)
        goals = database.get_goals(db_path=self.db_path)

        reports = progress.compute_study_reports(sessions)
        self.assertAlmostEqual(float(reports["daily"].loc["2026-12-01", "Hours"]), 1.5)
        self.assertAlmostEqual(float(reports["monthly"].loc["2026-12", "Hours"]), 1.5)
        self.assertAlmostEqual(float(reports["by_subject"].loc["Web Technologies", "Hours"]), 1.5)

        subj_df = progress.compute_subject_task_progress(subjects, tasks)
        self.assertEqual(int(subj_df.iloc[0]["Completed"]), 1)
        self.assertEqual(int(subj_df.iloc[0]["Pending"]), 1)
        self.assertEqual(float(subj_df.iloc[0]["Completion %"]), 50.0)

        weekly = dashboard._compute_weekly_progress(tasks, sessions, date(2026, 12, 1))
        self.assertEqual(weekly["progress_pct"], 50)
        self.assertEqual(weekly["weekly_hours"], 1.5)
        self.assertEqual(len(goals), 1)

        database.delete_goal(gid, db_path=self.db_path)
        self.assertEqual(database.get_goals(db_path=self.db_path), [])

    def test_recommendations_engine(self) -> None:
        today = date(2026, 12, 1)
        tasks = [
            {
                "task_id": 1,
                "task_name": "Web Task",
                "subject_id": 3,
                "subject_name": "Web Technologies",
                "due_date": "2026-12-28",
                "priority": "Low",
                "status": "Pending",
            },
            {
                "task_id": 2,
                "task_name": "AI Assignment",
                "subject_id": 1,
                "subject_name": "Artificial Intelligence",
                "due_date": "2026-12-02",
                "priority": "High",
                "status": "Pending",
            },
            {
                "task_id": 3,
                "task_name": "Python Task",
                "subject_id": 2,
                "subject_name": "Python",
                "due_date": "2026-12-08",
                "priority": "Medium",
                "status": "Pending",
            },
        ]
        sessions = [{"subject_id": 2, "duration": 120, "actual_duration": 120}]
        goals = [{"goal_name": "Study Python", "target_hours": 10, "completed_hours": 4}]

        rec = recommendations.generate_recommendations(tasks, sessions, goals, today=today)
        self.assertEqual(rec["prioritized_tasks"][0]["task_name"], "AI Assignment")
        self.assertIn("AI Assignment", rec["summary"])
        self.assertIn("tomorrow", rec["summary"])
        self.assertTrue(any("Study Python" in tip for tip in rec["tips"]))

        empty_rec = recommendations.generate_recommendations([], [], goals, today=today)
        self.assertIn("Study Python", empty_rec["summary"])


if __name__ == "__main__":
    unittest.main()
