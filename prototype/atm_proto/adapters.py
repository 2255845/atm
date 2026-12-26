"""What differs between the real CLIs: where they are, how they are called and how their output is read.

Nothing here starts a process. Options and output formats were taken from the help text of Claude Code 2.1.357 and
codex-cli 0.180.0 and from the public documentation. No real run has confirmed them yet.
"""
import json
import re
import shutil
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path

from .models import Role, Task

MAX_TEXT = 8000
SECRETS = re.compile(
    r"""-----BEGIN[ ][^-]*PRIVATE[ ]KEY-----.*?(?:-----END[ ][^-]*PRIVATE[ ]KEY-----|\Z)
    | \b(?:sk|pk|rk)-[\w-]{8,} | \bgh[a-z]_\w{16,} | \bgithub_pat_\w+ | \bAKIA[0-9A-Z]{16}
    | \beyJ[\w-]+\.[\w-]+(?:\.[\w-]+)? | \bbearer\s+\S+
    | ["']?[\w-]*(?:api[_-]?key|token|secret|passw(?:or)?d)[\w-]*["']?\s*[:=]\s*(?:"[^"]*"|'[^']*'|\S+)
    | [\w.+-]+@[\w-]+\.[\w.-]+""", re.IGNORECASE | re.DOTALL | re.VERBOSE)
LIMIT_WORDS = re.compile(r"(usage|rate|weekly|session|5-hour|hit your) limit|quota|too many requests", re.IGNORECASE)


def clean(text: str) -> str:
    """Storable text without anything that looks like a secret or an e-mail address. A pattern cannot catch them all."""
    text = SECRETS.sub("[REDACTED]", text.encode("utf-8", "backslashreplace").decode())
    return text if len(text) <= MAX_TEXT else f"{text[:MAX_TEXT]} [TRUNCATED]"


class Kind(Enum):
    SUCCESS = auto()
    FAILURE = auto()
    CONFIRMED_EXHAUSTED = auto()
    SUSPECTED_EXHAUSTED = auto()
    AMBIGUOUS = auto()


@dataclass(frozen=True)
class Outcome:
    kind: Kind
    text: str
    limit_type: str = "not reported"


def parse(output: bytes) -> tuple[list[dict], bool]:
    """The readable events, and whether every line was one. A damaged line must not hide a reported limit."""
    events, complete = [], True
    for line in output.splitlines():
        if line.strip():
            try:
                event = json.loads(line.decode("utf-8"))
            except (ValueError, RecursionError):
                event = None
            if isinstance(event, dict) and isinstance(event.get("type"), str):
                events.append(event)
            else:
                complete = False
    return events, complete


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
        """A reported limit always wins. Otherwise only a complete and consistent answer is a success or a failure."""
        events, complete = parse(output)
        limit = self.limit(events)
        if limit:
            return limit
        try:
            return self.read(exit_code, events) if complete else Outcome(Kind.AMBIGUOUS, "malformed output")
        except (ValueError, TypeError, AttributeError, LookupError):
            return Outcome(Kind.AMBIGUOUS, "malformed output")

    def limit(self, events: list[dict]) -> Outcome | None:
        """Evidence of an exhausted limit anywhere in the output, even if the rest is damaged or incomplete."""
        raise NotImplementedError

    def read(self, exit_code: int | None, events: list[dict]) -> Outcome:
        raise NotImplementedError


def suspected(events: list[dict]) -> Outcome | None:
    """Wording is not proof of an exhausted limit, but it is enough to stop."""
    for event in events:
        text = json.dumps(event, ensure_ascii=False)
        if LIMIT_WORDS.search(text) or event.get("api_error_status") == 429:
            return Outcome(Kind.SUSPECTED_EXHAUSTED, text)
    return None


class ClaudeCode(Adapter):
    role, name, program = Role.CLAUDE, "Claude Code", "claude"

    def arguments(self, sandbox: Path) -> list[str]:
        """Asks for no tools at all, so that the agent can only answer with text. No real run has confirmed it."""
        return ["--print", "--output-format", "stream-json", "--verbose", "--safe-mode", "--tools", "",
                "--disallowedTools", "mcp__*", "--strict-mcp-config", "--disable-slash-commands",
                "--permission-mode", "dontAsk", "--no-session-persistence", "--no-chrome"]

    def limit(self, events: list[dict]) -> Outcome | None:
        for event in events:
            info = event.get("rate_limit_info")
            if event["type"] == "rate_limit_event" and isinstance(info, dict) and info.get("status") == "rejected":
                # Its reset time is not used, because the documentation does not give the unit
                kind = info.get("rateLimitType")
                return Outcome(Kind.CONFIRMED_EXHAUSTED, "the CLI reported a rejected rate limit",
                               kind if isinstance(kind, str) and kind.strip() else "not reported")
        return suspected([event for event in events if event["type"] == "error" or event["type"] == "result"
                          and event.get("is_error") is not False])

    def read(self, exit_code: int | None, events: list[dict]) -> Outcome:
        kinds = [event["type"] for event in events]
        for event in events:
            if event["type"] == "rate_limit_event" and event["rate_limit_info"]["status"] not in (
                    "allowed", "allowed_warning"):
                raise ValueError("unknown limit status")
        if kinds.count("result") != 1 or "error" in kinds:
            return Outcome(Kind.AMBIGUOUS, "no single final result")
        position = kinds.index("result")
        if not set(kinds[position + 1:]) <= {"system", "rate_limit_event"}:
            return Outcome(Kind.AMBIGUOUS, "more output after the final result")
        result = events[position]
        failed, subtype = result["is_error"], result["subtype"]
        if type(failed) is not bool or type(subtype) is not str or type(exit_code) is not int:
            raise TypeError("wrong field type")
        if failed != (exit_code != 0) or not failed and (
                subtype != "success" or result.get("api_error_status") is not None
                or result.get("terminal_reason") not in (None, "completed")):
            return Outcome(Kind.AMBIGUOUS, "the final result contradicts itself or the exit code")
        text = result["result"] if subtype == "success" else "; ".join(result["errors"]) or subtype
        if type(text) is not str or not text.strip():
            return Outcome(Kind.AMBIGUOUS, "the final result is empty")
        return Outcome(Kind.FAILURE if failed else Kind.SUCCESS, text)


class CodexCli(Adapter):
    role, name, program = Role.CODEX, "Codex CLI", "codex"

    def arguments(self, sandbox: Path) -> list[str]:
        return ["exec", "--json", "--sandbox", "read-only", "--cd", str(sandbox), "--skip-git-repo-check",
                "--ephemeral", "--ignore-user-config", "--ignore-rules", "--web-search", "disabled",
                "--no-subagents", "--color", "never", "-"]

    def limit(self, events: list[dict]) -> Outcome | None:
        return suspected([event for event in events if event["type"] in ("turn.failed", "error")])

    def read(self, exit_code: int | None, events: list[dict]) -> Outcome:
        """One turn that ends the output, with exactly one answer before it."""
        kinds = [event["type"] for event in events]
        endings = [kind for kind in kinds if kind in ("turn.completed", "turn.failed")]
        if len(endings) != 1 or kinds[-1] != endings[0] or type(exit_code) is not int:
            return Outcome(Kind.AMBIGUOUS, "no single final turn")
        if endings[0] == "turn.failed":  # its fields are not documented, so it is kept as it is
            return (Outcome(Kind.FAILURE, json.dumps(events[-1], ensure_ascii=False)) if exit_code
                    else Outcome(Kind.AMBIGUOUS, "a failed turn contradicts the exit code"))
        answers = [event["item"]["text"] for event in events
                   if event["type"] == "item.completed" and event["item"]["type"] == "agent_message"]
        if exit_code or "error" in kinds or len(answers) != 1 or type(answers[0]) is not str or not answers[0].strip():
            return Outcome(Kind.AMBIGUOUS, "no single answer, or it contradicts the exit code")
        return Outcome(Kind.SUCCESS, answers[0])
