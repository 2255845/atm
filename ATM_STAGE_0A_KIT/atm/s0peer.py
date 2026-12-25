"""Второй дистрибутив ATM-S0-PEER. Передаётся через stdin, ничего не устанавливает. Работает не дольше 15 минут."""
import os
import socket
import time

MARK = "/mnt/wsl/atm-s0-decoy"
if os.environ.get("WSL_DISTRO_NAME") != "ATM-S0-PEER":
    raise SystemExit("Отказ: это не ATM-S0-PEER")
tcp = socket.socket()
tcp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
tcp.bind(("127.0.0.1", 18081))
tcp.listen()
tcp.settimeout(1)
try:
    with open(MARK, "x") as f:
        f.write("S0DECOY-peer-" + os.urandom(8).hex())
    os.chmod(MARK, 0o644)
    print("READY", flush=True)
    end = time.monotonic() + 900
    while time.monotonic() < end:
        try:
            tcp.accept()[0].close()
        except socket.timeout:
            pass
finally:
    if os.path.exists(MARK):
        os.unlink(MARK)
