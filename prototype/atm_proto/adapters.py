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


class Adapter:
    role: Role
    name: str
    program: str
    unconfined: str = ""  # why this CLI cannot be kept inside the sandbox; any text blocks every launch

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

    def interpret(self, exit_code: int, output: bytes) -> Outcome:
        """Only a complete and consistent answer counts as a success or a failure."""
        try:
            events = [json.loads(line) for line in output.decode("utf-8").splitlines() if line.strip()]
            if not all(isinstance(event, dict) for event in events):
                raise ValueError("not an object")
            return self.read(exit_code, events)
        except (ValueError, TypeError, AttributeError, LookupError, RecursionError):
            return Outcome(Kind.AMBIGUOUS, "malformed output")

    def read(self, exit_code: int, events: list[dict]) -> Outcome:
        raise NotImplementedError

    @staticmethod
    def failure(text: str) -> Outcome:
        """Wording is not proof of an exhausted limit, but it is enough to stop."""
        return Outcome(Kind.SUSPECTED_EXHAUSTED if LIMIT_WORDS.search(text) else Kind.FAILURE, text)


class ClaudeCode(Adapter):
    role, name, program = Role.CLAUDE, "Claude Code", "claude"

    def arguments(self, sandbox: Path) -> list[str]:
        """No tools at all: the agent can only answer with text, so it has no way to reach files."""
        return ["--print", "--output-format", "stream-json", "--verbose", "--safe-mode", "--tools", "",
                "--disallowedTools", "mcp__*", "--strict-mcp-config", "--disable-slash-commands",
                "--permission-mode", "dontAsk", "--no-session-persistence", "--no-chrome"]

    def read(self, exit_code: int, events: list[dict]) -> Outcome:
        limits = [event["rate_limit_info"] for event in events if event.get("type") == "rate_limit_event"]
        rejected = [limit for limit in limits if limit["status"] == "rejected"]
        results = [event for event in events if event.get("type") == "result"]
        if len(results) == 1 and results[0]["subtype"] == "success" and results[0]["is_error"] is False:
            text = results[0]["result"]
            if exit_code == 0 and isinstance(text, str) and text.strip():
                return Outcome(Kind.SUCCESS, text)
            return Outcome(Kind.AMBIGUOUS, "the answer and the exit code disagree, or the answer is empty")
        if rejected:  # its reset time is not used, because the documentation does not give the unit
            return Outcome(Kind.CONFIRMED_EXHAUSTED, "the CLI reported a rejected rate limit",
                           str(rejected[-1].get("rateLimitType") or "not reported"))
        if len(results) != 1:
            return Outcome(Kind.AMBIGUOUS, "no single final result")
        text = str(results[0].get("result") or results[0].get("errors") or results[0]["subtype"])
        if results[0].get("api_error_status") == 429:
            return Outcome(Kind.SUSPECTED_EXHAUSTED, text)
        return self.failure(text)


class CodexCli(Adapter):
    role, name, program = Role.CODEX, "Codex CLI", "codex"
    unconfined = "its read-only mode is not documented to keep file reads inside the sandbox folder"

    def arguments(self, sandbox: Path) -> list[str]:
        return ["exec", "--json", "--sandbox", "read-only", "--cd", str(sandbox), "--skip-git-repo-check",
                "--ephemeral", "--ignore-user-config", "--ignore-rules", "--web-search", "disabled",
                "--no-subagents", "--color", "never", "-"]

    def read(self, exit_code: int, events: list[dict]) -> Outcome:
        kinds = [event.get("type") for event in events]
        problems = [event for event in events if event.get("type") in ("turn.failed", "error")]
        if problems:  # the fields of these events are not documented, so they are kept as they are
            outcome = self.failure(json.dumps(problems[-1], ensure_ascii=False))
            if outcome.kind is Kind.FAILURE and ("turn.failed" not in kinds or "turn.completed" in kinds):
                return Outcome(Kind.AMBIGUOUS, "an error was reported, but not how the run ended")
            return outcome
        answers = [event["item"]["text"] for event in events
                   if event.get("type") == "item.completed" and event["item"].get("type") == "agent_message"]
        if (exit_code == 0 and kinds.count("turn.completed") == 1 and answers and isinstance(answers[-1], str)
                and answers[-1].strip()):
            return Outcome(Kind.SUCCESS, answers[-1])
        return Outcome(Kind.AMBIGUOUS, "no single completed turn with an answer")
