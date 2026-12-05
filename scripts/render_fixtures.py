#!/usr/bin/env python3
"""Render each fixture Challenge with one Verso checkout, the way Palomar does.

Every fixture is a small Lean library under ``fixtures/<name>/`` with a
``fixture.json`` that names its root module and the docstrings it declares.
For one Verso checkout (a ``palomar/*`` branch), this script makes a Lake
project that requires that Verso (and Mathlib at the matching release tag when
a fixture needs it), then for each fixture runs ``lake build <lib>:literate``
and ``lake exe verso-html`` on that fixture's literate output alone, and checks
that every listed docstring is rendered exactly once on its module's page and
that Verso's search index files it under its own declaration and no other.
A docstring that Verso renders but does not index (as for a constant whose
only definition site is an attribute keyword) is marked ``"indexed": false``.

Given PalomarSubmission's ``verso-toolchains.json`` and the Lean version of
the checkout's entry, only the fixtures for fixes that entry lists are run: a
branch outside Palomar's support window is kept forever with the fixes it has,
and newer fixes are not required of it. Verso itself is always built.

Exit status is 0 when every selected fixture renders and passes its checks.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MATHLIB_URL = "https://github.com/leanprover-community/mathlib4"
TOOLCHAIN_RE = re.compile(r"^leanprover/lean4:(v[0-9]+\.[0-9]+\.[0-9]+(?:-rc[0-9]+)?)$")
MODULE_RE = re.compile(r"^[A-Z][A-Za-z0-9]*$")
FIXTURE_KEYS = {"description", "upstream_fixes", "module", "mathlib", "docstrings"}


class FixtureError(Exception):
    pass


def load_fixture(directory: Path) -> dict:
    data = json.loads((directory / "fixture.json").read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != FIXTURE_KEYS:
        raise FixtureError(f"{directory.name}: fixture.json must have exactly {sorted(FIXTURE_KEYS)}")
    if not isinstance(data["module"], str) or not MODULE_RE.fullmatch(data["module"]):
        raise FixtureError(f"{directory.name}: module must be one capitalised Lean name component")
    if not (directory / f"{data['module']}.lean").is_file():
        raise FixtureError(f"{directory.name}: {data['module']}.lean is missing")
    if not isinstance(data["mathlib"], bool):
        raise FixtureError(f"{directory.name}: mathlib must be true or false")
    fixes = data["upstream_fixes"]
    if not isinstance(fixes, list) or not fixes or not all(
        isinstance(c, str) and re.fullmatch(r"[0-9a-f]{40}", c) for c in fixes
    ):
        raise FixtureError(f"{directory.name}: upstream_fixes must list full upstream commit ids")
    docstrings = data["docstrings"]
    if not isinstance(docstrings, list) or not docstrings:
        raise FixtureError(f"{directory.name}: docstrings must be a non-empty list")
    for entry in docstrings:
        if (
            not isinstance(entry, dict)
            or not {"text", "declaration"} <= set(entry) <= {"text", "declaration", "module", "indexed"}
            or not all(isinstance(entry[k], str) and entry[k] for k in set(entry) - {"indexed"})
            or not isinstance(entry.get("indexed", True), bool)
        ):
            raise FixtureError(f"{directory.name}: each docstring needs text and declaration")
    return data


def run(command: list[str], cwd: Path, log: Path) -> int:
    print("+", " ".join(command), flush=True)
    # Mathlib's post-update hook would fetch its whole cache; fetch only what
    # the fixtures import, below.
    env = {**os.environ, "MATHLIB_NO_CACHE_ON_UPDATE": "1"}
    with log.open("a", encoding="utf-8") as handle:
        handle.write(f"$ {' '.join(command)}\n")
        handle.flush()
        proc = subprocess.run(command, cwd=cwd, stdout=handle, stderr=subprocess.STDOUT, env=env)
    return proc.returncode


def tail(path: Path, lines: int = 40) -> str:
    return "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:])


def release_tag(verso: Path) -> str:
    toolchain = (verso / "lean-toolchain").read_text(encoding="utf-8").strip()
    match = TOOLCHAIN_RE.fullmatch(toolchain)
    if match is None:
        raise FixtureError(f"Verso's lean-toolchain {toolchain!r} is not a Lean release")
    return match.group(1)


def mathlib_commit(tag: str) -> str:
    out = subprocess.run(
        ["git", "ls-remote", MATHLIB_URL, f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}"],
        check=True, capture_output=True, text=True,
    ).stdout
    refs = dict(reversed(line.split("\t")) for line in out.splitlines() if "\t" in line)
    commit = refs.get(f"refs/tags/{tag}^{{}}") or refs.get(f"refs/tags/{tag}")
    if not commit:
        raise FixtureError(f"Mathlib has no {tag} tag for this toolchain")
    return commit


def mathlib_imports(directory: Path) -> set[str]:
    found = set()
    for source in directory.rglob("*.lean"):
        for match in re.finditer(r"^(?:public\s+)?import\s+(Mathlib(?:\.[A-Za-z0-9_]+)+)",
                                 source.read_text(encoding="utf-8"), re.M):
            found.add(match.group(1))
    return found


def lakefile(verso: Path, mathlib: str | None, fixtures: list[tuple[Path, dict]]) -> str:
    lines = ['name = "PalomarVersoFixtures"', ""]
    if mathlib is not None:
        lines += ["[[require]]", 'name = "mathlib"', f'git = "{MATHLIB_URL}.git"',
                  f'rev = "{mathlib}"', ""]
    lines += ["[[require]]", 'name = "verso"', f"path = {json.dumps(str(verso))}", ""]
    for directory, data in fixtures:
        lines += ["[[lean_lib]]", f'name = "{data["module"]}"',
                  f"srcDir = {json.dumps(str(directory))}", f'roots = ["{data["module"]}"]', ""]
    return "\n".join(lines)


def search_documents(output: Path) -> list[dict]:
    """The full-text search documents verso-html wrote, each with its declaration."""
    documents = []
    for index in sorted((output / "-verso-search").glob("searchIndex_*.js")):
        match = re.search(r"\.resolve\((\{.*\})\);?\s*$", index.read_text(encoding="utf-8"), re.S)
        if match is None:
            raise FixtureError(f"{index.name} is not a search index chunk")
        for document_id, document in json.loads(match.group(1)).items():
            documents.append({"id": document_id, **document})
    return documents


def check_output(work: Path, output: Path, data: dict) -> list[str]:
    """Each docstring is rendered once and indexed with its own declaration only."""
    problems = []
    pages: dict[str, str] = {}
    for module in sorted({e.get("module", data["module"]) for e in data["docstrings"]}):
        page = output.joinpath(*module.split("."), "index.html")
        if not page.is_file():
            problems.append(f"no page for module {module} at {page.relative_to(work)}")
            continue
        pages[module] = html.unescape(page.read_text(encoding="utf-8"))
    documents = search_documents(output)
    for entry in data["docstrings"]:
        text, declaration = entry["text"], entry["declaration"]
        page = pages.get(entry.get("module", data["module"]))
        if page is None:
            continue
        count = page.count(text)
        if count != 1:
            problems.append(f"the docstring of {declaration} is rendered {count} times, not once")
        holders = sorted({d.get("header") for d in documents if text in d.get("contents", "")})
        wrong = [holder for holder in holders if holder != declaration]
        if wrong:
            problems.append(f"the docstring of {declaration} is indexed under {', '.join(map(str, wrong))}")
        if entry.get("indexed", True) and declaration not in holders:
            problems.append(f"the docstring of {declaration} is not indexed under {declaration}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--verso", required=True, help="Verso checkout to render with")
    parser.add_argument("--work", required=True, help="empty directory for the Lake project")
    parser.add_argument("--fixtures", default=str(ROOT / "fixtures"))
    parser.add_argument("--only", action="append", default=[], help="fixture name to run")
    parser.add_argument("--manifest", help="PalomarSubmission's verso-toolchains.json")
    parser.add_argument("--tag", help="the Lean version of this checkout's entry in --manifest")
    args = parser.parse_args()
    if (args.manifest is None) != (args.tag is None):
        raise FixtureError("--manifest and --tag go together")

    verso = Path(args.verso).resolve(strict=True)
    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    fixture_root = Path(args.fixtures).resolve(strict=True)
    names = args.only or sorted(p.name for p in fixture_root.iterdir() if (p / "fixture.json").is_file())
    fixtures = [(fixture_root / name, load_fixture(fixture_root / name)) for name in names]
    if args.manifest is not None:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        entry = manifest.get("toolchains", {}).get(args.tag)
        if entry is None:
            print(f"verso-toolchains.json has no {args.tag} entry yet; running every fixture", flush=True)
        else:
            has = set(entry["fixes"])
            for directory, data in fixtures:
                if not set(data["upstream_fixes"]) <= has:
                    print(f"{directory.name}: skipped, {args.tag} does not list every fix it tests", flush=True)
            fixtures = [(d, data) for d, data in fixtures if set(data["upstream_fixes"]) <= has]
    if len({data["module"] for _, data in fixtures}) != len(fixtures):
        raise FixtureError("two fixtures share a root module")

    tag = release_tag(verso)
    needs_mathlib = any(data["mathlib"] for _, data in fixtures)
    mathlib = mathlib_commit(tag) if needs_mathlib else None
    print(f"Verso {tag} at {verso}; Mathlib {mathlib or 'not needed'}", flush=True)
    shutil.copyfile(verso / "lean-toolchain", work / "lean-toolchain")
    (work / "lakefile.toml").write_text(lakefile(verso, mathlib, fixtures), encoding="utf-8")
    setup_log = work / "setup.log"
    if run(["lake", "update"], work, setup_log):
        print(tail(setup_log))
        return 1
    if mathlib is not None:
        wanted = sorted(set().union(*(mathlib_imports(d) for d, data in fixtures if data["mathlib"])))
        if run(["lake", "exe", "cache", "get", *wanted], work, setup_log):
            print(tail(setup_log))
            return 1
    if run(["lake", "build", "verso-html"], work, setup_log):
        print(tail(setup_log))
        return 1

    failures: dict[str, list[str]] = {}
    for directory, data in fixtures:
        name = directory.name
        print(f"::group::{name}", flush=True)
        log = work / f"{name}.log"
        module = data["module"]
        problems: list[str] = []
        if run(["lake", "build", f"{module}:literate"], work, log):
            problems.append("lake build :literate failed:\n" + tail(log))
        else:
            literate = work / ".lake" / "build" / "literate"
            selected = work / "literate" / name
            shutil.rmtree(selected, ignore_errors=True)
            selected.mkdir(parents=True)
            if (literate / module).is_dir():
                shutil.copytree(literate / module, selected / module)
            for suffix in (".json",):
                single = literate / f"{module}{suffix}"
                if single.is_file():
                    shutil.copyfile(single, selected / single.name)
            output = work / "html" / name
            shutil.rmtree(output, ignore_errors=True)
            output.mkdir(parents=True)
            if run(["lake", "exe", "verso-html", str(selected), str(output)], work, log):
                problems.append("verso-html failed:\n" + tail(log))
            else:
                problems.extend(check_output(work, output, data))
        print("::endgroup::", flush=True)
        if problems:
            failures[name] = problems
            for problem in problems:
                print(f"::error title={name}::{problem.splitlines()[0]}")
                print(problem)
        else:
            print(f"{name}: ok")
    print(f"{len(fixtures) - len(failures)} of {len(fixtures)} fixtures rendered correctly with Verso {tag}")
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except FixtureError as error:
        print(f"::error::{error}")
        sys.exit(2)
