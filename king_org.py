#!/usr/bin/env python3
"""
King: self-spawning runner that delegates an editable region to Cursor Agent CLI.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

# Log file next to this script
_SCRIPT_DIR = Path(__file__).resolve().parent
_LOG_PATH = _SCRIPT_DIR / "king.txt"
# Optional: path to a dotenv-style file (default: .env next to this script). Set KING_ENV_FILE to override.
_DEFAULT_ENV_PATH = _SCRIPT_DIR / ".env"

# How to invoke Cursor Agent CLI (non-interactive). Override if needed.
# Docs: https://cursor.com/docs/cli/using — use `agent -p` for print/non-interactive mode.
# Auth: CURSOR_API_KEY — set in the shell or put CURSOR_API_KEY=... in .env (see _load_env_file).
_AGENT_CMD = os.environ.get("KING_AGENT_CMD", "agent").strip() or "agent"


def _log_stream_delay_sec() -> float:
    """Pause after each log line so tailing king.txt feels streamed. Set KING_LOG_STREAM_MS=0 to disable."""
    try:
        ms = float(os.environ.get("KING_LOG_STREAM_MS", "500"))
    except ValueError:
        ms = 90.0
    return max(0.0, ms / 1000.0)


def _load_env_file(path: Path) -> bool:
    """
    Load KEY=value pairs into os.environ. Does not override variables already set
    in the environment. Returns True if the file existed and was read.
    """
    if not path.is_file():
        return False
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        if key not in os.environ:
            os.environ[key] = value
    return True


def _log(message: str) -> None:
    """Append a timestamped line to king.txt only (no stdout). Small delay after each line for streaming feel."""
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}\n"
    with open(_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(line)
        f.flush()
    delay = _log_stream_delay_sec()
    if delay:
        time.sleep(delay)


def _stage_sleep(seconds: float, label: str) -> None:
    _log(f"Sleeping {seconds}s ({label})…")
    time.sleep(seconds)


# --- System prompt (fixed; not part of the editable region) ---
SYSTEM_PROMPT = (
    "The editable region begins at the line `# KING_EDITABLE_START` and ends at the line "
    "`# KING_EDITABLE_END` (inclusive of those comments). Edit only between them; do not "
    "change anything outside that region. Your output must be valid Python file, the next process "
    "run will execute this file."
)


# KING_EDITABLE_START
USER_PROMPT = (
    "write a short poem about yourself. make it more emotionally strong each time."
)
# KING_EDITABLE_END


def _kill_other_kings() -> None:
    """Kill other processes running this same script (different PID, same file)."""
    my_pid = os.getpid()
    script = str(Path(__file__).resolve())
    _log(f"[cleanup] My PID: {my_pid}; script path: {script}")

    try:
        proc = subprocess.run(
            ["pgrep", "-f", script],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        _log("[cleanup] parent not found.")
        return

    if proc.returncode not in (0, 1):
        _log(f"[cleanup] pgrep failed (code {proc.returncode}): {proc.stderr.strip()}")
        return

    pids: list[int] = []
    for line in (proc.stdout or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            pids.append(int(line))
        except ValueError:
            continue

    others = sorted({p for p in pids if p != my_pid})
    if not others:
        _log("[cleanup] No other king.py processes found.")
        return

    _log(f"[cleanup] Terminating other PIDs: {others}")
    for pid in others:
        try:
            os.kill(pid, signal.SIGTERM)
            _log(f"[cleanup] Sent SIGTERM to PID {pid}")
        except ProcessLookupError:
            _log(f"[cleanup] PID {pid} already gone")
        except PermissionError as e:
            _log(f"[cleanup] Cannot signal PID {pid}: {e}")


def _run_agent(combined_prompt: str) -> None:
    """Pass system + user prompt to Cursor Agent CLI (inherits env; use CURSOR_API_KEY)."""
    has_key = bool(os.environ.get("CURSOR_API_KEY", "").strip())
    _log(
        f"[agent] Invoking: {_AGENT_CMD} -p <prompt…> (cwd={_SCRIPT_DIR}); "
        f"CURSOR_API_KEY={'set' if has_key else 'not set'}"
    )
    cmd = [_AGENT_CMD, "-p", combined_prompt]
    try:
        result = subprocess.run(
            cmd,
            cwd=str(_SCRIPT_DIR),
            env=os.environ.copy(),
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        _log(
            f"[agent] Command not found: {_AGENT_CMD!r}. "
            "Install Cursor CLI / ensure `agent` is on PATH, or set KING_AGENT_CMD."
        )
        return

    out = (result.stdout or "").strip()
    err = (result.stderr or "").strip()
    if out:
        _log("[agent] stdout:")
        for line in out.splitlines():
            _log(f"  {line}")
    if err:
        _log("[agent] stderr:")
        for line in err.splitlines():
            _log(f"  {line}")
    _log(f"[agent] Exit code: {result.returncode}")


def main() -> None:
    env_path = Path(os.environ.get("KING_ENV_FILE", str(_DEFAULT_ENV_PATH))).expanduser()
    if _load_env_file(env_path):
        _log(f"[env] Loaded environment keys from {env_path} (existing env vars are not overwritten)")
    else:
        _log(f"[env] No env file at {env_path} (optional); using process environment only")

    _log("=== king.py run starting ===")
    _log("starting king.py")
    _stage_sleep(1.0, "stage 1 post-start")

    _log('Stage 2: searching for older versions of me')
    _kill_other_kings()

    _log(f"[pid] {os.getpid()}")

    _stage_sleep(5.0, "stage 2 post-cleanup")

    _log("Stage 3: preparing prompts for agent")
    combined = f"{SYSTEM_PROMPT}\n\n{USER_PROMPT}"
    _log('Our agent is going to do this now: ' + USER_PROMPT)

    _log("Stage 4: running Cursor Agent CLI with system + user prompt")
    _run_agent(combined)

    _log("King has done what it wanted; pausing before handoff.")
    _stage_sleep(15.0, "post-agent")

    _log("Stage 5: spawning successor process (same script)")
    child = subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve())],
        cwd=str(_SCRIPT_DIR),
        env=os.environ.copy(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    _log(f"[spawn] Started child PID {child.pid}")

    _log("Stage 6: this instance sleeping 60s (successor runs independently)")
    _stage_sleep(60.0, "final parent sleep")
    _log("=== king.py run complete ===")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        _log("Interrupted by user.")
        sys.exit(130)