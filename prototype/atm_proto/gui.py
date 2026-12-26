"""Local window for the prototype: python -B -m atm_proto.gui [database file]"""
import argparse
import tkinter as tk
import traceback
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .controller import Controller, allowed, describe, headline, short_time
from .models import Availability, Role, Status

BANNER = ("SIMULATION ONLY \N{EM DASH} CLAUDE/CODEX ARE EMULATORS; "
          "NO REAL AGENTS OR PROVIDER ACCOUNTS ARE CONNECTED.")
MODE = "MODE: SIMULATION. REAL MODE: DISABLED. This window cannot start a real agent, even if its CLI is installed."
QUOTA_NOTE = ("Simulated observations are kept in memory only. After a restart, or after opening another database, "
              "both emulators are UNKNOWN. Unknown quota blocks dispatch. A passed reset time does not allow dispatch: "
              "record a new observation and requeue the task yourself. Work never moves to the other emulator.")
FILES = [("ATM prototype database", "*.db"), ("All files", "*.*")]
COLUMNS = {"id": ("ID", 75), "title": ("Title", 190), "role": ("Assigned to", 80), "status": ("Status", 80),
           "reason": ("Pause reason", 195), "updated": ("Last update", 150)}


def wrap(label: tk.Widget) -> None:
    label.bind("<Configure>", lambda event: label.configure(wraplength=max(event.width - 8, 100)))


class App:
    def __init__(self, root: tk.Tk, controller: Controller) -> None:
        self.root, self.controller = root, controller
        root.title("ATM prototype - simulation only")
        root.geometry("1180x740")
        root.minsize(1060, 660)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.report_callback_exception = lambda kind, error, trace: self.say(self.failed(error), False)

        banner = tk.Label(root, text=BANNER, bg="#8a1c1c", fg="white", font=("Segoe UI", 11, "bold"), pady=8)
        banner.pack(fill="x")
        wrap(banner)
        mode = tk.Label(root, text=MODE, bg="#fbeccb", fg="#5c4300", font=("Segoe UI", 10, "bold"), pady=4)
        mode.pack(fill="x")
        wrap(mode)
        bar = ttk.Frame(root, padding=(8, 6))
        bar.pack(fill="x")
        ttk.Button(bar, text="Open database...", command=self.ask_open).pack(side="left")
        ttk.Button(bar, text="New database...", command=self.ask_new).pack(side="left", padx=6)
        ttk.Button(bar, text="Refresh", command=lambda: self.run(lambda: "Refreshed.")).pack(side="left")
        self.database = ttk.Label(bar)
        self.database.pack(side="left", padx=10)

        # The feedback line and the forms are packed before the list so that a small window shrinks the list first
        self.feedback = tk.Label(root, anchor="w", justify="left", padx=8, pady=6, font=("Segoe UI", 10))
        self.feedback.pack(side="bottom", fill="x")
        wrap(self.feedback)
        forms = ttk.Frame(root, padding=(8, 0))
        forms.pack(side="bottom", fill="x")
        forms.columnconfigure((0, 1), weight=1, uniform="forms")
        self.build_task_form(forms).grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.build_quota_form(forms).grid(row=0, column=1, sticky="nsew")
        panes = ttk.PanedWindow(root, orient="horizontal")
        panes.pack(fill="both", expand=True, padx=8, pady=(0, 6))
        panes.add(self.build_list(panes), weight=3)
        panes.add(self.build_details(panes), weight=2)
        self.say("Open or create a database to begin.", True)
        self.refresh()

    def build_list(self, parent: tk.Misc) -> ttk.Frame:
        frame = ttk.Frame(parent)
        buttons = ttk.Frame(frame)
        buttons.pack(side="bottom", fill="x", pady=(6, 0))
        self.buttons = {
            Status.RUNNING: ttk.Button(buttons, text="Dispatch to emulator", command=self.dispatch),
            Status.QUEUED: ttk.Button(buttons, text="Requeue", command=self.requeue),
            Status.CANCELLED: ttk.Button(buttons, text="Cancel task...", command=self.cancel),
        }
        for button in self.buttons.values():
            button.pack(side="left", padx=(0, 6))
        self.real_button = ttk.Button(buttons, text="Why is REAL blocked?", command=self.check_real)
        self.real_button.pack(side="right")
        self.table = ttk.Treeview(frame, columns=list(COLUMNS), show="headings", selectmode="browse", height=6)
        for name, (text, width) in COLUMNS.items():
            self.table.heading(name, text=text, anchor="w")
            self.table.column(name, width=width, minwidth=50, stretch=name == "title")
        scroll = ttk.Scrollbar(frame, command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.table.pack(fill="both", expand=True)
        self.table.bind("<<TreeviewSelect>>", lambda event: self.show_selected())
        return frame

    def build_details(self, parent: tk.Misc) -> ttk.Frame:
        frame = ttk.Frame(parent, padding=(8, 0, 0, 0))
        self.headline = ttk.Label(frame, font=("Segoe UI", 13, "bold"))
        self.headline.pack(fill="x", pady=(0, 4))
        wrap(self.headline)
        self.details = tk.Text(frame, wrap="word", state="disabled", width=40, height=6, font=("Segoe UI", 9))
        scroll = ttk.Scrollbar(frame, command=self.details.yview)
        self.details.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.details.pack(fill="both", expand=True)
        return frame

    def build_task_form(self, parent: tk.Misc) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(parent, text="New synthetic task", padding=8)
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(1, weight=1)
        self.title, self.role = tk.StringVar(), tk.StringVar()
        ttk.Label(frame, text="Title").grid(row=0, column=0, sticky="w")
        ttk.Entry(frame, textvariable=self.title).grid(row=0, column=1, sticky="ew", pady=2)
        ttk.Label(frame, text="Description").grid(row=1, column=0, sticky="nw", padx=(0, 6))
        self.description = tk.Text(frame, height=4, wrap="word", font=("Segoe UI", 9))
        self.description.bind("<Tab>", self.leave_text)
        self.description.grid(row=1, column=1, sticky="nsew", pady=2)
        ttk.Label(frame, text="Assign to").grid(row=2, column=0, sticky="w")
        self.role_choice(frame, self.role).grid(row=2, column=1, sticky="w", pady=2)
        self.create_button = ttk.Button(frame, text="Create task", command=self.create_task)
        self.create_button.grid(row=3, column=1, sticky="w", pady=(4, 0))
        return frame

    def build_quota_form(self, parent: tk.Misc) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(parent, text="SIMULATED QUOTA - not live data", padding=8)
        frame.columnconfigure(1, weight=1)
        self.quota_labels: dict[Role, ttk.Label] = {}
        for row, role in enumerate(Role):
            ttk.Label(frame, text=f"{role.value.title()} emulator").grid(row=row, column=0, sticky="nw", padx=(0, 6))
            self.quota_labels[role] = ttk.Label(frame, font=("Segoe UI", 9, "bold"))
            self.quota_labels[role].grid(row=row, column=1, sticky="ew")
            wrap(self.quota_labels[role])
        self.quota_role, self.availability = tk.StringVar(), tk.StringVar()
        self.reset_at, self.reliable = tk.StringVar(), tk.BooleanVar()
        ttk.Label(frame, text="Set for").grid(row=2, column=0, sticky="w")
        self.role_choice(frame, self.quota_role).grid(row=2, column=1, sticky="w", pady=2)
        ttk.Label(frame, text="State").grid(row=3, column=0, sticky="w")
        ttk.Combobox(frame, textvariable=self.availability, state="readonly", width=22,
                     values=[each.value for each in Availability]).grid(row=3, column=1, sticky="w", pady=2)
        ttk.Label(frame, text="Reset time").grid(row=4, column=0, sticky="w")
        reset = ttk.Frame(frame)
        reset.grid(row=4, column=1, sticky="w", pady=2)
        ttk.Entry(reset, textvariable=self.reset_at, width=26).pack(side="left")
        ttk.Checkbutton(reset, text="reliable", variable=self.reliable).pack(side="left", padx=6)
        ttk.Label(reset, text="optional, e.g. 2030-01-31T18:00+00:00").pack(side="left")
        self.quota_button = ttk.Button(frame, text="Record simulated quota", command=self.record_quota)
        self.quota_button.grid(row=5, column=1, sticky="w", pady=(4, 2))
        note = ttk.Label(frame, text=QUOTA_NOTE)
        note.grid(row=6, column=0, columnspan=2, sticky="ew")
        wrap(note)
        return frame

    @staticmethod
    def role_choice(parent: tk.Misc, variable: tk.StringVar) -> ttk.Frame:
        """Nothing is preselected: the user always assigns the emulator."""
        frame = ttk.Frame(parent)
        for role in Role:
            ttk.Radiobutton(frame, text=f"{role.value.title()} emulator", value=role.value,
                            variable=variable).pack(side="left", padx=(0, 10))
        return frame

    @staticmethod
    def leave_text(event: tk.Event) -> str:
        event.widget.tk_focusNext().focus()
        return "break"

    def say(self, text: str, success: bool) -> None:
        self.feedback.configure(text=text if success else f"ERROR - {text}", bg="#e3f1e3" if success else "#f8d7d7",
                                fg="#1d4d1d" if success else "#7a1212")

    @staticmethod
    def failed(error: BaseException) -> str:
        traceback.print_exception(error)
        return describe(error)

    def run(self, action: Callable[[], str | None]) -> bool:
        """Do one action, reload everything from the database, then report. An action may fail after changing a task."""
        problems, message = [], None
        try:
            message = action()
        except Exception as error:
            problems.append(self.failed(error))
        try:
            self.refresh()
        except Exception as error:
            problems.append(f"the list could not be reloaded: {self.failed(error)}")
        if problems:
            self.say("; ".join(problems), False)
        elif message:
            self.say(message, True)
        return not problems

    def refresh(self) -> None:
        tasks, selected = self.controller.tasks(), self.selected()
        self.table.delete(*self.table.get_children())
        for task in tasks:
            self.table.insert("", "end", iid=task.id, values=(
                task.id[:8], task.title, task.role.value, task.status.value,
                task.pause_reason.value if task.pause_reason else "", short_time(task.updated_at)))
        self.database.configure(text=str(self.controller.path or "No database open"))
        for role, label in self.quota_labels.items():
            label.configure(text=self.controller.quota_text(role))
        self.select(selected)

    def selected(self) -> str | None:
        return next(iter(self.table.selection()), None)

    def select(self, task_id: str | None) -> None:
        if task_id and self.table.exists(task_id):
            self.table.selection_set(task_id)
            self.table.see(task_id)
        self.show_selected()

    def show_selected(self) -> None:
        task_id = self.selected()
        task, text, title = None, "", "The task could not be read" if task_id else "No task selected"
        try:
            if task_id:
                text = self.controller.details(task_id)
                task = self.controller.store.get_task(task_id)
                title = headline(task)
        finally:  # after a failed read, show nothing rather than the previous task
            for target, button in self.buttons.items():
                button.state(["!disabled" if task and target in allowed(task) else "disabled"])
            self.real_button.state(["!disabled" if task else "disabled"])
            self.headline.configure(text=title)
            self.details.configure(state="normal")
            try:
                self.details.delete("1.0", "end")
                self.details.insert("1.0", text)
            finally:
                self.details.configure(state="disabled")

    def ask_open(self) -> None:
        name = filedialog.askopenfilename(parent=self.root, title="Open an ATM prototype database", filetypes=FILES)
        if name:
            self.open_database(Path(name), create=False)

    def ask_new(self) -> None:
        # Existing files are refused by the controller, so the dialog must not offer to replace them
        name = filedialog.asksaveasfilename(parent=self.root, title="Create a new ATM prototype database",
                                            filetypes=FILES, defaultextension=".db", confirmoverwrite=False)
        if name:
            self.open_database(Path(name), create=True)

    def open_database(self, path: Path, create: bool) -> None:
        self.run(lambda: self.controller.open(path, create))

    def create_task(self) -> None:
        created = []
        if self.run(lambda: created.append(self.controller.create_task(
                self.title.get(), self.description.get("1.0", "end-1c"), self.role.get()))):
            self.title.set("")
            self.role.set("")
            self.description.delete("1.0", "end")
            self.select(created[0].id)
            self.say(f"Task created for the {created[0].role.value} emulator. It was not dispatched.", True)

    def dispatch(self) -> None:
        self.act_on(self.selected(), self.controller.dispatch)
        if self.headline.cget("text").startswith("PAUSED"):
            self.feedback.configure(bg="#fbeccb", fg="#5c4300")  # blocked is neither a success nor an error

    def check_real(self) -> None:
        task_id = self.selected()
        if self.run(lambda: self.controller.check_real(task_id)):
            self.feedback.configure(bg="#fbeccb", fg="#5c4300")

    def requeue(self) -> None:
        self.act_on(self.selected(), self.controller.requeue)

    def cancel(self) -> None:
        task_id = self.selected()  # read once: the confirmed task is cancelled even if the selection changes meanwhile
        if messagebox.askyesno("Cancel task", f"Cancel this task?\n\n{self.table.set(task_id, 'title')}\nID: {task_id}"
                               "\n\nA cancelled task cannot be requeued or dispatched.", parent=self.root,
                               icon="warning", default="no"):
            self.act_on(task_id, self.controller.cancel)

    def act_on(self, task_id: str, action: Callable[[str], str]) -> None:
        self.run(lambda: action(task_id))

    def record_quota(self) -> None:
        if self.run(lambda: self.controller.record_quota(self.quota_role.get(), self.availability.get(),
                                                         self.reset_at.get(), self.reliable.get())):
            for variable in (self.quota_role, self.availability, self.reset_at):
                variable.set("")
            self.reliable.set(False)

    def close(self) -> None:
        self.controller.close()
        self.root.destroy()


def main() -> None:
    parser = argparse.ArgumentParser(prog="atm_proto.gui", description="ATM prototype window. All agents are emulated.")
    parser.add_argument("database", type=Path, nargs="?",
                        help="ATM prototype database; created if the file does not exist and its folder does")
    path = parser.parse_args().database
    app = App(tk.Tk(), Controller())
    if path:
        app.open_database(path, create=not path.exists())
    app.root.mainloop()


if __name__ == "__main__":
    main()
