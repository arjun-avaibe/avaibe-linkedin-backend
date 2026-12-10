"""The structure rules from docs/architecture.md, checked on every test run (and in CI).

If one fails, move the code to the right place instead of loosening the rule. A service that needs an HTTP status
raises its own error and the view turns it into one; an integration that needs data gets it passed in.
"""

import ast
import re
from pathlib import Path

from django.test import SimpleTestCase

ROOT = Path(__file__).resolve().parents[2]

# The layers, top to bottom. Each may import the ones below it, never the ones above:
#   api  ->  auth, serializers  ->  services  ->  schemas  ->  integrations  ->  models  ->  common, conf, constants
APP = ("core.api", "apps.accounts.auth", "apps.content.serializers", "core.services", "core.schemas", "core.integrations", "core.models")
FORBIDDEN = {
    "core/api": ("dev_tools",),
    "core/auth": ("core.api", "apps.content.serializers"),
    "apps/content/serializers.py": ("core.api", "apps.accounts.auth"),
    "core/services": ("core.api", "apps.accounts.auth", "apps.content.serializers"),
    "core/schemas": ("core.api", "apps.accounts.auth", "apps.content.serializers", "core.services", "core.integrations"),
    "core/integrations": ("core.api", "apps.accounts.auth", "apps.content.serializers", "core.services", "core.schemas", "core.models"),
    "core/models": ("core.api", "apps.accounts.auth", "apps.content.serializers", "core.services", "core.schemas", "core.integrations"),
    "core/common": APP,
    "core/constants": (*APP, "common", "common.conf"),  # plain values: imports nothing from the app
    "core/management": ("core.api",),
    "core": ("dev_tools",),  # production code never depends on development tools
}

# Removed for good (see docs/architecture.md, "Decisions"). Bringing one back is a product decision, not a refactor.
REMOVED = {
    r"\bLinkedInConnection\b|\bOAuthState\b|member_client|w_member_social": "publishing to personal LinkedIn profiles",
    r"\bLoginAttempt\b": "the plain-email sign-in log (use ratelimit.SIGNIN_FAILED_EMAIL)",
    r"\bimport_legacy\b|LEGACY_DATABASE_URL": "the one-off import from the old FastAPI database",
}


# The app works for any company and market (Settings -> Market). A country, time zone or currency written into the code
# would quietly assume one market again; it belongs in the presets (common/constants/markets.py) or the company's profile.
MARKET_WORDS = r"\b(UAE|Asia/Dubai|AED)\b"
MARKET_WORDS_ALLOWED = {
    "common/constants/markets.py": "the presets: the one place for country, zone and currency values",
    "apps/content/services/calendar_data.py": "the dates of each country's calendar (holiday names like UAE National Day)",
}


# Called by Django or DRF by name, never from our code (for the dead-code check)
FRAMEWORK_CLASSES = {"Meta", "Command", "IsSignedIn"}
FRAMEWORK_CLASS_ENDINGS = ("Admin", "Config", "Middleware", "Backend", "Validator", "Filter", "Authentication")
FRAMEWORK_METHODS = {
    "handle",
    "add_arguments",
    "authenticate",
    "authenticate_header",
    "has_permission",
    "has_add_permission",
    "has_change_permission",
    "has_perm",
    "has_perms",
    "has_module_perms",
    "create_superuser",
    "validate",
    "get_help_text",
    "send_messages",
}


def _files(package: str):
    path = ROOT / package
    files = [path] if path.suffix == ".py" else path.rglob("*.py")
    for f in files:
        rel = f.relative_to(ROOT).as_posix()
        if "/tests/" not in rel and "/migrations/" not in rel:
            yield f, rel


def imports(path: Path) -> list[tuple[int, str]]:
    out = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            out.append((node.lineno, node.module))
        elif isinstance(node, ast.Import):
            out += [(node.lineno, a.name) for a in node.names]
    return out


class StructureTests(SimpleTestCase):
    def test_imports_point_down_the_layers(self):
        problems = []
        for package, banned in FORBIDDEN.items():
            for f, rel in _files(package):
                for line, mod in imports(f):
                    if any(mod == b or mod.startswith(b + ".") for b in banned):
                        problems.append(f"{rel}:{line} imports {mod}")
        self.assertEqual(problems, [], "Imports against the layer rule (docs/architecture.md):\n" + "\n".join(problems))

    def test_settings_are_read_in_one_place(self):
        """core reads the environment only in common/conf.py (Django settings: config/settings/)."""
        problems = [
            rel for f, rel in _files("core") if rel != "common/conf.py" and re.search(r"\bos\.(environ|getenv)\b", f.read_text(encoding="utf-8-sig"))
        ]
        self.assertEqual(problems, [], "Read the setting in common/conf.py instead:\n" + "\n".join(problems))

    def test_no_dead_code(self):
        """No function, class or method that nothing uses (vulture; tests and dev_tools count as users). Django and
        Pydantic call some by name, so those are allowed by name below. Delete dead code; don't add it here."""
        try:
            import vulture
        except ImportError:
            self.skipTest("vulture is installed from requirements-dev.txt")
        v = vulture.Vulture()
        v.scavenge([str(ROOT / "core"), str(ROOT / "config"), str(ROOT / "dev_tools")], exclude=["*/migrations/*"])
        dead = []
        for item in v.get_unused_code(min_confidence=60):
            rel = Path(item.filename).resolve().relative_to(ROOT).as_posix()
            if "/tests/" in rel or item.typ not in ("function", "class", "method"):
                continue
            if item.typ == "class" and (item.name in FRAMEWORK_CLASSES or item.name.endswith(FRAMEWORK_CLASS_ENDINGS)):
                continue
            if item.typ == "method" and (item.name in FRAMEWORK_METHODS or item.name.startswith("_")):  # _x: Pydantic validators
                continue
            dead.append(f"{rel}:{item.first_lineno} {item.typ} {item.name}")
        self.assertEqual(dead, [], "Unused code (delete it):\n" + "\n".join(dead))

    def test_removed_features_stay_removed(self):
        problems = []
        for package in ("core", "config", "dev_tools"):
            for f, rel in _files(package):
                text = f.read_text(encoding="utf-8-sig")
                problems += [f"{rel}: {why}" for pattern, why in REMOVED.items() if re.search(pattern, text)]
        self.assertEqual(problems, [], "Code for a removed feature (see docs/architecture.md, Decisions):\n" + "\n".join(problems))

    def test_no_fixed_market_in_the_code(self):
        problems = []
        for package in ("core", "config"):
            for f, rel in _files(package):
                if rel in MARKET_WORDS_ALLOWED:
                    continue
                for n, line in enumerate(f.read_text(encoding="utf-8-sig").splitlines(), 1):
                    if re.search(MARKET_WORDS, line):
                        problems.append(f"{rel}:{n}: {line.strip()[:100]}")
        self.assertEqual(
            problems, [], "A fixed market in the code; use the market profile (apps/workspace/services/market.py):\n" + "\n".join(problems)
        )
