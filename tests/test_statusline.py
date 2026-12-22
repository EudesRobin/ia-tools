"""Tests des status lines de statuslines/claude/ : chaque script recoit un
payload JSON sur son entree standard, sous PowerShell 7 (pwsh), et sa sortie est
comparee a l'affichage attendu (AGENTS.md, DoD des scripts).

Usage : python -m pytest tests/test_statusline.py
"""

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
USAGE_SESSION = ROOT / "statuslines" / "claude" / "usage-session" / "statusline.ps1"

pytestmark = pytest.mark.usefixtures("pwsh")
SEP = " │ "


def context_window(pct, tokens, size=200000):
    """context_window dont current_usage totalise 'tokens' en entree."""
    return {
        "context_window_size": size,
        "used_percentage": pct,
        "current_usage": {
            "input_tokens": tokens // 2,
            "output_tokens": 999,
            "cache_creation_input_tokens": tokens // 4,
            "cache_read_input_tokens": tokens - tokens // 2 - tokens // 4,
        },
    }


OPUS = {"model": {"id": "claude-opus-5-5", "display_name": "Opus"}, "effort": {"level": "high"}}
PREFIX = "Opus (high)" + SEP + "ctx(42%) - (84k/200k)"

# (nom, payload, sortie attendue sans couleurs)
CASES = [
    (
        "abonnement complet",
        {
            **OPUS,
            "context_window": context_window(42, 84000),
            "rate_limits": {
                "five_hour": {"used_percentage": 23.2, "resets_at": 1738425600},
                "seven_day": {"used_percentage": 41.2, "resets_at": 1738857600},
            },
            "cost": {"total_cost_usd": 3.5},
        },
        PREFIX + SEP + "quota 5h (23%)" + SEP + "quota 7j (41%)",
    ),
    (
        "fenetre 5h absente",
        {
            **OPUS,
            "context_window": context_window(42, 84000),
            "rate_limits": {"seven_day": {"used_percentage": 41.2, "resets_at": 1738857600}},
            "cost": {"total_cost_usd": 3.5},
        },
        PREFIX + SEP + "quota 7j (41%)",
    ),
    (
        "facturation API",
        {**OPUS, "context_window": context_window(42, 84000), "cost": {"total_cost_usd": 1.234}},
        PREFIX + SEP + "session ($1.23)",
    ),
    (
        "limite de depense seule",
        {
            **OPUS,
            "context_window": context_window(42, 84000),
            "rate_limits": {"spend_limit": {"used_percentage": 62.8, "resets_at": 1740787200}},
            "cost": {"total_cost_usd": 0.5},
        },
        PREFIX + SEP + "session ($0.50)",
    ),
    (
        "debut de session",
        {
            **OPUS,
            "context_window": {
                "context_window_size": 200000,
                "used_percentage": None,
                "current_usage": None,
            },
            "cost": {"total_cost_usd": 0},
        },
        "Opus (high)" + SEP + "ctx(0%) - (0/200k)",
    ),
    (
        "modele sans effort, contexte etendu",
        {
            "model": {"id": "claude-sonnet-5-5", "display_name": "Sonnet"},
            "context_window": context_window(10, 100000, 1000000),
            "cost": {"total_cost_usd": 0},
        },
        "Sonnet" + SEP + "ctx(10%) - (100k/1M)",
    ),
]


def run(stdin_text: str, colors: bool = False, columns: str | None = None) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in ("NO_COLOR", "COLUMNS")}
    if not colors:
        env["NO_COLOR"] = "1"
    if columns is not None:
        env["COLUMNS"] = columns
    return subprocess.run(
        ["pwsh", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-File", str(USAGE_SESSION)],
        input=stdin_text.encode("utf-8"), capture_output=True, env=env, timeout=60,
    )


class TestUsageSession:
    @pytest.mark.parametrize("name, payload, expected", CASES, ids=[name for name, _, _ in CASES])
    def test_displays(self, name, payload, expected):
        r = run(json.dumps(payload))
        assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
        assert r.stdout.decode("utf-8").strip() == expected
        assert r.stderr == b""

    def test_unreadable_payload(self):
        r = run("pas du JSON")
        assert r.returncode == 0
        assert r.stdout.strip() == b""
        assert r.stderr == b""

    # Largeur visible hors sequences ANSI ; marge de 7 colonnes a droite. "40" et
    # "abc" : largeur trop faible ou illisible, aucun alignement.
    @pytest.mark.parametrize("columns, colors, aligned", [
        ("120", False, True), ("120", True, True), ("40", False, False), ("abc", False, False),
    ])
    def test_right_alignment(self, columns, colors, aligned):
        _, payload, expected = CASES[0]
        empty = 120 - len(expected) - 7 if aligned else 0
        output = run(json.dumps(payload), colors, columns).stdout.decode("utf-8").rstrip("\r\n")
        if empty:
            # Prefixe invisible qui protege les blancs de tete.
            assert output.startswith("\x1b[0m"), repr(output[:10])
            output = output.removeprefix("\x1b[0m")
        assert len(output) - len(output.lstrip(" ")) == empty
        visible = re.sub(r"\x1b\[[0-9;]*m", "", output.lstrip(" "))
        assert visible == expected

    def test_color_by_threshold(self):
        payload = json.dumps({**OPUS, "context_window": context_window(85, 170000)})
        r = run(payload, colors=True)
        assert "\x1b[31m85%\x1b[0m" in r.stdout.decode("utf-8")
