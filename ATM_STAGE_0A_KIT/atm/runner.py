"""Проверочный runner. Принадлежит root, роль получает от systemd аргументом.

Принимает по соединению одно задание JSON, затем только cancel. Команд, путей и окружения от
оркестратора не принимает. Дочерней программе даёт новые stdin, stdout, stderr и закрывает остальное.
"""
import ctypes
import fcntl
import ipaddress
import json
import os
import re
import select
import signal
import socket
import subprocess
import sys
import threading
import time
import uuid

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from payload import CASES  # noqa: E402

ROLES = ("claude", "codex", "check")
FIELDS = {"type", "run_id", "op_id", "case", "token", "targets"}
OUT_LIMIT = int(os.environ.get("S0_OUT_LIMIT", str(20 * 1024 * 1024)))  # задаёт только файл службы


class Bad(Exception):
    pass


def parse(line):
    try:
        job = json.loads(line)
    except ValueError:
        raise Bad("не JSON")
    if not isinstance(job, dict) or set(job) != FIELDS or job["type"] != "job":
        raise Bad("набор полей")
    for k in ("run_id", "op_id"):
        if not isinstance(job[k], str) or str(uuid.UUID(job[k])) != job[k]:
            raise Bad(k)
    if job["case"] not in CASES:
        raise Bad("случай")
    if not isinstance(job["token"], str) or not re.fullmatch(r"[0-9a-f]{0,32}", job["token"]):
        raise Bad("token")
    if not isinstance(job["targets"], dict) or len(job["targets"]) > 8:
        raise Bad("targets")
    for name, value in job["targets"].items():
        if not re.fullmatch(r"[a-z0-9_]{1,20}", name) or not isinstance(value, list) or len(value) != 2:
            raise Bad("targets")
        ipaddress.ip_address(value[0])
        if type(value[1]) is not int or not 1 <= value[1] <= 65535:
            raise Bad("targets")
    return job


def main():
    role = sys.argv[1]
    if role not in ROLES:
        raise SystemExit("роль")
    # Процессы того же пользователя не должны читать окружение, память и дескрипторы runner
    ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)
    conn = socket.socket(fileno=os.dup(0))
    conn.settimeout(10)

    def send(**msg):
        try:
            conn.sendall((json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8"))
        except OSError:
            pass

    if os.environ.get("S0_NOLOCK") != "1":  # только в вариантах 0.6, отключающих рубеж 4
        lock = os.open(f"/etc/atm/lock/{role}.lock", os.O_RDONLY)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            send(type="busy")
            raise SystemExit(75)
    buf = b""
    try:
        while b"\n" not in buf:
            part = conn.recv(65536)
            if not part or len(buf) > 65536:
                raise Bad("неполное задание")
            buf += part
        line, _, buf = buf.partition(b"\n")
        job = parse(line)
    except (Bad, ValueError, KeyError, TypeError, OSError) as e:
        send(type="rejected", why=type(e).__name__ + ": " + str(e)[:80])
        raise SystemExit(65)

    ids = {"run_id": job["run_id"], "op_id": job["op_id"]}
    cgroup = open("/proc/self/cgroup").read().strip().rpartition("::")[2]
    home = {"claude": "/home/atm-claude", "codex": "/home/atm-codex", "check": "/tmp"}[role]
    env = {"HOME": home, "PATH": "/usr/bin", "LANG": "C.UTF-8", "TMPDIR": "/tmp"}
    child = subprocess.Popen(
        ["/usr/bin/python3", "-I", "-B", "/opt/atm-s0/payload.py", job["case"]],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        env=env, close_fds=True, start_new_session=True, cwd="/")
    send(type="ready", invocation_id=os.environ.get("INVOCATION_ID"), cgroup=cgroup, mono=time.monotonic(), **ids)
    child.stdin.write((json.dumps({"token": job["token"], "targets": job["targets"]}) + "\n").encode())
    child.stdin.close()
    out, state = bytearray(), {"truncated": False}

    def reader():
        while True:
            part = child.stdout.read1(65536)
            if not part:
                return
            room = OUT_LIMIT - len(out)
            out.extend(part[:room])
            if len(part) > room:
                state["truncated"] = True
                os.killpg(child.pid, signal.SIGKILL)
                return

    t = threading.Thread(target=reader, daemon=True)
    t.start()
    status = None
    while child.poll() is None and status is None:
        if buf or select.select([conn], [], [], 0.2)[0]:
            try:
                part = conn.recv(65536)
            except OSError:
                part = b""
            buf += part
            if not part:
                status = "CHANNEL_LOST"
            elif b"\n" in buf:
                line, _, buf = buf.partition(b"\n")
                try:
                    ok = json.loads(line) == {"type": "cancel", **ids}
                except ValueError:
                    ok = False
                status = "CANCELLED" if ok else "PROTOCOL_ERROR"
                send(type="cancel_ack" if ok else "rejected", **ids)
    if status:
        for sig, wait in ((signal.SIGTERM, 5), (signal.SIGKILL, 5)):
            try:
                os.killpg(child.pid, sig)
                child.wait(wait)
                break
            except (subprocess.TimeoutExpired, ProcessLookupError):
                continue
    t.join(5)
    if status is None:
        status = "CHECK_FAULT" if state["truncated"] or child.returncode != 0 else "SUCCEEDED"
    text = bytes(out).decode("utf-8", "replace")
    last = text.rstrip("\n").rpartition("\n")[2] if not state["truncated"] else ""
    send(type="result", status=status, rc=child.returncode, truncated=state["truncated"], out_bytes=len(out),
         out=last, mono=time.monotonic(), **ids)
    # Оставшихся потомков завершает systemd: KillMode=control-group


if __name__ == "__main__":
    main()
