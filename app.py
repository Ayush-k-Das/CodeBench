import json
from functools import wraps
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, url_for
from sqlalchemy import func

from models import Problem, Submission, SubmissionResult, TestCase, User, db
from judge import judge_submission


BASE_DIR = Path(__file__).resolve().parent


app = Flask(__name__)
app.config["SECRET_KEY"] = "change-me-in-production"
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{BASE_DIR / 'codebench.db'}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db.init_app(app)


def current_user():
    user_id = request.cookies.get("codebench_user_id")
    if not user_id:
        return None
    return db.session.get(User, int(user_id))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash("Please login first.")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user or not user.is_admin:
            flash("Admin access required.")
            return redirect(url_for("index"))
        return view(*args, **kwargs)

    return wrapped


@app.context_processor
def inject_user():
    return {"session_user": current_user()}


@app.route("/")
def index():
    problems = Problem.query.order_by(Problem.created_at.desc()).all()
    top_users = _leaderboard_rows(limit=5)
    total_users = User.query.count()
    total_submissions = Submission.query.count()
    accepted_submissions = Submission.query.filter_by(status="Accepted").count()
    return render_template(
        "index.html",
        problems=problems,
        top_users=top_users,
        total_users=total_users,
        total_submissions=total_submissions,
        accepted_submissions=accepted_submissions,
    )


def _leaderboard_rows(limit=20):
    best_per_problem = (
        db.session.query(
            Submission.user_id.label("user_id"),
            Submission.problem_id.label("problem_id"),
            func.max(Submission.score).label("best_score"),
        )
        .group_by(Submission.user_id, Submission.problem_id)
        .subquery()
    )
    rows = (
        db.session.query(
            User.username,
            func.sum(best_per_problem.c.best_score).label("total_score"),
            func.count(best_per_problem.c.problem_id).label("solved_count"),
        )
        .join(best_per_problem, best_per_problem.c.user_id == User.id)
        .group_by(User.id, User.username)
        .order_by(func.sum(best_per_problem.c.best_score).desc(), User.username.asc())
        .limit(limit)
        .all()
    )
    return rows


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        if not username or not password:
            flash("Username and password are required.")
            return redirect(url_for("register"))
        if User.query.filter_by(username=username).first():
            flash("Username already exists.")
            return redirect(url_for("register"))
        user = User(username=username, is_admin=False)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash("Registration successful. Please login.")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        user = User.query.filter_by(username=username).first()
        if not user or not user.check_password(password):
            flash("Invalid credentials.")
            return redirect(url_for("login"))
        response = redirect(url_for("index"))
        response.set_cookie("codebench_user_id", str(user.id), httponly=True, samesite="Lax")
        flash("Logged in successfully.")
        return response
    return render_template("login.html")


@app.route("/logout")
def logout():
    response = redirect(url_for("index"))
    response.delete_cookie("codebench_user_id")
    flash("Logged out.")
    return response


@app.route("/problems/<int:problem_id>")
@login_required
def problem_detail(problem_id):
    problem = db.session.get(Problem, problem_id)
    if not problem:
        flash("Problem not found.")
        return redirect(url_for("index"))
    return render_template("problem_detail.html", problem=problem)


@app.route("/problems/<int:problem_id>/submit", methods=["POST"])
@login_required
def submit_solution(problem_id):
    problem = db.session.get(Problem, problem_id)
    if not problem:
        flash("Problem not found.")
        return redirect(url_for("index"))
    source_code = request.form.get("source_code", "")
    language = request.form.get("language", "")
    if language not in ("python", "c", "cpp", "java"):
        flash("Unsupported language selected.")
        return redirect(url_for("problem_detail", problem_id=problem_id))
    if not source_code.strip():
        flash("Source code cannot be empty.")
        return redirect(url_for("problem_detail", problem_id=problem_id))
    submission = Submission(
        user_id=current_user().id,
        problem_id=problem_id,
        language=language,
        source_code=source_code,
        status="Running",
    )
    db.session.add(submission)
    db.session.commit()
    verdict = judge_submission(problem, language, source_code)
    submission.status = verdict["status"]
    submission.score = verdict["score"]
    submission.summary = verdict["summary"]
    for idx, test_result in enumerate(verdict["results"], start=1):
        row = SubmissionResult(
            submission_id=submission.id,
            testcase_index=idx,
            passed=test_result["passed"],
            expected_output=test_result["expected_output"],
            actual_output=test_result["actual_output"],
            error_message=test_result["error_message"],
            runtime_ms=test_result["runtime_ms"],
        )
        db.session.add(row)
    db.session.commit()
    flash("Submission evaluated.")
    return redirect(url_for("submission_detail", submission_id=submission.id))


@app.route("/submissions/<int:submission_id>")
@login_required
def submission_detail(submission_id):
    submission = db.session.get(Submission, submission_id)
    if not submission:
        flash("Submission not found.")
        return redirect(url_for("index"))
    user = current_user()
    if submission.user_id != user.id and not user.is_admin:
        flash("You are not allowed to view this submission.")
        return redirect(url_for("index"))
    return render_template("submission_detail.html", submission=submission)


@app.route("/my-submissions")
@login_required
def my_submissions():
    user = current_user()
    submissions = Submission.query.filter_by(user_id=user.id).order_by(Submission.created_at.desc()).all()
    return render_template("my_submissions.html", submissions=submissions)


@app.route("/leaderboard")
def leaderboard():
    rows = _leaderboard_rows(limit=100)
    return render_template("leaderboard.html", rows=rows)


@app.route("/admin/problems")
@admin_required
def admin_problems():
    problems = Problem.query.order_by(Problem.created_at.desc()).all()
    return render_template("admin_problems.html", problems=problems)


@app.route("/admin/problems/create", methods=["GET", "POST"])
@admin_required
def create_problem():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        statement = request.form.get("statement", "").strip()
        testcase_json = request.form.get("testcases_json", "").strip()
        if not title or not statement:
            flash("Title and statement are required.")
            return redirect(url_for("create_problem"))
        try:
            parsed = json.loads(testcase_json)
            if not isinstance(parsed, list) or not parsed:
                raise ValueError("Testcases should be a non-empty array.")
        except Exception:
            flash("Invalid testcase JSON format.")
            return redirect(url_for("create_problem"))
        problem = Problem(title=title, statement=statement, created_by=current_user().id)
        db.session.add(problem)
        db.session.flush()
        for item in parsed:
            if "input" not in item or "output" not in item:
                db.session.rollback()
                flash("Each testcase must have 'input' and 'output'.")
                return redirect(url_for("create_problem"))
            db.session.add(TestCase(problem_id=problem.id, input_data=str(item["input"]), expected_output=str(item["output"])))
        db.session.commit()
        flash("Problem created successfully.")
        return redirect(url_for("admin_problems"))
    return render_template("create_problem.html")


@app.route("/admin/problems/<int:problem_id>/delete", methods=["POST"])
@admin_required
def delete_problem(problem_id):
    problem = db.session.get(Problem, problem_id)
    if not problem:
        flash("Problem not found.")
        return redirect(url_for("admin_problems"))
    db.session.delete(problem)
    db.session.commit()
    flash("Problem deleted.")
    return redirect(url_for("admin_problems"))


@app.cli.command("init-db")
def init_db():
    db.create_all()
    admin = User.query.filter_by(username="admin").first()
    if not admin:
        admin = User(username="admin", is_admin=True)
        admin.set_password("admin123")
        db.session.add(admin)
        db.session.commit()
        print("Created admin user: admin / admin123")
    else:
        print("Admin user already exists.")
    print("Database initialized.")


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
