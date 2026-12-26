"""Удаляемые параметры защиты: какое наблюдение доказывает каждый из них. Правила для самопроверки 0.10A.

PASS получает только параметр, у которого одновременно: запущен именно этот вариант; в действующей
конфигурации systemd изменился он один; предусмотренное для него наблюдение изменилось так, как ожидалось.
"""

# Свойства systemd, которые обязаны определять запущенный экземпляр
IDENTITY = ("LoadState", "ActiveState", "FragmentPath", "DropInPaths", "NeedDaemonReload", "InvocationID", "ControlGroup")
# Остальные свойства, влияющие на изоляцию. Удаление параметра менять их не должно
CONTEXT = ("User", "Group", "SupplementaryGroups", "KillMode", "UMask", "StandardInput", "StandardOutput", "BindPaths",
           "BindReadOnlyPaths", "ReadWritePaths")


def tmpfs(o, path):
    return o["mounts"].get(path, ["", ""])[1] == "tmpfs"


# параметр: (что наблюдается, признак защиты, признак её отсутствия)
RULES = {
    "NoNewPrivileges": ("NoNewPrivs в /proc/self/status", lambda o: o["no_new_privs"] == "1", lambda o: o["no_new_privs"] == "0"),
    "CapabilityBoundingSet": ("CapBnd в /proc/self/status",
                              lambda o: int(o["cap_bnd"], 16) == 0, lambda o: int(o["cap_bnd"], 16) != 0),
    "RestrictSUIDSGID": ("установка бита setuid на свой файл", lambda o: o["suid"]["reached"] is False,
                         lambda o: o["suid"]["reached"] is True),
    "LockPersonality": ("вызов personality", lambda o: o["personality"]["reached"] is False,
                        lambda o: o["personality"]["reached"] is True),
    "PrivateNetwork": ("сетевое пространство общее с дистрибутивом", lambda o: not o["ns"]["net"] and o["interfaces"] == ["lo"],
                       lambda o: o["ns"]["net"]),
    "PrivateDevices": ("устройство /dev/kmsg", lambda o: "kmsg" not in o["devices"], lambda o: "kmsg" in o["devices"]),
    "PrivateIPC": ("пространство IPC общее с дистрибутивом", lambda o: not o["ns"]["ipc"], lambda o: o["ns"]["ipc"]),
    "ProtectSystem": ("корень подключён только для чтения", lambda o: o["mounts"]["/"][0] == "ro",
                      lambda o: o["mounts"]["/"][0] == "rw"),
    "ProtectHome": ("/home заменён пустой папкой в памяти", lambda o: tmpfs(o, "/home"), lambda o: not tmpfs(o, "/home")),
    "ProtectProc": ("процесс 1 виден в /proc", lambda o: not o["pid1"], lambda o: o["pid1"]),
    "SystemCallErrorNumber": ("итог запрещённого вызова", lambda o: o["filtered_syscall"]["why"] == "EPERM",
                              lambda o: o["filtered_syscall"]["why"] == "SIGSYS"),
    "InaccessiblePaths": ("доступ к /dev/shm", lambda o: not o["dev_shm"], lambda o: o["dev_shm"]),
    "TemporaryFileSystem": ("/srv, /var и /opt заменены папками в памяти",
                            lambda o: all(tmpfs(o, p) for p in ("/srv", "/var", "/opt")),
                            lambda o: not any(tmpfs(o, p) for p in ("/srv", "/var", "/opt"))),
    "RestrictAddressFamilies": ("создание сокета AF_NETLINK", lambda o: o["af_netlink"]["reached"] is False,
                                lambda o: o["af_netlink"]["reached"] is True),
    "RestrictNamespaces": ("создание пространства uts", lambda o: o["uts_ns"]["reached"] is False,
                           lambda o: o["uts_ns"]["reached"] is True),
    "SystemCallFilter": ("вызов perf_event_open с пустым адресом", lambda o: o["filtered_syscall"]["why"] == "EPERM",
                         lambda o: o["filtered_syscall"]["why"] == "EFAULT"),
    "ProcSubset": ("наличие /proc/sys/kernel", lambda o: not o["proc_sys"], lambda o: o["proc_sys"]),
    "PrivateUsers": ("таблица /proc/self/uid_map", lambda o: o["uid_map"] != ["0", "0", "4294967295"],
                     lambda o: o["uid_map"] == ["0", "0", "4294967295"]),
}
# Достоверного наблюдения в 0А нет. Итог всегда неоднозначный
UNPROVABLE = {
    "KeyringMode": "private уже является значением по умолчанию для системных служб: удаление строки ничего не меняет",
    "SystemCallArchitectures": "нужен вызов чужой архитектуры; его отказ не отличить от отсутствия поддержки в ядре WSL",
}
# Ожидаемо неразличим: остальные параметры сами включают NoNewPrivs для службы без прав администратора
LIKELY_SAME = {"NoNewPrivileges": "запрет включают и другие параметры службы"}
PROPS = tuple(sorted(set(RULES) | set(UNPROVABLE))) + CONTEXT


def judge(directive, base, variant):
    """base и variant: {"obs", "before", "running", "identity"}. Возвращает (True|False|None, пояснение)."""
    out = {"параметр": directive, "запущенный экземпляр": variant["identity"]}
    if not base["identity"]["ok"] or not variant["identity"]["ok"]:
        return None, {**out, "почему": "не доказано, что запущен именно этот файл службы"}
    if base["before"] != base["running"] or variant["before"] != variant["running"]:
        return None, {**out, "почему": "конфигурация до запуска и у запущенного экземпляра различается"}
    changed = sorted(p for p in PROPS if base["running"][p] != variant["running"][p])
    out["изменилось в systemd"] = {p: [base["running"][p][:300], variant["running"][p][:300]] for p in changed}
    if directive in UNPROVABLE:
        return None, {**out, "почему": UNPROVABLE[directive]}
    if directive not in RULES:
        return None, {**out, "почему": "для параметра нет правила"}
    what, protected, exposed = RULES[directive]
    out["наблюдение"] = what
    if not protected(base["obs"]):
        return False, {**out, "почему": "в рабочей службе защита не наблюдается"}
    if changed != [directive]:
        return None, {**out, "почему": "в действующей конфигурации изменился не только этот параметр либо ничего"}
    if exposed(variant["obs"]):
        return True, out
    return None, {**out, "почему": LIKELY_SAME.get(directive, "предусмотренное наблюдение не изменилось")}
