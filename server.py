
import sqlite3
from pathlib import Path

from mcp.server import MCPServer

mcp = MCPServer("Student Management Server")

DB_PATH = Path(__file__).with_name("students.db")


# ---------------- DATABASE ----------------

def initialize_database():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                course TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL
            )
        """)


# ---------------- MCP TOOLS ----------------

@mcp.tool()
def add_student(name: str, course: str, email: str) -> str:
    """Add a new student to the database."""

    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                """
                INSERT INTO students (name, course, email)
                VALUES (?, ?, ?)
                """,
                (name, course, email)
            )

        return f"Student {name} added successfully."

    except sqlite3.IntegrityError:
        return "This email already exists."


@mcp.tool()
def get_students() -> list:
    """Get all students from the database."""

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, name, course, email FROM students"
        ).fetchall()

    return [dict(row) for row in rows]


@mcp.tool()
def search_student(student_id: int) -> dict:
    """Search for a student using their ID."""

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """
            SELECT id, name, course, email
            FROM students
            WHERE id = ?
            """,
            (student_id,)
        ).fetchone()

    if row is None:
        return {"message": "Student not found"}

    return dict(row)


@mcp.tool()
def count_students() -> str:
    """Get the total number of students."""

    with sqlite3.connect(DB_PATH) as conn:
        total = conn.execute(
            "SELECT COUNT(*) FROM students"
        ).fetchone()[0]

    return f"Total students: {total}"


# ---------------- MCP RESOURCES ----------------

@mcp.resource(
    "students://all",
    mime_type="application/json"
)
def all_students_resource() -> list:
    """Read all student records as a resource."""

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, name, course, email FROM students"
        ).fetchall()

    return [dict(row) for row in rows]


@mcp.resource(
    "students://summary",
    mime_type="application/json"
)
def student_summary_resource() -> dict:
    """Read total students and course-wise student counts."""

    with sqlite3.connect(DB_PATH) as conn:

        total = conn.execute(
            "SELECT COUNT(*) FROM students"
        ).fetchone()[0]

        rows = conn.execute("""
            SELECT course, COUNT(*) AS total
            FROM students
            GROUP BY course
        """).fetchall()

    course_summary = {
        row[0]: row[1] for row in rows
    }

    return {
        "total_students": total,
        "students_by_course": course_summary
    }


# ---------------- MCP PROMPTS ----------------

@mcp.prompt()
def student_summary(course: str) -> str:
    """Create instructions for summarizing students of a course."""

    return f"""
    Prepare a summary of students enrolled in {course}.

    Use the student data provided through MCP resources.

    Include:
    - Total number of students in this course
    - Student names
    - Student email addresses
    - A short course-wise summary

    Only use the available database information.
    Do not invent any student details.
    """


@mcp.prompt()
def student_report(student_name: str) -> str:
    """Create instructions for preparing an individual student report."""

    return f"""
    Prepare an individual student report for {student_name}.

    Use the student data provided through MCP resources.

    Include:
    - Student name
    - Student ID
    - Course
    - Email
    - A short report

    If the student is not found, clearly mention that.
    Never invent student information.
    """


# ---------------- SERVER START ----------------

initialize_database()

if __name__ == "__main__":
    mcp.run()
