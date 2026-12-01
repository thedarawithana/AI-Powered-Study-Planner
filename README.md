# AI-Powered Study Planner

An interactive web application built with **Python**, **Streamlit**, **SQLite**, and **Pandas** to help university students organize their subjects, manage assignment and exam deadlines, schedule study sessions, track progress, and receive personalized study recommendations.

## Features

- **Dashboard:** Displays today's tasks with quick completion checkboxes, upcoming deadlines, overdue alerts, total study hours, weekly progress bar, and AI study recommendations.
- **Subject Management:** Add, view, edit, and delete subjects with descriptions.
- **Task Management:** Create assignments, exams, and study tasks with subject links, deadlines, and priorities (`High`, `Medium`, `Low`), filter tasks, mark them completed, and highlight overdue tasks separately.
- **Study Schedule:** Schedule study blocks by date and time slot, log planned vs. actual minutes studied, and edit or delete sessions.
- **Progress Tracking & Reports:** View daily, weekly, and monthly study-hour charts, subject-wise task completion and study time, and manage study goals with completion progress bars.
- **AI Recommendations:** Rule-based recommendation engine that prioritizes tasks using deadlines, priority levels, logged subject study hours, and remaining goal hours.

## Technologies Used

- **Python** — Core programming language
- **Streamlit** — Web application interface
- **SQLite** — Local relational database (`database/study_planner.db`)
- **Pandas** — Data aggregation and reporting
- **Git & GitHub** — Version control and project hosting

## Project Structure

```text
AI-Study-Planner/
├── app.py
├── database.py
├── requirements.txt
├── .gitignore
├── README.md
├── pages/
│   ├── dashboard.py
│   ├── subjects.py
│   ├── tasks.py
│   ├── schedule.py
│   └── progress.py
├── ai/
│   └── recommendations.py
├── database/
│   └── study_planner.db
├── tests/
│   └── test_app.py
└── assets/
```

## Installation Instructions

1. **Clone the repository**
   ```bash
   git clone <YOUR_REPOSITORY_URL>
   cd AI-Study-Planner
   ```

2. **Create and activate a virtual environment**
   ```powershell
   python -m venv venv
   .\venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Run the application**
   ```bash
   streamlit run app.py
   ```

5. **Run the test suite**
   ```bash
   python -m unittest discover -s tests -v
   ```

## Screenshots

Save application screenshots in `assets/` and link them here:
- Dashboard overview (`assets/dashboard.png`)
- Task management & overdue alerts (`assets/tasks.png`)
- Progress reports (`assets/progress.png`)

## Future Improvements

- Train a **Scikit-learn** model on historical study sessions and task completion logs to predict completion likelihood and optimal study durations.
- Add calendar export (`.ics`) and deadline email/desktop reminders.
- Support Pomodoro timer integration directly on the Study Schedule page.
