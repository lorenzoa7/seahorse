"""The AI behind the agents. Each provider is an agentic CLI that can read and edit the vault and search the web:
Claude Code or Codex. Both work with a subscription login or with an API key.

The agents ask for a role. The role gives the model tier and the reasoning effort, and the provider turns them
into its own models and flags.
"""
import json
import logging
import os
import re
import threading
from dataclasses import dataclass
from string import Template

from .. import config, i18n

log = logging.getLogger(__name__)

# Tokens that no model needs. The CLI of the provider keeps only its own login.
OTHER_SECRETS = {"TELEGRAM_BOT_TOKEN", "GROQ_API_KEY", "GH_TOKEN", "GITHUB_TOKEN"}
# A commit that a model makes, against the rules, is signed as Seahorse: it never passes as a note of the user.
AGENT_GIT = {"GIT_AUTHOR_NAME": "Seahorse", "GIT_AUTHOR_EMAIL": "seahorse@localhost",
             "GIT_COMMITTER_NAME": "Seahorse", "GIT_COMMITTER_EMAIL": "seahorse@localhost"}


def safe_env(keep: set[str]) -> dict[str, str]:
    """The environment of the AI's CLI: without the keys of secrets.env and the tokens of other services, except
    the login that this provider needs (`keep`), and with git signing as Seahorse."""
    secrets = set(OTHER_SECRETS)
    if config.SECRETS_FILE.exists():
        for line in config.SECRETS_FILE.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                secrets.add(line.split("=", 1)[0].strip())
    return {k: v for k, v in os.environ.items() if k not in secrets - keep} | AGENT_GIT

MODELS_FILE = config.STATE / "models.json"  # tier → the model that ran last, for /status
_models_lock = threading.Lock()

# Role → (tier, effort). "fast" is for one-line jobs, "deep" for the weekly planning and the patterns.
# A question takes more than "low": what is worth telling, or what to suggest, is a judgment.
ROLES = {
    "classify": ("fast", "low"),
    "phrase": ("fast", "low"),
    "now": ("fast", "low"),
    "question": ("standard", "medium"),
    "morning": ("standard", "low"),
    "fix": ("standard", "low"),
    "retro": ("standard", "low"),
    "year": ("deep", "medium"),
    "replan": ("standard", "high"),
    "integrator": ("standard", "medium"),
    "notes": ("standard", "medium"),
    "companion": ("standard", "medium"),
    "reviewer": ("standard", "medium"),
    "planner": ("deep", "high"),
    "observer": ("deep", "high"),
}


@dataclass
class Answer:
    text: str
    session: str | None
    error: bool
    model: str = ""  # the model that ran, when the provider says it


def workdir():
    """The folder the AI works in: the vault. The setup tests the AI before the vault exists, so then Seahorse's home."""
    if config.VAULT.is_dir():
        return config.VAULT
    config.HOME.mkdir(parents=True, exist_ok=True)
    return config.HOME


def prompt(name: str, **values) -> str:
    """The text of `prompts/<name>.md`, with its `$placeholders` filled in. `$style` is the shared block of rules
    from `prompts/style.md`: how to write a message that is easy to read on a phone."""
    body = (config.PROMPTS / f"{name}.md").read_text(encoding="utf-8")
    common = {"user": config.USER_NAME, "language": i18n.language_name(), "work_tag": config.WORK_TAG,
              "capacity": config.capacity(), "reply_done": i18n.t("reply.done"),
              "reply_later": i18n.t("reply.later"), "reply_mute": i18n.t("reply.mute")}
    if "$measure" in body:
        measure = (config.PROMPTS / f"measure_{config.MEASURE}.md").read_text(encoding="utf-8").rstrip("\n")
        common["measure"] = Template(measure).safe_substitute(common | values)
    if "$style" in body:
        style = (config.PROMPTS / "style.md").read_text(encoding="utf-8").rstrip("\n")
        common["style"] = Template(style).safe_substitute(common | values)
    return Template(body).safe_substitute(common | values)


def _backend():
    if config.PROVIDER == "codex":
        from . import codex
        return codex
    from . import claude
    return claude


def run(text: str, role: str, write: bool = False, session: str | None = None,
        max_turns: int = 80, timeout: int = 3600, web: bool = False) -> Answer:
    """Runs one agent turn in the vault folder.

    - `write`: the agent may create and edit files in the vault, and search the web.
    - `web`: read-only, but with web search.
    - `session`: continue an earlier conversation, for chat questions.
    """
    tier, effort = ROLES[role]
    model = config.MODEL_OVERRIDES.get(tier)
    log.info("ai: provider=%s role=%s tier=%s write=%s web=%s", config.PROVIDER, role, tier, write, web)
    answer = _backend().run(text, tier=tier, effort=effort, model=model, write=write, web=web,
                            session=session, max_turns=max_turns, timeout=timeout)
    if answer.model:
        log.info("ai: role=%s ran on %s", role, answer.model)
        _remember_model(tier, answer.model)
    return answer


def models() -> dict[str, str]:
    """The model that ran last in each tier, such as {"deep": "claude-opus-5-6"}."""
    try:
        found = json.loads(MODELS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {tier: str(found[tier]) for tier in ("fast", "standard", "deep") if found.get(tier)} if isinstance(found, dict) else {}


def model_name(model: str) -> str:
    """"claude-opus-5-6" → "Opus 5.6". Another form stays as it is."""
    m = re.fullmatch(r"claude-([a-z]+)-(\d+(?:-\d{1,2})*)(?:-\d{8})?(?:\[.*\])?", model)
    return f"{m[1].capitalize()} {m[2].replace('-', '.')}" if m else model


def _remember_model(tier: str, model: str) -> None:
    with _models_lock:
        now = models()
        if now.get(tier) == model:
            return
        try:
            MODELS_FILE.parent.mkdir(parents=True, exist_ok=True)
            MODELS_FILE.write_text(json.dumps(now | {tier: model}), encoding="utf-8")
        except OSError as error:  # only /status uses it: the answer still goes out
            log.warning("could not save the name of the model: %s", error)


def refresh() -> str:
    """Updates the CLI of the provider. The names "haiku", "sonnet" and "opus" mean the newest models that the
    installed Claude Code knows, so an old one keeps Seahorse on old models."""
    update = getattr(_backend(), "update", None)
    return update() if update else "nothing to update"


def available() -> tuple[bool, str]:
    """Is the provider installed and logged in? Used by `seahorse doctor` and the setup."""
    return _backend().available()
