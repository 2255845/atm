"""What differs between the real CLIs: where they are, how they are called and how their output is read.

Nothing here starts a process. Options and output formats were taken from the help text of Claude Code 2.1.357 and
codex-cli 0.180.0 and from the public documentation. No real run has confirmed them yet.
"""
import json
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path

from .models import Role, Task
from .validation import finite, unique_keys

MAX_TEXT = 8000
SECRETS = re.compile(
    r"""-----BEGIN[ ][^-]*PRIVATE[ ]KEY-----.*?(?:-----END[ ][^-]*PRIVATE[ ]KEY-----|\Z)
    | \b(?:sk|pk|rk)-[\w-]{8,} | \bgh[a-z]_\w{16,} | \bgithub_pat_\w+ | \bAKIA[0-9A-Z]{16}
    | \beyJ[\w-]+\.[\w-]+(?:\.[\w-]+)? | \bbearer\s+\S+
    | ["']?[\w-]*(?:api[_-]?key|token|secret|passw(?:or)?d)[\w-]*["']?\s*[:=]\s*(?:"[^"]*"|'[^']*'|\S+)
    | [\w.+-]+@[\w-]+\.[\w.-]+""", re.IGNORECASE | re.DOTALL | re.VERBOSE)
LIMIT_WORDS = re.compile(r"(usage|rate|weekly|session|5-hour|hit your)[ _-]limit|quota|too many requests", re.IGNORECASE)
# For lines that cannot be read as one clear event: they prove nothing, but a limit in them must not get lost
DAMAGED_REJECTION = re.compile(r'(?=.*"rate_limit_event").*"status"\s*:\s*"rejected"', re.DOTALL)
DAMAGED_ERROR = re.compile(r'"type"\s*:\s*"(error|turn\.failed)"|"is_error"\s*:\s*true')
DAMAGED_429 = re.compile(r'"(api_)?error_status"\s*:\s*429\b')
ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})")


def is_text(value: object) -> bool:
    return type(value) is str


def is_amount(value: object) -> bool:
    return type(value) in (int, float) and value >= 0


def is_count(value: object) -> bool:
    return type(value) is int and value >= 0


def optional(check: Callable[[object], bool]) -> Callable[[object], bool]:
    return lambda value: value is None or check(value)


# Every field that may accompany a success, with its type. Anything else pauses the task. No material in this project
# establishes other counts in `usage`, or what `modelUsage` or a permission denial contains, so those are refused.
USAGE_FIELDS = {"input_tokens": is_count}
LIMIT_EVENT_FIELDS = {"type": is_text, "rate_limit_info": lambda value: type(value) is dict, "uuid": is_text,
                      "session_id": is_text}
LIMIT_FIELDS = {"status": lambda value: value in ("allowed", "allowed_warning"), "resetsAt": is_amount,
                "rateLimitType": is_text, "utilization": is_amount, "surpassedThreshold": is_amount,
                "overageStatus": lambda value: value in ("allowed", "allowed_warning", "rejected"),
                "overageResetsAt": is_amount, "overageDisabledReason": is_text,
                "isUsingOverage": lambda value: type(value) is bool}
RESULT_FIELDS = {"type": is_text, "subtype": is_text, "is_error": lambda value: type(value) is bool, "result": is_text,
                 "errors": lambda value: type(value) is list and all(map(is_text, value)),
                 "api_error_status": optional(lambda value: type(value) is int), "terminal_reason": optional(is_text),
                 "stop_reason": optional(is_text), "uuid": is_text, "session_id": is_text, "duration_ms": is_amount,
                 "duration_api_ms": is_amount, "num_turns": is_count, "total_cost_usd": is_amount,
                 "usage": lambda value: type(value) is dict and all(
                     name in USAGE_FIELDS and USAGE_FIELDS[name](count) for name, count in value.items()),
                 "modelUsage": lambda value: type(value) is dict and not value,
                 "permission_denials": lambda value: type(value) is list and not value, "fast_mode_state": is_text}


# The only other records that this project has seen described, with the only fields. A genuine CLI may print more, and
# then its answer is refused: its format must be established for one exact version before any real use.
SYSTEM_FIELDS = {"type": is_text, "subtype": lambda value: value == "init", "uuid": is_text, "session_id": is_text}
ASSISTANT_FIELDS = {"type": is_text, "uuid": is_text, "session_id": is_text}
ITEM_FIELDS = {"type": lambda value: value in ("agent_message", "reasoning"), "id": is_text, "text": is_text}
CODEX_FIELDS = {"item.completed": {"type": is_text, "item": lambda value: type(value) is dict},
                "turn.completed": {"type": is_text}, "turn.failed": {"type": is_text, "error": lambda value: True},
                "error": {"type": is_text, "message": is_text}}


def check_fields(record: dict, fields: dict[str, Callable[[object], bool]]) -> None:
    for name, value in record.items():
        if name not in fields or not fields[name](value):
            raise ValueError(f"unexpected field or type: {name}")


def clean(text: str) -> str:
    """Storable text without anything that looks like a secret or an e-mail address. A pattern cannot catch them all."""
    text = SECRETS.sub("[REDACTED]", text.encode("utf-8", "backslashreplace").decode())
    return text if len(text) <= MAX_TEXT else f"{text[:MAX_TEXT]} [TRUNCATED]"


class Kind(Enum):
    SUCCESS = auto()
    CONFIRMED_EXHAUSTED = auto()
    SUSPECTED_EXHAUSTED = auto()
    AMBIGUOUS = auto()


@dataclass(frozen=True)
class Outcome:
    kind: Kind
    text: str
    limit_type: str = "not reported"
    unresolved: bool = False  # there is no complete and consistent answer, so a limit may have been missed


def unclear(text: str) -> Outcome:
    return Outcome(Kind.AMBIGUOUS, text, unresolved=True)


def parse(output: bytes) -> tuple[list[dict], list[str]]:
    """The readable events, and the text of every other line. A repeated key at any depth makes a line unreadable.

    Only a line feed ends a line, and only the white space of JSON may surround an event or fill a line.
    """
    events, damaged = [], []
    for line in output.split(b"\n"):
        if line.strip(b" \t\r"):
            try:
                event = json.loads(line.decode("utf-8"), object_pairs_hook=unique_keys, parse_float=finite,
                                   parse_constant=finite)
            except (ValueError, RecursionError):
                event = None
            if isinstance(event, dict) and isinstance(event.get("type"), str):
                events.append(event)
            else:
                damaged.append(line.decode("utf-8", "replace"))
    return events, damaged


class Adapter:
    role: Role
    name: str
    program: str

    def find(self) -> Path | None:
        """The installed program, without starting it. A script would need a shell, so only a program file counts."""
        found = shutil.which(self.program)
        path = Path(found) if found else None
        return path if path and path.is_absolute() and path.suffix.lower() == ".exe" else None

    def arguments(self, sandbox: Path) -> list[str]:
        raise NotImplementedError

    def prompt(self, task: Task) -> bytes:
        """Sent through standard input, so it is neither parsed as an option nor visible in the process list."""
        return f"{task.title}\n\n{task.description}\n".encode("utf-8", "replace")

    def interpret(self, exit_code: int | None, output: bytes) -> Outcome:
        """A reported limit always wins. Otherwise only a complete and consistent answer is a success."""
        events, damaged = parse(output)
        limit = self.limit(events, damaged)
        if limit:
            return limit
        try:
            return unclear("malformed output") if damaged else self.read(exit_code, events)
        except (ValueError, TypeError, AttributeError, LookupError):
            return unclear("malformed output")

    def interpret_stopped(self, cause: str, exit_code: int | None, output: bytes, lost: bool) -> Outcome:
        """For a run that did not end by itself, or whose output may be incomplete. Never a success.

        The output is read exactly as after a normal end, so a stop cannot hide what would block there.
        """
        outcome = self.interpret(exit_code, output)
        if outcome.kind in (Kind.CONFIRMED_EXHAUSTED, Kind.SUSPECTED_EXHAUSTED):
            return outcome
        return Outcome(Kind.AMBIGUOUS, cause, unresolved=lost or outcome.unresolved)

    def check(self, events: list[dict]) -> None:
        """Raises an error if a readable event is of an unknown type or does not have the expected fields."""
        raise NotImplementedError

    def limit(self, events: list[dict], damaged: list[str]) -> Outcome | None:
        """Evidence of an exhausted limit anywhere in the output, even if the rest is damaged or incomplete."""
        return self.reported_limit(events) or damaged_limit(damaged)

    def reported_limit(self, events: list[dict]) -> Outcome | None:
        raise NotImplementedError

    def read(self, exit_code: int | None, events: list[dict]) -> Outcome:
        raise NotImplementedError


def suspected(events: list[dict]) -> Outcome | None:
    """Wording is not proof of an exhausted limit, but it is enough to stop."""
    for event in events:
        text = json.dumps(event, ensure_ascii=False)
        if LIMIT_WORDS.search(text) or 429 in (event.get("api_error_status"), event.get("error_status")):
            return Outcome(Kind.SUSPECTED_EXHAUSTED, text)
    return None


def damaged_limit(damaged: list[str]) -> Outcome | None:
    """A cut-off or self-contradicting line cannot confirm a limit, but a limit it mentions must block."""
    if any(map(mentions_limit, damaged)):
        return Outcome(Kind.SUSPECTED_EXHAUSTED, "a damaged output line reported a limit")
    return None


def mentions_limit(line: str) -> bool:
    pairs: list[tuple[str, object]] = []  # of all objects in the line, decoded, with every repeated key

    def collect(found: list[tuple[str, object]]) -> dict[str, object]:
        pairs.extend(found)
        return dict(found)

    try:
        json.loads(line, object_pairs_hook=collect)
    except (ValueError, RecursionError):  # cut off or not JSON, so only its text is left
        text = ESCAPE.sub(unescape, line)
        return bool(DAMAGED_REJECTION.search(text) or DAMAGED_429.search(text)
                    or DAMAGED_ERROR.search(text) and LIMIT_WORDS.search(text))
    if ("status", "rejected") in pairs and (("type", "rate_limit_event") in pairs
                                            or any(name == "rate_limit_info" for name, _ in pairs)):
        return True
    if any(name in ("error_status", "api_error_status") and value == 429 for name, value in pairs):
        return True
    failed = ("is_error", True) in pairs or ("type", "error") in pairs or ("type", "turn.failed") in pairs
    return failed and LIMIT_WORDS.search(json.dumps(pairs, ensure_ascii=False)) is not None


def unescape(match: re.Match) -> str:
    """A quote or a backslash stays escaped, so that text inside a string cannot look like a field."""
    character = chr(int(match[1], 16))
    return match[0] if character in '"\\' else character


class ClaudeCode(Adapter):
    role, name, program = Role.CLAUDE, "Claude Code", "claude"

    def arguments(self, sandbox: Path) -> list[str]:
        """Asks for no tools at all, so that the agent can only answer with text. No real run has confirmed it."""
        return ["--print", "--output-format", "stream-json", "--verbose", "--safe-mode", "--tools", "",
                "--disallowedTools", "mcp__*", "--strict-mcp-config", "--disable-slash-commands",
                "--permission-mode", "dontAsk", "--no-session-persistence", "--no-chrome"]

    def reported_limit(self, events: list[dict]) -> Outcome | None:
        for event in events:
            info = event.get("rate_limit_info")
            if event["type"] == "rate_limit_event" and isinstance(info, dict) and info.get("status") == "rejected":
                # Its reset time is not used, because the documentation does not give the unit
                kind = info.get("rateLimitType")
                return Outcome(Kind.CONFIRMED_EXHAUSTED, "the CLI reported a rejected rate limit",
                               kind if isinstance(kind, str) and kind.strip() else "not reported")
        return suspected([error for error in map(self.reported_error, events) if error])

    @staticmethod
    def reported_error(event: dict) -> dict | None:
        """What an event says about an error, without an answer that may merely talk about limits."""
        if event["type"] == "error" or event.get("is_error", None if event["type"] == "result" else False) is not False:
            return event
        return {name: event[name] for name in ("error", "errors", "error_status", "api_error_status")
                if event.get(name)} or None

    def check(self, events: list[dict]) -> None:
        for event in events:
            if event["type"] == "result":
                check_fields(event, RESULT_FIELDS)
            elif event["type"] == "rate_limit_event":
                info = event["rate_limit_info"]
                check_fields(event, LIMIT_EVENT_FIELDS)
                check_fields(info, LIMIT_FIELDS)
                if "status" not in info or info.get("isUsingOverage") and info.get("overageStatus") == "rejected":
                    raise ValueError("a limit without a status, or one that contradicts itself")
            elif event["type"] == "system":
                check_fields(event, SYSTEM_FIELDS)
            elif event["type"] == "assistant":
                check_fields(event, ASSISTANT_FIELDS)
            elif event["type"] != "error":  # which is never part of a success
                raise ValueError("an unknown type of record")

    def read(self, exit_code: int | None, events: list[dict]) -> Outcome:
        self.check(events)
        kinds = [event["type"] for event in events]
        if kinds.count("result") != 1 or "error" in kinds:
            return unclear("no single final result")
        position = kinds.index("result")
        if not set(kinds[position + 1:]) <= {"rate_limit_event"}:
            return unclear("more output after the final result")
        if len({event["session_id"] for event in events if "session_id" in event}) > 1:
            return unclear("the output belongs to more than one session")
        result = events[position]
        failed, subtype = result["is_error"], result["subtype"]
        if type(exit_code) is not int:
            raise TypeError("no exit code")
        if failed and exit_code:
            # No material in this project establishes which error of the CLI rules out a limit, so none does
            return unclear("the CLI reported an error: " + (result.get("result", "").strip()
                                                           or "; ".join(result.get("errors", ())) or subtype))
        if failed or exit_code or (
                subtype != "success" or result.get("api_error_status") is not None
                or result.get("terminal_reason") not in (None, "completed")
                or result.get("stop_reason") not in (None, "end_turn", "stop_sequence")
                or any(map(self.reported_error, events))):
            return unclear("the final result contradicts itself or the exit code")
        if not result["result"].strip():
            return unclear("the final result is empty")
        return Outcome(Kind.SUCCESS, result["result"])


class CodexCli(Adapter):
    role, name, program = Role.CODEX, "Codex CLI", "codex"

    def arguments(self, sandbox: Path) -> list[str]:
        return ["exec", "--json", "--sandbox", "read-only", "--cd", str(sandbox), "--skip-git-repo-check",
                "--ephemeral", "--ignore-user-config", "--ignore-rules", "--web-search", "disabled",
                "--no-subagents", "--color", "never", "-"]

    def reported_limit(self, events: list[dict]) -> Outcome | None:
        return suspected([event for event in events
                          if event["type"] in ("turn.failed", "error") or event.get("is_error")])

    def check(self, events: list[dict]) -> None:
        for event in events:
            check_fields(event, CODEX_FIELDS[event["type"]])
            if event["type"] == "item.completed":
                check_fields(event["item"], ITEM_FIELDS)

    def read(self, exit_code: int | None, events: list[dict]) -> Outcome:
        """One turn that ends the output, with exactly one answer before it."""
        self.check(events)
        kinds = [event["type"] for event in events]
        endings = [kind for kind in kinds if kind in ("turn.completed", "turn.failed")]
        if len(endings) != 1 or kinds[-1] != endings[0] or type(exit_code) is not int:
            return unclear("no single final turn")
        if endings[0] == "turn.failed":  # its fields are not documented, so it cannot rule out a limit
            return unclear(f"the CLI reported an error: {json.dumps(events[-1], ensure_ascii=False)}")
        answers = [event["item"]["text"] for event in events
                   if event["type"] == "item.completed" and event["item"]["type"] == "agent_message"]
        if exit_code or "error" in kinds or len(answers) != 1 or type(answers[0]) is not str or not answers[0].strip():
            return unclear("no single answer, or it contradicts the exit code")
        return Outcome(Kind.SUCCESS, answers[0])
