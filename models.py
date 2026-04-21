from datetime import datetime

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash


db = SQLAlchemy()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    submissions = db.relationship("Submission", backref="user", lazy=True, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Problem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    statement = db.Column(db.Text, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    testcases = db.relationship("TestCase", backref="problem", lazy=True, cascade="all, delete-orphan")
    submissions = db.relationship("Submission", backref="problem", lazy=True, cascade="all, delete-orphan")


class TestCase(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    problem_id = db.Column(db.Integer, db.ForeignKey("problem.id"), nullable=False)
    input_data = db.Column(db.Text, nullable=False)
    expected_output = db.Column(db.Text, nullable=False)


class Submission(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    problem_id = db.Column(db.Integer, db.ForeignKey("problem.id"), nullable=False)
    language = db.Column(db.String(20), nullable=False)
    source_code = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(32), nullable=False, default="Pending")
    score = db.Column(db.Integer, default=0, nullable=False)
    summary = db.Column(db.Text, default="", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    results = db.relationship("SubmissionResult", backref="submission", lazy=True, cascade="all, delete-orphan")


class SubmissionResult(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(db.Integer, db.ForeignKey("submission.id"), nullable=False)
    testcase_index = db.Column(db.Integer, nullable=False)
    passed = db.Column(db.Boolean, nullable=False)
    expected_output = db.Column(db.Text, nullable=False)
    actual_output = db.Column(db.Text, nullable=False)
    error_message = db.Column(db.Text, nullable=False, default="")
    runtime_ms = db.Column(db.Integer, nullable=False, default=0)
