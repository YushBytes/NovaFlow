"""NovaFlow demo sessions: the isolated, production-mode demo stack (ADR 0029).

    python scripts/demo_session.py local [--guest] [--minutes N] [--fresh]
        Start the demo stack behind its proxy on http://localhost:8080 only.
        Nothing leaves this machine. For review and verification.
        --guest also opens the limited live demo at /demo (ADR 0034).

    python scripts/demo_session.py start --allow-email you@example.com \
        [--allow-email other@example.com ...] [--hours 2] [--fresh] --confirm-public
        A REMOTE session: the same stack through a Cloudflare Quick Tunnel that
        requires an emailed one-time PIN (cloudflared --allowed-mail), then the
        app's own sign-in. Ends at the time limit, on Ctrl+C, or on `stop`.

    python scripts/demo_session.py invite you@example.com    # a sign-up link
    python scripts/demo_session.py recover you@example.com   # a new-password link
    python scripts/demo_session.py status
    python scripts/demo_session.py stop [--wipe]     # emergency stop

Fail-closed:
- No remote session without --confirm-public, at least one exact email
  address, a cloudflared that is new enough AND whose own help lists
  --allowed-mail, a passing production preflight, and only the loopback
  proxy published.
- After the tunnel starts, an anonymous request must NOT reach the app;
  otherwise the tunnel is killed at once.
- Shutdown always stops the tunnel first, then the stack.

The demo uses its own Compose project (`novaflow-demo`), volumes and
secrets (.env.demo), so it never sees the main stack's accounts or media.
Secrets are never printed.
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT = "novaflow-demo"
ENV_FILE = ".env.demo"
STATE = ROOT / ".demo-session.json"
PORT = int(os.getenv("DEMO_PORT", "8080"))
LOCAL = f"http://127.0.0.1:{PORT}"
LOCAL_ORIGIN = f"http://localhost:{PORT}"
MIN_CLOUDFLARED = (2026, 9, 2)
MAX_HOURS = 8
PATH_KEYS = ("NOVAFLOW_MODELS_DIR", "NOVAFLOW_HF_SEED")  # paths, not secrets

# The live demo without accounts (ADR 0034): off unless --guest is given, and
# always with smaller uploads and clips than an invited account gets.
GUEST_LIMITS = {"DEMO_GUEST": "true", "DEMO_MAX_UPLOAD_BYTES": str(30 * 1024 * 1024),
                "DEMO_MAX_VIDEO_SECONDS": "15"}
GUEST = False

assert PROJECT != "novaflow", "the demo must never use the main stack's project"


class DemoError(RuntimeError):
    pass


# --- pure helpers (unit-tested) ------------------------------------------------

EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$")
HOSTNAME = re.compile(r"https://([a-z0-9-]+)\.trycloudflare\.com")


def parse_version(text: str) -> tuple[int, int, int] | None:
    match = re.search(r"(\d{4})\.(\d{1,2})\.(\d{1,3})", text or "")
    return tuple(int(part) for part in match.groups()) if match else None


def valid_email(value: str) -> bool:
    """Exact addresses only: no wildcards, so access is per person."""
    return len(value) <= 254 and bool(EMAIL.match(value))


def tunnel_hostname(line: str) -> str | None:
    match = HOSTNAME.search(line or "")
    return f"https://{match.group(1)}.trycloudflare.com" if match else None


def gate_state(status: int, body: str) -> str:
    """'open' if an anonymous request reached the app, 'closed' if a gate
    answered, 'unknown' if the tunnel is not serving yet."""
    if status == 200 and ("NovaFlow" in body or "__next" in body):
        return "open"
    if status in (301, 302, 303, 307, 308, 401, 403):
        return "closed"
    if status == 200 and "cloudflare" in body.lower():
        return "closed"
    return "unknown"


def exposed_ports(ps_rows: list[dict]) -> list[str]:
    """Every published port that is not the proxy on loopback."""
    bad = []
    for row in ps_rows:
        for pub in row.get("Publishers") or []:
            if not pub.get("PublishedPort"):
                continue
            if row.get("Service") != "proxy" or pub.get("URL") not in ("127.0.0.1", "::1"):
                bad.append(f"{row.get('Service')} {pub.get('URL')}:{pub.get('PublishedPort')}")
    return bad


# --- stack ------------------------------------------------------------------

def _paths_from_main_env() -> dict:
    found = {}
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if "=" in line and line.split("=", 1)[0].strip() in PATH_KEYS:
                key, value = line.split("=", 1)
                found[key.strip()] = value.strip()
    return found


def _env(origin: str) -> dict:
    env = {**os.environ, **_paths_from_main_env(), "DEMO_ORIGIN": origin, "DEMO_PORT": str(PORT)}
    if GUEST:
        env.update(GUEST_LIMITS)
        if origin == LOCAL_ORIGIN:  # everyone on this computer has one address
            env["DEMO_GUEST_PER_CLIENT"] = "20"
    return env


def compose(*args: str, origin: str = LOCAL_ORIGIN, check: bool = True, capture: bool = False):
    cmd = ["docker", "compose", "-p", PROJECT, "--env-file", ENV_FILE,
           "-f", "compose.yaml", "-f", "compose.demo.yaml", *args]
    return subprocess.run(cmd, cwd=ROOT, env=_env(origin), check=check, text=True,
                          capture_output=capture)


def ensure_secrets() -> None:
    subprocess.run([sys.executable, str(ROOT / "scripts" / "init_local_env.py"), "--env-file", ENV_FILE],
                   check=True)


def preflight(origin: str) -> None:
    """The production preflight, inside the API image with the API's own
    environment. Not on this computer: a visitor has Docker and Python, not
    the backend's packages."""
    result = compose("run", "--rm", "--no-deps", "-T", "-v",
                     f"{(ROOT / 'scripts' / 'preflight.py').as_posix()}:/app/preflight.py:ro",
                     "api", "python", "/app/preflight.py", origin=origin, check=False, capture=True)
    print(result.stdout.strip())
    if result.returncode != 0 or "NOVAFLOW_ENV=production" not in result.stdout:
        if not result.stdout.strip():  # it never ran: say why (it prints no values)
            print(result.stderr.strip()[-600:], file=sys.stderr)
        raise DemoError("production preflight refused the demo configuration")


def check_exposure() -> None:
    out = compose("ps", "--format", "json", capture=True).stdout.strip()
    rows = [json.loads(line) for line in out.splitlines() if line.strip()] if not out.startswith("[") else json.loads(out)
    bad = exposed_ports(rows)
    if bad:
        raise DemoError(f"refusing: services published beyond the loopback proxy: {bad}")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def fetch(url: str, timeout: float) -> tuple[int, str]:
    """Status and text of a GET. Standard library only: this script must run on
    a computer that has just Docker and Python. Redirects are not followed."""
    try:
        with urllib.request.build_opener(_NoRedirect).open(url, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")


def wait_ready(timeout: float = 600) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            ready, body = fetch(f"{LOCAL}/api/health/ready", 5)
            page, _ = fetch(f"{LOCAL}/", 10)
            if ready == 200 and all(c["ok"] for c in json.loads(body)["checks"]) and page == 200:
                return
        except Exception:
            pass
        time.sleep(3)
    raise DemoError("the demo stack did not become ready")


def bring_up(origin: str, fresh: bool) -> None:
    from build_context import stage  # same directory

    ensure_secrets()
    os.environ["NOVAFLOW_BUILD_ROOT"] = stage().as_posix()
    if fresh:
        compose("down", "-v", "--remove-orphans", check=False)
    compose("build", origin=origin)
    preflight(origin)
    compose("up", "-d", origin=origin)
    check_exposure()
    wait_ready()


# --- tunnel -----------------------------------------------------------------

def cloudflared_binary() -> str:
    binary = shutil.which("cloudflared")
    if not binary:
        raise DemoError("cloudflared is not installed; no remote session is possible")
    version = parse_version(subprocess.run([binary, "--version"], capture_output=True, text=True).stdout)
    if not version or version < MIN_CLOUDFLARED:
        raise DemoError(f"cloudflared {version} is older than {MIN_CLOUDFLARED}, which "
                        "--allowed-mail requires")
    helptext = subprocess.run([binary, "tunnel", "--help"], capture_output=True, text=True)
    if "allowed-mail" not in (helptext.stdout + helptext.stderr):
        raise DemoError("this cloudflared does not list --allowed-mail; refusing an unrestricted tunnel")
    return binary


def start_tunnel(binary: str, emails: list[str]) -> tuple[subprocess.Popen, str]:
    args = [binary, "tunnel", "--no-autoupdate", "--url", LOCAL]
    for email in emails:
        args += ["--allowed-mail", email]
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    lines: queue.Queue[str] = queue.Queue()
    threading.Thread(target=lambda: [lines.put(l) for l in proc.stdout], daemon=True).start()
    host, deadline = None, time.time() + 90
    while host is None and time.time() < deadline and proc.poll() is None:
        try:
            host = tunnel_hostname(lines.get(timeout=1))
        except queue.Empty:
            pass
    if host is None:
        stop_process(proc)
        raise DemoError("the tunnel did not report a hostname")
    deadline = time.time() + 120
    while time.time() < deadline:
        try:
            status, body = fetch(host + "/", 10)
            state = gate_state(status, body[:20000])
        except Exception:
            state = "unknown"
        if state == "open":
            stop_process(proc)
            raise DemoError("an anonymous request reached the app: the tunnel was killed")
        if state == "closed":
            return proc, host
        time.sleep(3)
    stop_process(proc)
    raise DemoError("could not confirm the email gate; the tunnel was killed")


def stop_process(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


def kill_pid(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    else:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass


# --- commands -----------------------------------------------------------------

def write_state(**fields) -> None:
    STATE.write_text(json.dumps(fields, indent=1), encoding="utf-8")


def shutdown(proc: subprocess.Popen | None, wipe: bool) -> None:
    stop_process(proc)  # the tunnel first: nothing is reachable from outside after this
    compose("down", "-v") if wipe else compose("stop", check=False)
    STATE.unlink(missing_ok=True)
    print("demo stopped" + (" and its data wiped" if wipe else "; demo data kept"))


def run_until(deadline: datetime, proc: subprocess.Popen | None) -> str:
    while datetime.now(timezone.utc) < deadline:
        if proc is not None and proc.poll() is not None:
            return "the tunnel exited"
        if not STATE.exists():
            return "a stop was requested"
        time.sleep(5)
    return "the time limit was reached"


def cmd_local(args) -> int:
    bring_up(LOCAL_ORIGIN, args.fresh)
    expires = datetime.now(timezone.utc) + timedelta(minutes=args.minutes) if args.minutes else None
    write_state(kind="local", url=LOCAL_ORIGIN, started=datetime.now(timezone.utc).isoformat(),
                expires=expires.isoformat() if expires else None)
    print(f"demo stack ready (local only): {LOCAL_ORIGIN}")
    if expires is None:
        print("stop it with: python scripts/demo_session.py stop")
        return 0
    try:
        reason = run_until(expires, None)
    except KeyboardInterrupt:
        reason = "interrupted"
    print(f"ending: {reason}")
    shutdown(None, wipe=False)
    return 0


def cmd_start(args) -> int:
    if not args.confirm_public:
        raise DemoError("a remote session needs --confirm-public")
    emails = sorted(set(args.allow_email or []))
    if not emails or not all(valid_email(e) for e in emails):
        raise DemoError("give at least one exact --allow-email address (no wildcards)")
    if not 0 < args.hours <= MAX_HOURS:
        raise DemoError(f"--hours must be between 0 and {MAX_HOURS}")
    binary = cloudflared_binary()
    bring_up(LOCAL_ORIGIN, args.fresh)
    proc = None
    try:
        proc, host = start_tunnel(binary, emails)
        # Now the browser-facing origin is the tunnel's: the Origin guard,
        # CORS and the upload endpoint must name it exactly.
        preflight(host)
        compose("up", "-d", "api", "worker", origin=host)
        wait_ready()
        expires = datetime.now(timezone.utc) + timedelta(hours=args.hours)
        write_state(kind="remote", url=host, pid=proc.pid, allowed=len(emails),
                    started=datetime.now(timezone.utc).isoformat(), expires=expires.isoformat())
        print(f"REMOTE demo live until {expires:%Y-%m-%d %H:%M} UTC: {host}")
        print(f"access: email one-time PIN for {len(emails)} address(es), then NovaFlow sign-in")
        for email in emails:
            try:
                print(f"  {email}: {account_link('invite', email, origin=host)}")
            except DemoError as exc:
                print(f"  {email}: {exc}")
        reason = run_until(expires, proc)
        print(f"ending: {reason}")
    except KeyboardInterrupt:
        print("ending: interrupted")
    finally:
        shutdown(proc, wipe=args.wipe_on_exit)
    return 0


def account_link(command: str, email: str, *extra: str, origin: str = LOCAL_ORIGIN) -> str:
    """A single-use link from backend/account_tokens.py, run inside the demo API."""
    result = compose("exec", "-T", "api", "python", "account_tokens.py", command, email, *extra,
                     origin=origin, check=False, capture=True)
    if result.returncode:
        raise DemoError(result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "no link was issued")
    return result.stdout.strip()


def cmd_account(args) -> int:
    print(account_link(args.command, args.email, *(["--token-only"] if args.token_only else [])))
    return 0


def cmd_status(_args) -> int:
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else None
    print("session:", json.dumps(state) if state else "none")
    try:
        ready, _ = fetch(f"{LOCAL}/api/health/ready", 5)
        workers = json.loads(fetch(f"{LOCAL}/api/health/worker", 5)[1])
        print(f"stack: ready={ready == 200} live_workers={workers.get('live_workers')}")
    except Exception:
        print("stack: not reachable")
    return 0


def cmd_stop(args) -> int:
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    if state.get("pid"):
        kill_pid(int(state["pid"]))  # the tunnel first
    STATE.unlink(missing_ok=True)
    compose("down", "-v") if args.wipe else compose("stop", check=False)
    print("demo stopped" + (" and its data wiped" if args.wipe else ""))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    local = sub.add_parser("local")
    local.add_argument("--minutes", type=int, default=0)
    local.add_argument("--fresh", action="store_true", help="wipe the demo data first")
    start = sub.add_parser("start")
    start.add_argument("--allow-email", action="append")
    start.add_argument("--hours", type=float, default=2)
    start.add_argument("--fresh", action="store_true")
    start.add_argument("--wipe-on-exit", action="store_true")
    start.add_argument("--confirm-public", action="store_true")
    for command in (local, start):
        command.add_argument("--guest", action="store_true",
                             help="offer the limited live demo at /demo, without an account")
    for name in ("invite", "recover"):
        account = sub.add_parser(name)
        account.add_argument("email")
        account.add_argument("--token-only", action="store_true")
    sub.add_parser("status")
    stop = sub.add_parser("stop")
    stop.add_argument("--wipe", action="store_true")
    args = parser.parse_args(argv)
    global GUEST
    GUEST = getattr(args, "guest", False)
    os.chdir(ROOT)
    try:
        return {"local": cmd_local, "start": cmd_start, "invite": cmd_account,
                "recover": cmd_account, "status": cmd_status, "stop": cmd_stop}[args.command](args)
    except DemoError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
