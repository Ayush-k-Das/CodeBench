import subprocess
import tempfile
import time
from pathlib import Path


TIMEOUT_SECONDS = 2


def _compile_if_needed(language, source_code, workspace):
    if language == "python":
        source_path = workspace / "solution.py"
        source_path.write_text(source_code, encoding="utf-8")
        return ["python", str(source_path)], ""

    if language == "c":
        source_path = workspace / "solution.c"
        output_path = workspace / "solution.exe"
        source_path.write_text(source_code, encoding="utf-8")
        compile_result = subprocess.run(
            ["gcc", str(source_path), "-O2", "-o", str(output_path)],
            capture_output=True,
            text=True,
        )
        if compile_result.returncode != 0:
            return None, compile_result.stderr or compile_result.stdout
        return [str(output_path)], ""

    if language == "cpp":
        source_path = workspace / "solution.cpp"
        output_path = workspace / "solution.exe"
        source_path.write_text(source_code, encoding="utf-8")
        compile_result = subprocess.run(
            ["g++", str(source_path), "-O2", "-std=c++17", "-o", str(output_path)],
            capture_output=True,
            text=True,
        )
        if compile_result.returncode != 0:
            return None, compile_result.stderr or compile_result.stdout
        return [str(output_path)], ""

    if language == "java":
        source_path = workspace / "Main.java"
        source_path.write_text(source_code, encoding="utf-8")
        compile_result = subprocess.run(
            ["javac", str(source_path)],
            cwd=str(workspace),
            capture_output=True,
            text=True,
        )
        if compile_result.returncode != 0:
            return None, compile_result.stderr or compile_result.stdout
        return ["java", "-cp", str(workspace), "Main"], ""

    return None, "Unsupported language."


def judge_submission(problem, language, source_code):
    testcases = sorted(problem.testcases, key=lambda t: t.id)
    if not testcases:
        return {
            "status": "Error",
            "score": 0,
            "summary": "No testcases configured for this problem.",
            "results": [],
        }

    with tempfile.TemporaryDirectory(prefix="codebench_") as temp_dir:
        workspace = Path(temp_dir)
        run_cmd, compile_error = _compile_if_needed(language, source_code, workspace)
        if run_cmd is None:
            results = []
            for idx, case in enumerate(testcases, start=1):
                results.append(
                    {
                        "testcase_index": idx,
                        "passed": False,
                        "expected_output": case.expected_output,
                        "actual_output": "",
                        "error_message": f"Compilation failed:\n{compile_error}",
                        "runtime_ms": 0,
                    }
                )
            return {
                "status": "Compilation Error",
                "score": 0,
                "summary": "Compilation failed for the submitted code.",
                "results": results,
            }

        passed_count = 0
        results = []
        for idx, case in enumerate(testcases, start=1):
            started = time.perf_counter()
            try:
                proc = subprocess.run(
                    run_cmd,
                    input=case.input_data,
                    capture_output=True,
                    text=True,
                    timeout=TIMEOUT_SECONDS,
                )
                runtime_ms = int((time.perf_counter() - started) * 1000)
                actual_output = proc.stdout.strip()
                expected_output = case.expected_output.strip()
                passed = proc.returncode == 0 and actual_output == expected_output
                error_message = ""
                if proc.returncode != 0:
                    error_message = (proc.stderr or "Runtime error").strip()
                if passed:
                    passed_count += 1
                results.append(
                    {
                        "testcase_index": idx,
                        "passed": passed,
                        "expected_output": case.expected_output,
                        "actual_output": proc.stdout,
                        "error_message": error_message,
                        "runtime_ms": runtime_ms,
                    }
                )
            except subprocess.TimeoutExpired:
                results.append(
                    {
                        "testcase_index": idx,
                        "passed": False,
                        "expected_output": case.expected_output,
                        "actual_output": "",
                        "error_message": f"Time limit exceeded ({TIMEOUT_SECONDS}s).",
                        "runtime_ms": int(TIMEOUT_SECONDS * 1000),
                    }
                )

        total = len(testcases)
        score = int((passed_count / total) * 100) if total else 0
        status = "Accepted" if passed_count == total else "Wrong Answer"
        summary = f"Passed {passed_count}/{total} testcases."
        return {"status": status, "score": score, "summary": summary, "results": results}
