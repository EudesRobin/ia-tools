#!/usr/bin/env python3
"""Tests de skills/rapport-conso/rapport_conso.py, sans ccusage ni npm : un
faux ccusage rejoue une sortie JSON enregistree, un faux npm annonce une
version, et IA_TOOLS_CONFIG designe un fichier de parametres utilisateur de test.
Chaque controle est observe en echec sur un cas construit pour echouer
(AGENTS.md, DoD des scripts).

Usage : python tests/test_rapport_conso.py
Code de sortie : 0 si tout passe, 1 sinon.
"""

import datetime as dt
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from inprocess import run_script

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "rapport-conso" / "rapport_conso.py"

# Le faux ccusage echoue si la telemetrie n'est pas desactivee ou si --offline
# manque : le script doit toujours les transmettre.
FAKE_CCUSAGE = '''
import os, sys
args = sys.argv[1:]
if args == ["--version"]:
    print(os.environ.get("FAKE_CCUSAGE_VERSION", "18.0.0"))
    sys.exit(0)
if args[:1] == ["telemetry"]:
    if os.environ.get("FAKE_TELEMETRY_FAIL"):
        sys.exit(1)
    state = os.environ.get("FAKE_TELEMETRY_STATE")
    current = open(state, encoding="utf-8").read() if state else "disabled"
    if args == ["telemetry", "status"]:
        if os.environ.get("CCUSAGE_TELEMETRY_DISABLED"):
            print("Status: disabled by `CCUSAGE_TELEMETRY_DISABLED`")
        elif current == "disabled":
            print("Status: disabled by `ccusage telemetry disable`")
        else:
            print("Status: enabled")
        sys.exit(0)
    if args == ["telemetry", "disable"]:
        open(state, "w", encoding="utf-8").write("disabled")
        print("Telemetry disabled.")
        sys.exit(0)
    sys.exit(6)
if os.environ.get("CCUSAGE_TELEMETRY_DISABLED") != "1" or "--offline" not in args:
    sys.stderr.write("telemetrie active")
    sys.exit(3)
if args[:1] not in (["claude"], ["copilot"]) or args[1:3] != ["daily", "--json"]:
    sys.stderr.write("commande non prevue : " + " ".join(args))
    sys.exit(4)
log = os.environ.get("FAKE_CCUSAGE_LOG")
if log:
    open(log, "w", encoding="utf-8").write(" ".join(args))
mode = os.environ.get("FAKE_CCUSAGE_MODE", "")
if mode == "echec":
    sys.stderr.write("panne simulee")
    sys.exit(5)
if mode == "illisible":
    print("pas du JSON")
    sys.exit(0)
sys.stdout.write(open(os.environ["FAKE_CCUSAGE_JSON"], encoding="utf-8").read())
'''

FAKE_NPM = '''
import os, sys
if os.environ.get("FAKE_NPM_FAIL"):
    sys.exit(1)
if sys.argv[1:] != ["view", "ccusage", "version"]:
    sys.exit(2)
print(os.environ.get("FAKE_NPM_VERSION", "18.0.0"))
'''


def breakdown(name, inp, out, create, read, cost):
    return {"modelName": name, "inputTokens": inp, "outputTokens": out,
            "cacheCreationTokens": create, "cacheReadTokens": read, "cost": cost}


USAGE = {
    "daily": [
        {"date": "2026-12-05", "modelBreakdowns": [
            breakdown("claude-opus-5-5", 100, 400, 500, 9000, 6.0),
            breakdown("claude-haiku-5-5", 50, 150, 300, 1000, 1.0),
        ]},
        {"date": "2026-12-06", "modelBreakdowns": [
            breakdown("claude-opus-5-5", 0, 0, 0, 0, 1.0),
            breakdown("claude-sonnet-5-5", 0, 200, 300, 1000, 2.0),
        ]},
    ],
    "totals": {},
}

SECRET = "VALEUR-SECRETE"


def load_module():
    spec = importlib.util.spec_from_file_location("rapport_conso", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.ccusage = d / "fake_ccusage.py"
        self.ccusage.write_text(FAKE_CCUSAGE, encoding="utf-8")
        self.npm = d / "fake_npm.py"
        self.npm.write_text(FAKE_NPM, encoding="utf-8")
        self.usage = d / "usage.json"
        self.usage.write_text(json.dumps(USAGE), encoding="utf-8")
        self.config = d / "local-config.json"
        self.log = d / "ccusage.log"
        self.env = dict(os.environ, FAKE_CCUSAGE_JSON=str(self.usage),
                        FAKE_CCUSAGE_LOG=str(self.log), IA_TOOLS_CONFIG=str(self.config))
        for k in ("CCUSAGE_TELEMETRY_DISABLED", "FAKE_NPM_FAIL", "DO_NOT_TRACK"):
            self.env.pop(k, None)

    def tearDown(self):
        self.tmp.cleanup()

    def write_config(self, data):
        self.config.write_text(json.dumps(data), encoding="utf-8")

    def run_script(self, *args, npm=None, agent="claude", process=False, **env):
        folder = Path(self.tmp.name)
        return run_script(SCRIPT, *args, "--ccusage", self.ccusage,
                          *(["--agent", agent] if agent else []), "--npm", npm or folder / "absent.py",
                          env=dict(self.env, **env), fakes=folder, process=process)


class Report(Base):
    def test_parity_with_real_process(self):
        """L'execution dans le processus du test donne le resultat d'un vrai lancement."""
        period = ("--depuis", "05/12/2026", "--jusqu-au", "06/12/2026")
        for args, env in ((period, {}), (period, {"FAKE_CCUSAGE_MODE": "echec"}), (("--inconnue",), {})):
            with self.subTest(args=args, env=env):
                inprocess, real = (self.run_script(*args, npm=self.npm, process=p, **env, PYTHONUTF8="1")
                                   for p in (False, True))
                self.assertEqual((inprocess.returncode, inprocess.stdout, inprocess.stderr),
                                 (real.returncode, real.stdout, real.stderr))

    def test_shares_per_model(self):
        r = self.run_script("--depuis", "05/12/2026", "--jusqu-au", "06/12/2026")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = r.stdout
        # total 13 000 tokens (hors cache 2 000), cout 10 $.
        self.assertIn("| claude-opus-5-5 | 76,9 % | 50,0 % | 7,00 $ | 70,0 % |", out)
        self.assertIn("| claude-sonnet-5-5 | 11,5 % | 25,0 % | 2,00 $ | 20,0 % |", out)
        self.assertIn("| claude-haiku-5-5 | 11,5 % | 25,0 % | 1,00 $ | 10,0 % |", out)
        self.assertIn("| **Total** | 100 % | 100 % | 10,00 $ | 100 % |", out)
        self.assertIn("du 05/12/2026 au 06/12/2026", out)
        # Tri par cout decroissant.
        self.assertLess(out.index("opus"), out.index("sonnet"))
        self.assertLess(out.index("sonnet"), out.index("haiku"))

    def test_tokens_per_type(self):
        r = self.run_script("--depuis", "05/12/2026", "--jusqu-au", "06/12/2026")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = r.stdout
        self.assertIn("| Modele | Entree | Sortie | Ecriture cache | Lecture cache | Total |", out)
        self.assertIn("| claude-opus-5-5 | 100 | 400 | 500 | 9 000 | 10 000 |", out)
        self.assertIn("| claude-sonnet-5-5 | 0 | 200 | 300 | 1 000 | 1 500 |", out)
        self.assertIn("| claude-haiku-5-5 | 50 | 150 | 300 | 1 000 | 1 500 |", out)
        self.assertIn("| **Total** | 150 | 750 | 1 100 | 11 000 | 13 000 |", out)
        self.assertIn("abonnements Claude Pro, Max et Team ne facturent pas a l'usage", out)
        self.assertIn("Source : journaux de Claude Code", out)
        self.assertLess(out.index("Periode :"), out.index("Source :"))
        # Chaque tableau comporte son titre, le detail des tokens avant les parts.
        self.assertLess(out.index("**Tokens par type**"), out.index("| Entree"))
        self.assertLess(out.index("| Entree"), out.index("**Parts et cout estime**"))
        self.assertLess(out.index("**Parts et cout estime**"), out.index("| % tokens"))
        self.assertLess(out.index("| Entree"), out.index("| % tokens"))

    def test_dates_passed_to_ccusage(self):
        r = self.run_script("--depuis", "05/12/2026", "--jusqu-au", "06/12/2026")
        self.assertEqual(r.returncode, 0, r.stderr)
        logged = self.log.read_text(encoding="utf-8")
        self.assertIn("--since 20261205", logged)
        self.assertIn("--until 20261206", logged)

    def test_telemetry_disabled_and_offline(self):
        # Le faux ccusage sort en 3 sans ces deux garanties.
        r = self.run_script("--jour", "hier")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_empty_period(self):
        self.usage.write_text(json.dumps({"daily": [], "totals": {}}), encoding="utf-8")
        r = self.run_script("--jour", "aujourdhui")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Aucune consommation", r.stdout)

    def test_ccusage_failure(self):
        r = self.run_script("--jour", "hier", FAKE_CCUSAGE_MODE="echec")
        self.assertEqual(r.returncode, 1)
        self.assertIn("panne simulee", r.stderr)

    def test_unreadable_output(self):
        r = self.run_script("--jour", "hier", FAKE_CCUSAGE_MODE="illisible")
        self.assertEqual(r.returncode, 1)
        self.assertIn("illisible", r.stderr)

    def test_ccusage_missing(self):
        r = run_script(SCRIPT, "--jour", "hier", "--agent", "claude",
                       "--ccusage", Path(self.tmp.name) / "absent.py", env=self.env)
        self.assertEqual(r.returncode, 2)
        self.assertIn("npm install -g ccusage", r.stderr)


class Agents(Base):
    def test_agent_required(self):
        r = self.run_script("--jour", "hier", agent=None)
        self.assertEqual(r.returncode, 1)

    def test_unknown_agent(self):
        r = self.run_script("--jour", "hier", agent="inconnu")
        self.assertEqual(r.returncode, 1)

    def test_copilot_report(self):
        r = self.run_script("--depuis", "05/12/2026", "--jusqu-au", "06/12/2026", agent="copilot")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(self.log.read_text(encoding="utf-8").startswith("copilot daily --json"))
        out = r.stdout
        self.assertIn("Source : journaux de Copilot CLI (ccusage copilot daily)", out)
        self.assertIn("abonnement GitHub Copilot", out)
        self.assertNotIn("Claude Pro", out)
        self.assertIn("| **Total** | 150 | 750 | 1 100 | 11 000 | 13 000 |", out)
        # Cout des credits IA enregistres, et non estime au prix de l'API.
        self.assertIn("| Modele | % tokens | % hors lecture cache | USD credits IA | % USD |", out)
        self.assertIn("1 credit = 0,01 $", out)
        self.assertNotIn("USD estime", out)

    def test_unpriced_model_flagged(self):
        usage = json.loads(json.dumps(USAGE))
        b = breakdown("modele-inconnu", 10, 10, 0, 0, 0.0)
        b["missingPricing"] = True
        usage["daily"][0]["modelBreakdowns"].append(b)
        self.usage.write_text(json.dumps(usage), encoding="utf-8")
        r = self.run_script("--jour", "hier")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("| modele-inconnu (tarif inconnu) | ", r.stdout)
        self.assertIn("Tarif inconnu :", r.stdout)
        self.assertNotIn("claude-opus-5-5 (tarif inconnu)", r.stdout)

    def test_priced_models_not_flagged(self):
        r = self.run_script("--jour", "hier")
        self.assertNotIn("tarif inconnu", r.stdout.lower())

    def test_claude_source(self):
        r = self.run_script("--jour", "hier")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(self.log.read_text(encoding="utf-8").startswith("claude daily --json"))
        self.assertNotIn("GitHub Copilot", r.stdout)

    def test_reset_refused_for_copilot(self):
        self.write_config({"rapport-conso.jour_reset": "lundi",
                           "rapport-conso.heure_reset": "00:00"})
        r = self.run_script("--depuis-reset", agent="copilot")
        self.assertEqual(r.returncode, 1)
        self.assertIn("--agent claude", r.stderr)


class Telemetry(Base):
    def setUp(self):
        super().setUp()
        self.state = Path(self.tmp.name) / "telemetry.txt"

    def test_enabled_is_disabled_once(self):
        self.state.write_text("enabled", encoding="utf-8")
        r = self.run_script("--jour", "hier", FAKE_TELEMETRY_STATE=str(self.state))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith("TELEMETRIE_DESACTIVEE"), r.stdout)
        self.assertEqual(self.state.read_text(encoding="utf-8"), "disabled")
        r = self.run_script("--jour", "hier", FAKE_TELEMETRY_STATE=str(self.state))
        self.assertNotIn("TELEMETRIE", r.stdout)

    def test_already_disabled_silent(self):
        self.state.write_text("disabled", encoding="utf-8")
        r = self.run_script("--jour", "hier", FAKE_TELEMETRY_STATE=str(self.state))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("TELEMETRIE", r.stdout)

    def test_status_failure_does_not_block(self):
        r = self.run_script("--jour", "hier", FAKE_TELEMETRY_FAIL="1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("| **Total** |", r.stdout)


class Arguments(Base):
    def test_until_without_since(self):
        r = self.run_script("--jour", "hier", "--jusqu-au", "06/12")
        self.assertEqual(r.returncode, 1)

    def test_invalid_date(self):
        r = self.run_script("--depuis", "31/02/2026")
        self.assertEqual(r.returncode, 1)
        self.assertIn("date invalide", r.stderr)

    def test_reversed_period(self):
        r = self.run_script("--depuis", "06/12/2026", "--jusqu-au", "05/12/2026")
        self.assertEqual(r.returncode, 1)

    def test_no_period(self):
        r = self.run_script()
        self.assertEqual(r.returncode, 1)

    def test_year_inferred_in_the_past(self):
        mod = load_module()
        today = dt.date(2027, 1, 10)
        self.assertEqual(mod.parse_day("20/12", today), dt.date(2026, 12, 20))
        self.assertEqual(mod.parse_day("05/01", today), dt.date(2027, 1, 5))


class UpdateCheck(Base):
    def test_newer_version_announced(self):
        r = self.run_script("--jour", "hier", npm=self.npm,
                            FAKE_CCUSAGE_VERSION="18.0.0", FAKE_NPM_VERSION="18.1.2")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith(
            "MISE_A_JOUR_DISPONIBLE installee=18.0.0 disponible=18.1.2"), r.stdout)

    def test_same_version_silent(self):
        r = self.run_script("--jour", "hier", npm=self.npm,
                            FAKE_CCUSAGE_VERSION="18.1.2", FAKE_NPM_VERSION="18.1.2")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("MISE_A_JOUR", r.stdout)

    def test_older_registry_silent(self):
        r = self.run_script("--jour", "hier", npm=self.npm,
                            FAKE_CCUSAGE_VERSION="18.10.0", FAKE_NPM_VERSION="18.9.0")
        self.assertNotIn("MISE_A_JOUR", r.stdout)

    def test_npm_failure_does_not_block(self):
        r = self.run_script("--jour", "hier", npm=self.npm, FAKE_NPM_FAIL="1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("MISE_A_JOUR", r.stdout)
        self.assertIn("| **Total** |", r.stdout)


class Reset(Base):
    def test_report_since_reset(self):
        self.write_config({"rapport-conso.jour_reset": "lundi",
                           "rapport-conso.heure_reset": "00:00"})
        r = self.run_script("--depuis-reset")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Periode :", r.stdout)
        self.assertNotIn("lundi", r.stdout)

    def test_last_reset_edges(self):
        mod = load_module()
        os.environ[mod.CONFIG_ENV] = str(self.config)
        try:
            self.write_config({"rapport-conso.jour_reset": "Samedi",
                               "rapport-conso.heure_reset": "10:00"})
            sat = dt.datetime(2026, 12, 5)  # samedi
            self.assertEqual(mod.last_reset(sat.replace(hour=9)), dt.datetime(2026, 11, 28, 10))
            self.assertEqual(mod.last_reset(sat.replace(hour=10)), dt.datetime(2026, 12, 5, 10))
            self.assertEqual(mod.last_reset(sat.replace(hour=11)), dt.datetime(2026, 12, 5, 10))
            self.assertEqual(mod.last_reset(dt.datetime(2026, 12, 6, 8)),
                             dt.datetime(2026, 12, 5, 10))
            self.assertEqual(mod.last_reset(dt.datetime(2026, 12, 11, 23)),
                             dt.datetime(2026, 12, 5, 10))
        finally:
            os.environ.pop(mod.CONFIG_ENV, None)

    def assert_env_error_without_value(self, r):
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        # Insensible a la casse : le script normalise certaines valeurs.
        self.assertNotIn(SECRET.lower(), (r.stdout + r.stderr).lower())

    def test_missing_file(self):
        r = self.run_script("--depuis-reset")
        self.assertEqual(r.returncode, 2)
        self.assertIn("rapport-conso.jour_reset", r.stderr)

    def test_missing_key(self):
        self.write_config({"rapport-conso.jour_reset": "samedi", "autre.cle": SECRET})
        r = self.run_script("--depuis-reset")
        self.assert_env_error_without_value(r)
        self.assertIn("rapport-conso.heure_reset", r.stderr)

    def test_invalid_day_not_printed(self):
        self.write_config({"rapport-conso.jour_reset": SECRET,
                           "rapport-conso.heure_reset": "10:00"})
        r = self.run_script("--depuis-reset")
        self.assert_env_error_without_value(r)
        self.assertIn("invalide", r.stderr)

    def test_install_template_rejected(self):
        """Valeur provisoire ecrite par scripts/install.py : refusee comme invalide,
        cle et format rappeles, valeur jamais restituee."""
        template = "<a renseigner : jour de la semaine, lundi à dimanche>"
        self.write_config({"rapport-conso.jour_reset": template,
                           "rapport-conso.heure_reset": "10:00"})
        r = self.run_script("--depuis-reset")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("rapport-conso.jour_reset", r.stderr)
        self.assertIn("invalide", r.stderr)
        self.assertNotIn("a renseigner", r.stdout + r.stderr)

    def test_invalid_hour_not_printed(self):
        self.write_config({"rapport-conso.jour_reset": "samedi",
                           "rapport-conso.heure_reset": SECRET})
        r = self.run_script("--depuis-reset")
        self.assert_env_error_without_value(r)

    def test_unreadable_file_not_printed(self):
        self.config.write_text("{ " + SECRET, encoding="utf-8")
        r = self.run_script("--depuis-reset")
        self.assert_env_error_without_value(r)
        self.assertIn("illisible", r.stderr)


if __name__ == "__main__":
    result = unittest.main(exit=False, verbosity=1).result
    sys.exit(0 if result.wasSuccessful() else 1)
