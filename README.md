# codeBench 

`codeBench` is a coding challenge platform where:
- Admins create coding problems with test cases
- Users submit code in Python/C/C++/Java
- The judge compiles/runs submissions against problem test cases
- Scores and verdicts are generated automatically

## Features

- Authentication (register/login/logout)
- Role-based access (admin vs user)
- Problem management for admins
- Submission tracking per user
- Auto evaluation with per-testcase details and score

## Quick Start

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Initialize database and default admin:

```bash
flask --app app.py init-db
```

Default admin credentials:
- Username: `admin`
- Password: `admin123`

3. Run:

```bash
flask --app app.py run
```

Open http://127.0.0.1:5000

## Notes

- This project uses local `subprocess` execution and is **not sandboxed** for hostile code.
- For production, run submissions in a hardened sandbox/container with strict resource limits.
