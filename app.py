from flask import Flask, render_template, request, redirect
import os
import psycopg

from psycopg.rows import dict_row
from psycopg import IsolationLevel


app = Flask(__name__)


def get_db_connection():
    conn = psycopg.connect(
        os.environ["DATABASE_URL"],
        row_factory=dict_row
    )

    # Explicit transaction isolation choice for Stage 3.
    conn.isolation_level = IsolationLevel.READ_COMMITTED

    return conn


@app.route("/")
def home():

    conn = get_db_connection()

    subjects = conn.execute("""
        SELECT *
        FROM Subjects
        ORDER BY name
    """).fetchall()

    sessions = conn.execute("""
        SELECT
            StudySessions.session_id,
            Subjects.name AS subject_name,
            StudySessions.study_date,
            StudySessions.duration,
            StudySessions.productivity_rating,
            StudySessions.notes
        FROM StudySessions
        JOIN Subjects
            ON StudySessions.subject_id = Subjects.subject_id
        ORDER BY StudySessions.study_date DESC
    """).fetchall()

    conn.close()

    return render_template(
        "index.html",
        subjects=subjects,
        sessions=sessions
    )


@app.route("/add", methods=["POST"])
def add_session():

    subject_id = request.form["subject_id"]
    study_date = request.form["study_date"]
    duration = int(request.form["duration"])
    productivity_rating = int(request.form["productivity_rating"])
    notes = request.form["notes"]

    conn = get_db_connection()

    try:
        conn.execute("""
            INSERT INTO StudySessions
            (subject_id, study_date, duration,
             productivity_rating, notes)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            subject_id,
            study_date,
            duration,
            productivity_rating,
            notes
        ))

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

    return redirect("/")


@app.route("/edit/<int:session_id>", methods=["GET", "POST"])
def edit_session(session_id):

    conn = get_db_connection()

    session = conn.execute("""
        SELECT *
        FROM StudySessions
        WHERE session_id = %s
    """, (session_id,)).fetchone()

    subjects = conn.execute("""
        SELECT *
        FROM Subjects
        ORDER BY name
    """).fetchall()

    if request.method == "POST":

        subject_id = request.form["subject_id"]
        study_date = request.form["study_date"]
        duration = int(request.form["duration"])
        productivity_rating = int(
            request.form["productivity_rating"]
        )
        notes = request.form["notes"]

        try:
            conn.execute("""
                UPDATE StudySessions
                SET subject_id = %s,
                    study_date = %s,
                    duration = %s,
                    productivity_rating = %s,
                    notes = %s
                WHERE session_id = %s
            """, (
                subject_id,
                study_date,
                duration,
                productivity_rating,
                notes,
                session_id
            ))

            conn.commit()

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()

        return redirect("/")

    conn.close()

    return render_template(
        "edit.html",
        session=session,
        subjects=subjects
    )


@app.route("/delete/<int:session_id>", methods=["POST"])
def delete_session(session_id):

    conn = get_db_connection()

    try:
        conn.execute("""
            DELETE FROM StudySessions
            WHERE session_id = %s
        """, (session_id,))

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

    return redirect("/")


@app.route("/report")
def report():

    conn = get_db_connection()

    subjects = conn.execute("""
        SELECT *
        FROM Subjects
        ORDER BY name
    """).fetchall()

    subject_id = request.args.get("subject_id", "")
    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")
    min_duration = request.args.get("min_duration", "")

    query = """
        SELECT
            StudySessions.session_id,
            Subjects.name AS subject_name,
            StudySessions.study_date,
            StudySessions.duration,
            StudySessions.productivity_rating,
            StudySessions.notes
        FROM StudySessions
        JOIN Subjects
            ON StudySessions.subject_id = Subjects.subject_id
        WHERE 1 = 1
    """

    parameters = []

    if subject_id:
        query += " AND StudySessions.subject_id = %s"
        parameters.append(subject_id)

    if start_date:
        query += " AND StudySessions.study_date >= %s"
        parameters.append(start_date)

    if end_date:
        query += " AND StudySessions.study_date <= %s"
        parameters.append(end_date)

    if min_duration:
        query += " AND StudySessions.duration >= %s"
        parameters.append(int(min_duration))

    query += " ORDER BY StudySessions.study_date DESC"

    sessions = conn.execute(
        query,
        parameters
    ).fetchall()

    conn.close()

    total_sessions = len(sessions)

    total_duration = sum(
        session["duration"]
        for session in sessions
    )

    if total_sessions > 0:
        average_rating = sum(
            session["productivity_rating"]
            for session in sessions
        ) / total_sessions
    else:
        average_rating = None

    return render_template(
        "report.html",
        subjects=subjects,
        sessions=sessions,
        selected_subject=subject_id,
        start_date=start_date,
        end_date=end_date,
        min_duration=min_duration,
        total_sessions=total_sessions,
        total_duration=total_duration,
        average_rating=average_rating
    )


if __name__ == "__main__":
    app.run(debug=True)
