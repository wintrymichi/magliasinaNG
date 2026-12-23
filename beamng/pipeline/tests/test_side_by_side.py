"""side_by_side.py: chains at the same time, a failure stops the rest and gives the exit code."""
import os
import subprocess
import sys
import time

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "side_by_side.py")


def _run(tmp_path, scripts, *chains):
    for name, code in scripts.items():
        (tmp_path / name).write_text(code)
    t = time.time()
    r = subprocess.run([sys.executable, SCRIPT, *chains], cwd=tmp_path, capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout, time.time() - t


def test_chains_run_in_order_and_together(tmp_path):
    code, out, _ = _run(tmp_path, {
        "a.py": "open('a', 'w').write('1'); print('hello')",
        "b.py": "import os; assert os.path.exists('a')",
        # c and d wait for each other: they end only when they run at the same time
        "c.py": "import os, time\nopen('c', 'w')\nwhile not os.path.exists('d'): time.sleep(0.02)",
        "d.py": "import os, time\nopen('d', 'w')\nwhile not os.path.exists('c'): time.sleep(0.02)"},
        "a.py b.py", "c.py", "d.py")
    assert code == 0
    assert "[a] hello" in out and "[b] done" in out


def test_a_failure_stops_the_others(tmp_path):
    code, out, t = _run(tmp_path, {"bad.py": "import sys; sys.exit(3)", "slow.py": "import time; time.sleep(50)",
                                   "never.py": "open('never', 'w')"}, "bad.py never.py", "slow.py")
    assert code == 3 and t < 20
    assert "FAILED in bad.py" in out
    assert not (tmp_path / "never").exists()
