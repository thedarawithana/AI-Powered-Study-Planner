"""Database connection, schema initialization, and CRUD operations for SQLite."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional

DB_PATH = Path(__file__).resolve().parent / "database" / "study_planner.db"

VALID_PRIORITIES = ("High", "Medium", "Low")
VALID_STATUSES = ("Pending", "Completed")


@contextmanager
def get_connection(db_path: Path = DB_PATH):
    """Yield a SQLite connection with foreign keys enabled and dict-like rows.

    Commits on normal exit, rolls back on exception, and always closes the connection.
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path = DB_PATH) -> None:
    """Create the four core tables if they do not already exist."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS subjects (
                subject_id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_name TEXT NOT NULL UNIQUE,
                description TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS tasks (
                task_id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_name TEXT NOT NULL,
                subject_id INTEGER NOT NULL,
                due_date TEXT NOT NULL,
                priority TEXT NOT NULL DEFAULT 'Medium'
                    CHECK (priority IN ('High', 'Medium', 'Low')),
                status TEXT NOT NULL DEFAULT 'Pending'
                    CHECK (status IN ('Pending', 'Completed')),
                FOREIGN KEY (subject_id) REFERENCES subjects (subject_id)
                    ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS study_sessions (
                session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id INTEGER NOT NULL,
                study_date TEXT NOT NULL,
                duration INTEGER NOT NULL CHECK (duration > 0),
                topic TEXT NOT NULL,
                start_time TEXT DEFAULT '',
                end_time TEXT DEFAULT '',
                actual_duration INTEGER DEFAULT NULL
                    CHECK (actual_duration IS NULL OR actual_duration >= 0),
                FOREIGN KEY (subject_id) REFERENCES subjects (subject_id)
                    ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS goals (
                goal_id INTEGER PRIMARY KEY AUTOINCREMENT,
                goal_name TEXT NOT NULL,
                target_hours REAL NOT NULL CHECK (target_hours > 0),
                completed_hours REAL NOT NULL DEFAULT 0 CHECK (completed_hours >= 0)
            );
            """
        )


def _fetch_all(query: str, params: tuple = (), db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def _fetch_one(query: str, params: tuple = (), db_path: Path = DB_PATH) -> Optional[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        row = conn.execute(query, params).fetchone()
    return dict(row) if row is not None else None


def _execute_insert(query: str, params: tuple, db_path: Path = DB_PATH) -> int:
    with get_connection(db_path) as conn:
        cursor = conn.execute(query, params)
        return int(cursor.lastrowid)


def _execute_modify(query: str, params: tuple, db_path: Path = DB_PATH) -> int:
    with get_connection(db_path) as conn:
        cursor = conn.execute(query, params)
        return int(cursor.rowcount)


# ---------------------------------------------------------------------------
# Subjects CRUD
# ---------------------------------------------------------------------------

def add_subject(subject_name: str, description: str = "", db_path: Path = DB_PATH) -> int:
    """Insert a new subject and return its subject_id."""
    name = subject_name.strip()
    if not name:
        raise ValueError("Subject name cannot be empty.")
    return _execute_insert(
        "INSERT INTO subjects (subject_name, description) VALUES (?, ?)",
        (name, description.strip()),
        db_path=db_path,
    )


def get_subjects(db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    """Return all subjects ordered alphabetically by name."""
    return _fetch_all(
        "SELECT subject_id, subject_name, description FROM subjects ORDER BY subject_name ASC",
        db_path=db_path,
    )


def get_subject_by_id(subject_id: int, db_path: Path = DB_PATH) -> Optional[Dict[str, Any]]:
    """Return a single subject by ID, or None if not found."""
    return _fetch_one(
        "SELECT subject_id, subject_name, description FROM subjects WHERE subject_id = ?",
        (subject_id,),
        db_path=db_path,
    )


def update_subject(
    subject_id: int, subject_name: str, description: str = "", db_path: Path = DB_PATH
) -> int:
    """Update an existing subject's name and description. Returns rows updated."""
    name = subject_name.strip()
    if not name:
        raise ValueError("Subject name cannot be empty.")
    return _execute_modify(
        "UPDATE subjects SET subject_name = ?, description = ? WHERE subject_id = ?",
        (name, description.strip(), subject_id),
        db_path=db_path,
    )


def delete_subject(subject_id: int, db_path: Path = DB_PATH) -> int:
    """Delete a subject (and cascaded tasks/sessions). Returns rows deleted."""
    return _execute_modify(
        "DELETE FROM subjects WHERE subject_id = ?",
        (subject_id,),
        db_path=db_path,
    )


# ---------------------------------------------------------------------------
# Tasks CRUD
# ---------------------------------------------------------------------------

def add_task(
    task_name: str,
    subject_id: int,
    due_date: str,
    priority: str = "Medium",
    status: str = "Pending",
    db_path: Path = DB_PATH,
) -> int:
    """Insert a new task and return its task_id."""
    name = task_name.strip()
    if not name:
        raise ValueError("Task name cannot be empty.")
    if priority not in VALID_PRIORITIES:
        raise ValueError(f"Priority must be one of {VALID_PRIORITIES}.")
    if status not in VALID_STATUSES:
        raise ValueError(f"Status must be one of {VALID_STATUSES}.")
    return _execute_insert(
        """
        INSERT INTO tasks (task_name, subject_id, due_date, priority, status)
        VALUES (?, ?, ?, ?, ?)
        """,
        (name, subject_id, due_date, priority, status),
        db_path=db_path,
    )


def get_tasks(
    status: Optional[str] = None,
    subject_id: Optional[int] = None,
    db_path: Path = DB_PATH,
) -> List[Dict[str, Any]]:
    """Return tasks joined with subject_name, optionally filtered by status or subject."""
    clauses = []
    params: List[Any] = []
    if status is not None:
        clauses.append("t.status = ?")
        params.append(status)
    if subject_id is not None:
        clauses.append("t.subject_id = ?")
        params.append(subject_id)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT t.task_id, t.task_name, t.subject_id, s.subject_name,
               t.due_date, t.priority, t.status
        FROM tasks t
        JOIN subjects s ON t.subject_id = s.subject_id
        {where_sql}
        ORDER BY t.due_date ASC,
                 CASE t.priority
                     WHEN 'High' THEN 1
                     WHEN 'Medium' THEN 2
                     ELSE 3
                 END
    """
    return _fetch_all(query, tuple(params), db_path=db_path)


def update_task(
    task_id: int,
    task_name: str,
    subject_id: int,
    due_date: str,
    priority: str,
    status: str,
    db_path: Path = DB_PATH,
) -> int:
    """Update all editable fields of a task. Returns rows updated."""
    name = task_name.strip()
    if not name:
        raise ValueError("Task name cannot be empty.")
    if priority not in VALID_PRIORITIES:
        raise ValueError(f"Priority must be one of {VALID_PRIORITIES}.")
    if status not in VALID_STATUSES:
        raise ValueError(f"Status must be one of {VALID_STATUSES}.")
    return _execute_modify(
        """
        UPDATE tasks
        SET task_name = ?, subject_id = ?, due_date = ?, priority = ?, status = ?
        WHERE task_id = ?
        """,
        (name, subject_id, due_date, priority, status, task_id),
        db_path=db_path,
    )


def update_task_status(task_id: int, status: str, db_path: Path = DB_PATH) -> int:
    """Update only the status ('Pending' or 'Completed') of a task."""
    if status not in VALID_STATUSES:
        raise ValueError(f"Status must be one of {VALID_STATUSES}.")
    return _execute_modify(
        "UPDATE tasks SET status = ? WHERE task_id = ?",
        (status, task_id),
        db_path=db_path,
    )


def delete_task(task_id: int, db_path: Path = DB_PATH) -> int:
    """Delete a task by ID. Returns rows deleted."""
    return _execute_modify("DELETE FROM tasks WHERE task_id = ?", (task_id,), db_path=db_path)


# ---------------------------------------------------------------------------
# Study Sessions CRUD
# ---------------------------------------------------------------------------

def add_study_session(
    subject_id: int,
    study_date: str,
    duration: int,
    topic: str,
    start_time: str = "",
    end_time: str = "",
    actual_duration: Optional[int] = None,
    db_path: Path = DB_PATH,
) -> int:
    """Insert a study session (duration in minutes) and return its session_id."""
    clean_topic = topic.strip()
    if not clean_topic:
        raise ValueError("Topic cannot be empty.")
    if duration <= 0:
        raise ValueError("Planned duration must be greater than 0 minutes.")
    if actual_duration is not None and actual_duration < 0:
        raise ValueError("Actual duration cannot be negative.")
    return _execute_insert(
        """
        INSERT INTO study_sessions
            (subject_id, study_date, duration, topic, start_time, end_time, actual_duration)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (subject_id, study_date, duration, clean_topic, start_time, end_time, actual_duration),
        db_path=db_path,
    )


def get_study_sessions(
    subject_id: Optional[int] = None,
    db_path: Path = DB_PATH,
) -> List[Dict[str, Any]]:
    """Return study sessions joined with subject_name, newest first."""
    where_sql = "WHERE ss.subject_id = ?" if subject_id is not None else ""
    params = (subject_id,) if subject_id is not None else ()
    query = f"""
        SELECT ss.session_id, ss.subject_id, s.subject_name,
               ss.study_date, ss.duration, ss.topic,
               ss.start_time, ss.end_time, ss.actual_duration
        FROM study_sessions ss
        JOIN subjects s ON ss.subject_id = s.subject_id
        {where_sql}
        ORDER BY ss.study_date DESC, ss.start_time ASC, ss.session_id DESC
    """
    return _fetch_all(query, params, db_path=db_path)


def update_study_session(
    session_id: int,
    subject_id: int,
    study_date: str,
    duration: int,
    topic: str,
    start_time: str = "",
    end_time: str = "",
    actual_duration: Optional[int] = None,
    db_path: Path = DB_PATH,
) -> int:
    """Update a study session (including optional actual_duration). Returns rows updated."""
    clean_topic = topic.strip()
    if not clean_topic:
        raise ValueError("Topic cannot be empty.")
    if duration <= 0:
        raise ValueError("Planned duration must be greater than 0 minutes.")
    if actual_duration is not None and actual_duration < 0:
        raise ValueError("Actual duration cannot be negative.")
    return _execute_modify(
        """
        UPDATE study_sessions
        SET subject_id = ?, study_date = ?, duration = ?, topic = ?,
            start_time = ?, end_time = ?, actual_duration = ?
        WHERE session_id = ?
        """,
        (
            subject_id,
            study_date,
            duration,
            clean_topic,
            start_time,
            end_time,
            actual_duration,
            session_id,
        ),
        db_path=db_path,
    )


def delete_study_session(session_id: int, db_path: Path = DB_PATH) -> int:
    """Delete a study session by ID. Returns rows deleted."""
    return _execute_modify(
        "DELETE FROM study_sessions WHERE session_id = ?",
        (session_id,),
        db_path=db_path,
    )


# ---------------------------------------------------------------------------
# Goals CRUD
# ---------------------------------------------------------------------------

def add_goal(
    goal_name: str,
    target_hours: float,
    completed_hours: float = 0.0,
    db_path: Path = DB_PATH,
) -> int:
    """Insert a study goal and return its goal_id."""
    name = goal_name.strip()
    if not name:
        raise ValueError("Goal name cannot be empty.")
    if target_hours <= 0:
        raise ValueError("Target hours must be greater than 0.")
    if completed_hours < 0:
        raise ValueError("Completed hours cannot be negative.")
    return _execute_insert(
        "INSERT INTO goals (goal_name, target_hours, completed_hours) VALUES (?, ?, ?)",
        (name, target_hours, completed_hours),
        db_path=db_path,
    )


def get_goals(db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    """Return all study goals ordered by goal_id."""
    return _fetch_all(
        "SELECT goal_id, goal_name, target_hours, completed_hours FROM goals ORDER BY goal_id ASC",
        db_path=db_path,
    )


def update_goal(
    goal_id: int,
    goal_name: str,
    target_hours: float,
    completed_hours: float,
    db_path: Path = DB_PATH,
) -> int:
    """Update a study goal's name, target hours, and completed hours."""
    name = goal_name.strip()
    if not name:
        raise ValueError("Goal name cannot be empty.")
    if target_hours <= 0:
        raise ValueError("Target hours must be greater than 0.")
    if completed_hours < 0:
        raise ValueError("Completed hours cannot be negative.")
    return _execute_modify(
        """
        UPDATE goals
        SET goal_name = ?, target_hours = ?, completed_hours = ?
        WHERE goal_id = ?
        """,
        (name, target_hours, completed_hours, goal_id),
        db_path=db_path,
    )


def delete_goal(goal_id: int, db_path: Path = DB_PATH) -> int:
    """Delete a study goal by ID. Returns rows deleted."""
    return _execute_modify("DELETE FROM goals WHERE goal_id = ?", (goal_id,), db_path=db_path)
