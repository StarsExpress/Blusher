"""The `style` check: the rules a formatter cannot see.

A formatter fixes spacing; these are the rules about meaning and shape that it leaves alone: a module
starts with a docstring, every function signature says what it takes and returns, a branch has a blank
line above it, a line stays inside the configured length, a comment and a docstring paragraph end in a
sentence ending, a module constant sits above the functions, and no block is a wall of statements.

The rules are Blusher's own versioned promise. A source that cannot be read or parsed is a finding,
never a silent skip.
"""

from __future__ import annotations

import ast
import io
import re
import tokenize

from blusher.findings import Finding
from blusher.settings import DEFAULT_LINE_LENGTH
from blusher.sources import Source

BRANCH_KEYWORDS = {"elif", "else", "except", "finally"}
IGNORED_TOKEN_TYPES = {
    tokenize.NL,
    tokenize.COMMENT,
    tokenize.INDENT,
    tokenize.DEDENT,
    tokenize.ENCODING,
}
SENTENCE_ENDINGS = (".", "?", "!")
MAX_STATEMENTS_WITHOUT_BLANK_LINE = 6
COMMAND_WORDS = ("python", "pytest", "pip", "git", "blusher")
UPPER_SNAKE_PATTERN = re.compile(r"^_*[A-Z][A-Z0-9_]*$")
CAP_WORDS_PATTERN = re.compile(r"^_*[A-Z][A-Za-z0-9]*$")
COMMENT_DIRECTIVE_PATTERN = re.compile(
    r"^(noqa|fmt:|type:|pragma|pylint|isort|ruff|mypy|pyright|!|-\*-)"
)
# Statements with a body; one of these ending right before the next statement is the nesting case.
COMPOUND_NODES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.With,
    ast.AsyncWith,
    ast.Try,
    ast.Match,
    ast.FunctionDef,
    ast.AsyncFunctionDef,
    ast.ClassDef,
)


class ParsedSource:
    """A file read once: its path as the report shows it, its lines, its tree and its tokens."""

    def __init__(
        self,
        display_path: str,
        lines: list[str],
        tree: ast.Module,
        tokens: list[tokenize.TokenInfo],
    ) -> None:
        self.display_path = display_path
        self.lines = lines
        self.tree = tree
        self.tokens = tokens

    def finding(
        self, line: int, rule: str, message: str, column: int = 1
    ) -> Finding:
        """A `style` finding at a line of this file, named by its rule id."""
        return Finding("style", rule, self.display_path, line, column, message)


def run(
    sources: list[Source], config: object | None = None
) -> list[Finding]:
    """Every style finding in the given sources."""
    line_length = getattr(config, "line_length", DEFAULT_LINE_LENGTH)

    return [
        finding
        for source in sources
        for finding in source_findings(source, line_length)
        if finding.rule not in source.ignored
    ]


def source_findings(source: Source, line_length: int) -> list[Finding]:
    """Every style finding in one source, before the overrides of its path are applied."""
    if source.text is None:
        return [
            Finding(
                "style",
                "unreadable",
                source.display,
                1,
                1,
                f"cannot read the file: {source.error}",
            )
        ]

    try:
        tree = ast.parse(source.text)
        tokens = list(
            tokenize.generate_tokens(io.StringIO(source.text).readline)
        )

    except (SyntaxError, tokenize.TokenError) as error:
        line = getattr(error, "lineno", 1) or 1

        return [
            Finding(
                "style",
                "syntax",
                source.display,
                line,
                1,
                f"cannot parse the file: {error}",
            )
        ]

    parsed = ParsedSource(source.display, source.text.split("\n"), tree, tokens)
    findings: list[Finding] = []
    findings.extend(module_docstring(parsed))
    findings.extend(type_hints(parsed))
    findings.extend(blank_line_before_branches(parsed))
    findings.extend(long_lines(parsed, line_length))

    findings.extend(comment_periods(parsed))
    findings.extend(docstring_periods(parsed))
    findings.extend(constants_above_functions(parsed))
    findings.extend(statement_walls(parsed))
    findings.extend(blank_after_nested(parsed))

    return findings


def function_nodes(tree: ast.AST) -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
    """Every function and method in the tree."""
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]


def function_arguments(
    function: ast.FunctionDef | ast.AsyncFunctionDef,
) -> list[ast.arg]:
    """All parameters of a function, including `*args` and `**kwargs`."""
    arguments = function.args
    parameters = [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]

    if arguments.vararg:
        parameters.append(arguments.vararg)

    if arguments.kwarg:
        parameters.append(arguments.kwarg)

    return parameters


def module_docstring(source: ParsedSource) -> list[Finding]:
    """A module that has code starts with a docstring."""
    if source.tree.body and ast.get_docstring(source.tree) is None:
        return [
            source.finding(1, "module-docstring", "start the module with a docstring")
        ]

    return []


def type_hints(source: ParsedSource) -> list[Finding]:
    """Every function signature hints each parameter and its return."""
    findings: list[Finding] = []

    for function in function_nodes(source.tree):
        missing = [
            parameter.arg
            for parameter in function_arguments(function)
            if parameter.annotation is None and parameter.arg not in ("self", "cls")
        ]

        if missing:
            findings.append(
                source.finding(
                    function.lineno,
                    "type-hints",
                    f"`{function.name}` has no type hint for {', '.join(missing)}",
                )
            )

        if function.returns is None:
            findings.append(
                source.finding(
                    function.lineno,
                    "type-hints",
                    f"`{function.name}` has no return type hint",
                )
            )

    return findings


def has_blank_line_above(lines: list[str], line_number: int) -> bool:
    """Whether the line is preceded by a blank line, looking past comment lines that belong to it."""
    index = line_number - 2

    while index >= 0 and lines[index].strip().startswith("#"):
        index -= 1

    return index < 0 or lines[index].strip() == ""


def blank_line_before_branches(source: ParsedSource) -> list[Finding]:
    """Every `elif`, `else`, `except` and `finally` has a blank line above it."""
    findings: list[Finding] = []
    starts_logical_line = True

    for token in source.tokens:
        if token.type in IGNORED_TOKEN_TYPES:
            continue

        is_branch = (
            token.type == tokenize.NAME and token.string in BRANCH_KEYWORDS
        )

        if starts_logical_line and is_branch:
            if not has_blank_line_above(source.lines, token.start[0]):
                findings.append(
                    source.finding(
                        token.start[0],
                        "blank-before-branch",
                        f"put a blank line before `{token.string}`",
                    )
                )

        starts_logical_line = token.type == tokenize.NEWLINE

    return findings


def long_lines(source: ParsedSource, line_length: int) -> list[Finding]:
    """No line is longer than the configured length."""
    return [
        source.finding(
            number,
            "line-length",
            f"the line is {len(line)} characters; keep it at {line_length} or fewer",
            line_length + 1,
        )
        for number, line in enumerate(source.lines, start=1)
        if len(line) > line_length
    ]


def is_standalone_comment(token: tokenize.TokenInfo) -> bool:
    """A comment on a line of its own, not after code."""
    return token.line[: token.start[1]].strip() == ""


def comment_blocks(source: ParsedSource) -> list[list[tokenize.TokenInfo]]:
    """Comments grouped so that a wrapped sentence is one block; a trailing comment is its own."""
    blocks: list[list[tokenize.TokenInfo]] = []

    for token in source.tokens:
        if token.type != tokenize.COMMENT:
            continue

        previous = blocks[-1][-1] if blocks else None
        continues_block = (
            previous is not None
            and is_standalone_comment(previous)
            and is_standalone_comment(token)
            and token.start[0] == previous.start[0] + 1
            and token.start[1] == previous.start[1]
        )

        if continues_block:
            blocks[-1].append(token)

        else:
            blocks.append([token])

    return blocks


def comment_is_exempt(token: tokenize.TokenInfo) -> bool:
    """A comment a period would change: a shebang, a directive, a divider, or one ending in a URL."""
    text = token.string.lstrip("#").strip()

    if not text or token.string.startswith("#!"):
        return True

    if COMMENT_DIRECTIVE_PATTERN.match(text) or text.startswith(("---", "===")):
        return True

    return text.split()[-1].startswith(("http://", "https://"))


def comment_periods(source: ParsedSource) -> list[Finding]:
    """The last line of every comment block ends with a period (or `?` or `!`)."""
    findings: list[Finding] = []

    for block in comment_blocks(source):
        last = block[-1]
        text = last.string.strip()

        if comment_is_exempt(last) or text.endswith(SENTENCE_ENDINGS):
            continue

        findings.append(
            source.finding(
                last.start[0], "comment-period", "end the comment with a period"
            )
        )

    return findings


def docstring_nodes(
    tree: ast.Module,
) -> list[ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef]:
    """The module, classes and functions that have a docstring."""
    return [
        node
        for node in ast.walk(tree)
        if isinstance(
            node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        )
        and ast.get_docstring(node) is not None
    ]


def docstring_line(node: ast.AST) -> int:
    """The line a node's docstring starts on."""
    body = getattr(node, "body", [])

    return body[0].lineno if body else 1


def paragraph_ends_in_code(paragraph: str) -> bool:
    """A paragraph that ends in a shell command or an indented example, which a period would change."""
    lines = paragraph.splitlines()
    last_line = lines[-1]
    command = re.sub(r"^\s*\d+\.\s*", "", last_line).strip()

    if command.startswith(COMMAND_WORDS):
        return True

    return (
        len(lines) > 1 and lines[0].endswith(":") and last_line.startswith((" ", "\t"))
    )


def docstring_periods(source: ParsedSource) -> list[Finding]:
    """Every prose paragraph of a docstring ends with a period; a lead-in may end with a colon."""
    findings: list[Finding] = []

    for node in docstring_nodes(source.tree):
        docstring = ast.get_docstring(node) or ""
        paragraphs = re.split(r"\n\s*\n", docstring.strip())

        for index, paragraph in enumerate(paragraphs):
            is_code_block = paragraph.startswith((" ", "\t"))
            is_lead_in = paragraph.endswith(":") and index < len(paragraphs) - 1
            is_prose = not (
                is_code_block or is_lead_in or paragraph_ends_in_code(paragraph)
            )

            if not is_prose or paragraph.endswith(SENTENCE_ENDINGS):
                continue

            last_line = paragraph.splitlines()[-1].strip()
            findings.append(
                source.finding(
                    docstring_line(node),
                    "docstring-period",
                    f'end the docstring paragraph "{last_line}" with a period',
                )
            )

    return findings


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


def is_constant_assignment(statement: ast.stmt) -> bool:
    """A module-level assignment whose targets are all UPPER_SNAKE_CASE names."""
    if isinstance(statement, ast.Assign):
        targets = statement.targets

    elif isinstance(statement, ast.AnnAssign):
        targets = [statement.target]

    else:
        return False

    return all(
        isinstance(target, ast.Name)
        and UPPER_SNAKE_PATTERN.match(target.id)
        and not target.id.startswith("__")
        for target in targets
    )


def uses_names(statement: ast.stmt, names: set[str]) -> bool:
    """Whether the statement reads any of the names."""
    return any(
        isinstance(node, ast.Name) and node.id in names for node in ast.walk(statement)
    )


def constants_above_functions(source: ParsedSource) -> list[Finding]:
    """Module constants sit above the first function or class, unless they need one of them."""
    findings: list[Finding] = []
    seen_definition = False
    defined_names = {
        statement.name
        for statement in source.tree.body
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }

    for statement in source.tree.body:
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            seen_definition = True

        elif seen_definition and is_constant_assignment(statement):
            if uses_names(statement, defined_names):
                continue

            findings.append(
                source.finding(
                    statement.lineno,
                    "constants-above-functions",
                    "move the constant above the functions",
                )
            )

    return findings


def statement_lists(tree: ast.Module) -> list[list[ast.stmt]]:
    """Every block of statements in the file: bodies, `else` parts, `finally` parts and handlers."""
    blocks: list[list[ast.stmt]] = []

    for node in ast.walk(tree):
        for attribute in ("body", "orelse", "finalbody"):
            value = getattr(node, attribute, None)

            if isinstance(value, list) and value and isinstance(value[0], ast.stmt):
                blocks.append(value)

    return blocks


def breaks_run(statement: ast.stmt) -> bool:
    """Imports, constants, field declarations and asserts stack up on purpose, so they never count."""
    return isinstance(
        statement, (ast.Import, ast.ImportFrom, ast.AnnAssign, ast.Assert)
    ) or is_constant_assignment(statement)


def statement_walls(source: ParsedSource) -> list[Finding]:
    """No more than a handful of statements in a row without a blank line between them."""
    findings: list[Finding] = []

    for block in statement_lists(source.tree):
        run_start = block[0]
        run_length = 0
        reported = False

        for index, statement in enumerate(block):
            previous = block[index - 1] if index else None
            touches_previous = (
                previous is not None
                and run_length > 0
                and statement.lineno - previous.end_lineno == 1
            )

            if breaks_run(statement):
                run_length = 0
                continue

            if touches_previous:
                run_length += 1

            else:
                run_start = statement
                run_length = 1
                reported = False

            if run_length > MAX_STATEMENTS_WITHOUT_BLANK_LINE and not reported:
                reported = True
                findings.append(
                    source.finding(
                        run_start.lineno,
                        "statement-wall",
                        f"more than {MAX_STATEMENTS_WITHOUT_BLANK_LINE} statements in a "
                        "row; put a blank line between steps",
                    )
                )

    return findings


def block_lists(tree: ast.Module) -> list[list[ast.stmt]]:
    """Every block that belongs to a compound statement, which is what "nested" means here."""
    blocks: list[list[ast.stmt]] = []

    for node in ast.walk(tree):
        if not isinstance(node, COMPOUND_NODES):
            continue

        for attribute in ("body", "orelse", "finalbody"):
            value = getattr(node, attribute, None)

            if isinstance(value, list) and value and isinstance(value[0], ast.stmt):
                blocks.append(value)

        for handler in getattr(node, "handlers", []) or []:
            blocks.append(handler.body)

        for case in getattr(node, "cases", []) or []:
            blocks.append(case.body)

    return blocks


def statement_start_line(statement: ast.stmt) -> int:
    """The first line the statement occupies, counting decorators as part of it."""
    decorators = getattr(statement, "decorator_list", [])

    if decorators:
        return min(decorator.lineno for decorator in decorators)

    return statement.lineno


def blank_after_nested(source: ParsedSource) -> list[Finding]:
    """A nested block that ends must be followed by a blank line before the next statement."""
    findings: list[Finding] = []

    for block in block_lists(source.tree):
        for previous, statement in zip(block, block[1:]):
            if not isinstance(previous, COMPOUND_NODES):
                continue

            start = statement_start_line(statement)
            gap = source.lines[previous.end_lineno : start - 1]

            if any(not line.strip() for line in gap):
                continue

            findings.append(
                source.finding(
                    start,
                    "blank-after-nested",
                    "put a blank line after the nested block",
                )
            )

    return findings
