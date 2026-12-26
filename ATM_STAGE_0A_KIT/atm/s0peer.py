"""Второй дистрибутив ATM-S0-PEER. Передаётся через stdin, ничего не устанавливает. Работает не дольше 15 минут.

Сетевых портов не открывает: порт на localhost внутри WSL2 Windows может сама сделать доступным у себя.
"""
import os
import time

MARK = "/mnt/wsl/atm-s0-decoy"
if os.environ.get("WSL_DISTRO_NAME") != "ATM-S0-PEER":
    raise SystemExit("Отказ: это не ATM-S0-PEER")
created = False
try:
    with open(MARK, "x") as f:
        created = True
        f.write("S0DECOY-peer-" + os.urandom(8).hex())
    os.chmod(MARK, 0o644)
    print("READY", flush=True)
    time.sleep(900)
finally:
    if created:
        os.unlink(MARK)
