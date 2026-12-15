"""The `names` check: every name a file binds is spelled the way Python spells it.

A function is `snake_case`, a class is `CapWords`, a bound name is not a known abbreviation, and no
bound name hides a builtin one. The optional `dataframe-name` rule asks a name bound from a pandas
reader to end in `_df`. A source that cannot be read or parsed is a finding, never a silent skip.
"""

from __future__ import annotations

import ast
import builtins
import re

from blusher.findings import Finding
from blusher.settings import (
    DEFAULT_ALLOWED_SHORT_NAMES,
    DEFAULT_DATAFRAME_FACTORIES,
)
from blusher.sources import Source

SNAKE_CASE_PATTERN = re.compile(r"^_*[a-z][a-z0-9_]*_*$")
CAP_WORDS_PATTERN = re.compile(r"^_*[A-Z][A-Za-z0-9]*$")
UPPER_SNAKE_PATTERN = re.compile(r"^_*[A-Z][A-Z0-9_]*$")
BUILTIN_NAMES = frozenset(dir(builtins))
ABBREVIATIONS = {
    "arr",
    "btn",
    "cb",
    "cfg",
    "cnt",
    "conf",
    "ctx",
    "elem",
    "err",
    "fn",
    "idx",
    "msg",
    "num",
    "obj",
    "param",
    "params",
    "req",
    "res",
    "resp",
    "ret",
    "tmp",
    "val",
    "vals",
}
FUNCTION_DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
# Framework names that are not the project's to spell: unittest's lifecycle and NodeVisitor's dispatch.
UNITTEST_METHOD_NAMES = {
    "setUp",
    "tearDown",
    "setUpClass",
    "tearDownClass",
    "asyncSetUp",
    "asyncTearDown",
    "asyncSetUpClass",
    "asyncTearDownClass",
}
VISIT_PATTERN = re.compile(r"^visit_[A-Z][A-Za-z0-9_]*$")
DATAFRAME_RULE = "dataframe-name"
DATAFRAME_SUFFIX = "_df"


def run(
    sources: list[Source], config: object | None = None
) -> list[Finding]:
    """Every naming finding in the given sources."""
    allowed = frozenset(
        getattr(config, "allowed_short_names", DEFAULT_ALLOWED_SHORT_NAMES)
    )
    enabled = frozenset(getattr(config, "extra_rules", ()))
    factories = frozenset(
        getattr(config, "dataframe_factories", DEFAULT_DATAFRAME_FACTORIES)
    )

    return [
        finding
        for source in sources
        for finding in source_findings(source, allowed, enabled, factories)
        if finding.rule not in source.ignored
    ]


def source_findings(
    source: Source,
    allowed: frozenset[str],
    enabled: frozenset[str],
    factories: frozenset[str],
) -> list[Finding]:
    """Every naming finding in one source, before the overrides of its path are applied."""
    if source.text is None:
        return [
            Finding(
                "names",
                "unreadable",
                source.display,
                1,
                1,
                f"cannot read the file: {source.error}",
            )
        ]

    try:
        tree = ast.parse(source.text)

    except SyntaxError as error:
        line = getattr(error, "lineno", 1) or 1

        return [
            Finding(
                "names",
                "syntax",
                source.display,
                line,
                1,
                f"cannot parse the file: {error}",
            )
        ]

    return tree_findings(source.display, tree, allowed, enabled, factories)


def tree_findings(
    display_path: str,
    tree: ast.Module,
    allowed: frozenset[str],
    enabled: frozenset[str],
    factories: frozenset[str],
) -> list[Finding]:
    """Every finding in one parsed file, in line order."""
    findings: list[Finding] = []
    findings.extend(definition_findings(display_path, tree))
    findings.extend(binding_findings(display_path, tree, allowed))

    if DATAFRAME_RULE in enabled:
        findings.extend(dataframe_findings(display_path, tree, factories))

    return sorted(
        findings, key=lambda finding: (finding.line, finding.column, finding.message)
    )


def definition_findings(display_path: str, tree: ast.Module) -> list[Finding]:
    """Function names are snake_case and class names are CapWords."""
    findings: list[Finding] = []

    for node in ast.walk(tree):
        if isinstance(node, FUNCTION_DEFINITIONS):
            if not allowed_function_name(node.name):
                findings.append(
                    Finding(
                        "names",
                        "snake-case",
                        display_path,
                        node.lineno,
                        node.col_offset + 1,
                        f"`{node.name}` is not snake_case",
                    )
                )

        elif isinstance(node, ast.ClassDef):
            if not CAP_WORDS_PATTERN.match(node.name):
                findings.append(
                    Finding(
                        "names",
                        "cap-words",
                        display_path,
                        node.lineno,
                        node.col_offset + 1,
                        f"`{node.name}` is not CapWords",
                    )
                )

    return findings


def allowed_function_name(name: str) -> bool:
    """Whether a function name is one the framework gives, or plain snake_case."""
    if name in UNITTEST_METHOD_NAMES or VISIT_PATTERN.match(name):
        return True

    return bool(SNAKE_CASE_PATTERN.match(name))


def binding_findings(
    display_path: str, tree: ast.Module, allowed: frozenset[str]
) -> list[Finding]:
    """Bound names spell out their words, and none hides a builtin outside a class body."""
    findings: list[Finding] = []

    for line, name, column, may_be_constant, in_class_body in bound_names(tree):
        if name == "_":
            continue

        if is_constant(name, may_be_constant):
            continue

        if is_abbreviation(name, allowed):
            findings.append(
                Finding(
                    "names",
                    "abbreviation",
                    display_path,
                    line,
                    column,
                    f"spell `{name}` out in full",
                )
            )

        if name in BUILTIN_NAMES and not in_class_body:
            findings.append(
                Finding(
                    "names",
                    "builtin-shadow",
                    display_path,
                    line,
                    column,
                    f"`{name}` shadows a Python builtin",
                )
            )

    return findings


def dataframe_findings(
    display_path: str, tree: ast.Module, factories: frozenset[str]
) -> list[Finding]:
    """A name bound from a DataFrame factory ends in `_df`, and `df` alone is too short."""
    findings: list[Finding] = []

    for node in ast.walk(tree):
        call = call_of_assignment(node)

        if call is None or callee_name(call.func) not in factories:
            continue

        if returns_dict(call):
            continue

        findings.extend(dataframe_target_findings(display_path, node))

    return findings


def call_of_assignment(node: ast.AST) -> ast.Call | None:
    """The call an assignment binds, or None when the statement is not one."""
    if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
        return node.value

    if isinstance(node, ast.AnnAssign) and isinstance(node.value, ast.Call):
        return node.value

    return None


def callee_name(function: ast.expr) -> str | None:
    """The name a call is made by: `read_csv` and `pd.read_csv` both give `read_csv`."""
    if isinstance(function, ast.Name):
        return function.id

    if isinstance(function, ast.Attribute):
        return function.attr

    return None


def returns_dict(call: ast.Call) -> bool:
    """Whether the call asks for a dict, as `read_excel(..., sheet_name=None)` does."""
    return any(
        keyword.arg == "sheet_name"
        and isinstance(keyword.value, ast.Constant)
        and keyword.value.value is None
        for keyword in call.keywords
    )


def dataframe_target_findings(display_path: str, node: ast.AST) -> list[Finding]:
    """One finding per name an assignment binds to a DataFrame factory call."""
    findings: list[Finding] = []
    targets = assignment_targets(node)

    for target in targets:
        if is_dataframe_name(target.id):
            continue

        findings.append(
            Finding(
                "names",
                DATAFRAME_RULE,
                display_path,
                target.lineno,
                target.col_offset + 1,
                dataframe_message(target.id),
            )
        )

    return findings


def assignment_targets(node: ast.AST) -> list[ast.Name]:
    """The plain names an assignment binds; a tuple unpack is left alone."""
    if isinstance(node, ast.Assign):
        return [target for target in node.targets if isinstance(target, ast.Name)]

    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return [node.target]

    return []


def is_dataframe_name(name: str) -> bool:
    """A DataFrame name is something spelled out and ending in `_df`."""
    return name != "df" and name.endswith(DATAFRAME_SUFFIX)


def dataframe_message(name: str) -> str:
    """What to say about one DataFrame name."""
    if name == "df":
        return "`df` is too short; name it after what it holds"

    return f"`{name}` should end in `{DATAFRAME_SUFFIX}`"


def class_body_targets(tree: ast.Module) -> set[int]:
    """The identity of every name an assignment binds directly in a class body.

    A class attribute is not a local: `id` on a model does not hide the builtin for code that reads
    it, so `builtin-shadow` leaves it alone. A name inside a method, a parameter or a module-level
    name is still reported.
    """
    targets: set[int] = set()

    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue

        for statement in node.body:
            if isinstance(statement, ast.Assign):
                candidates = statement.targets

            elif isinstance(statement, ast.AnnAssign):
                candidates = [statement.target]

            else:
                continue

            targets.update(
                id(target)
                for target in candidates
                if isinstance(target, ast.Name)
            )

    return targets


def constant_target_ids(tree: ast.Module) -> set[int]:
    """The identity of every name a module-level or class-level assignment binds."""
    scopes = [tree.body]
    scopes.extend(
        node.body for node in ast.walk(tree) if isinstance(node, ast.ClassDef)
    )
    target_ids: set[int] = set()

    for scope in scopes:
        for statement in scope:
            if isinstance(statement, ast.Assign):
                targets = statement.targets

            elif isinstance(statement, ast.AnnAssign):
                targets = [statement.target]

            else:
                continue

            for target in targets:
                target_ids.update(id(node) for node in ast.walk(target))

    return target_ids


def bound_names(tree: ast.Module) -> list[tuple[int, str, int, bool, bool]]:
    """Every name the file binds as (line, name, column, may_be_constant, in_class_body)."""
    constant_ids = constant_target_ids(tree)
    class_targets = class_body_targets(tree)
    names: list[tuple[int, str, int, bool, bool]] = []

    for node in ast.walk(tree):
        if isinstance(node, FUNCTION_DEFINITIONS):
            names.append((node.lineno, node.name, node.col_offset + 1, False, False))

        elif isinstance(node, ast.ClassDef):
            names.append((node.lineno, node.name, node.col_offset + 1, False, False))

        elif isinstance(node, ast.arg):
            names.append((node.lineno, node.arg, node.col_offset + 1, False, False))

        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.append(
                (
                    node.lineno,
                    node.id,
                    node.col_offset + 1,
                    id(node) in constant_ids,
                    id(node) in class_targets,
                )
            )

        elif isinstance(node, ast.ExceptHandler) and node.name:
            names.append((node.lineno, node.name, node.col_offset + 1, False, False))

    return names


def is_constant(name: str, may_be_constant: bool) -> bool:
    """A name that is written as a constant and was bound where a constant belongs."""
    if not may_be_constant:
        return False

    return bool(
        UPPER_SNAKE_PATTERN.match(name) or CAP_WORDS_PATTERN.match(name)
    )


def is_abbreviation(name: str, allowed: frozenset[str]) -> bool:
    """A one-letter name outside the allowlist, or a name with a known abbreviation as a word."""
    stripped = name.strip("_")

    if len(stripped) == 1:
        return stripped not in allowed

    return any(
        word in ABBREVIATIONS for word in stripped.lower().split("_")
    )
