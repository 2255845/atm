"""Замена runner для 0.12: сообщает ready и больше ни на что не отвечает."""
import json
import os
import signal
import socket
import time

signal.signal(signal.SIGTERM, signal.SIG_IGN)
conn = socket.socket(fileno=os.dup(0))
job = json.loads(conn.makefile("rb").readline(65536))
conn.sendall((json.dumps({
    "type": "ready", "run_id": job["run_id"], "op_id": job["op_id"], "invocation_id": os.environ.get("INVOCATION_ID"),
    "cgroup": open("/proc/self/cgroup").read().strip().rpartition("::")[2], "mono": time.monotonic()}) + "\n").encode())
while True:
    time.sleep(60)
