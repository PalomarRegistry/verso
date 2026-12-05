# Palomar's Verso

This fork of [leanprover/verso](https://github.com/leanprover/verso) holds the Verso that
[Palomar](https://palomar-registry.org) renders Challenges with. Palomar renders each Challenge
with a Verso built by the submission's own Lean, and an upstream Verso release never receives the
fixes made after it. So each Lean version Palomar supports has a branch here:

- `palomar/<tag>` starts at upstream's `<tag>` release (for a stable patch release with no Verso
  release of its own, the release line's `vX.Y.0`), and carries each fix in PalomarSubmission's
  `verso-toolchains.json` `required_fixes` that the release predates, as a `git cherry-pick -x`
  of the upstream commit. It carries nothing else.
- PalomarSubmission's `verso-toolchains.json` pins each branch's exact commit and lists the
  required fixes it contains. Its CI checks that every branch in the support window contains every
  required fix, that every pinned commit builds and passes the fixtures for its fixes, and that no
  branch or fix is dropped; a daily workflow there checks that the window is current.

This branch, `palomar-ci`, is the default branch. It holds no Verso code, only the fixture tests.

## Fixture tests

`fixtures/` has one small Challenge per Verso bug that a required fix addresses.
`.github/workflows/fixtures.yml` renders every fixture with every `palomar/*` branch, daily, on
changes to this branch, and on manual dispatch, with `scripts/render_fixtures.py`; for a branch
with an entry in PalomarSubmission's `verso-toolchains.json`, it renders the fixtures for the fixes
that entry lists. That script
builds the fixture's `:literate` facet and runs `verso-html` on it alone, as Palomar's renderer
does, then checks that each docstring listed in `fixture.json` is rendered once and that Verso's
search index files it under its own declaration and no other.

Run it locally against a checkout of a branch:

```sh
python3 scripts/render_fixtures.py --verso ../verso-palomar-v4.35.0 --work /tmp/fixtures
python3 scripts/render_fixtures.py --verso ... --work ... --only dotted-structure-docstring
```

## Adding a fix

1. Add a fixture: a directory `fixtures/<name>/` with a root module `<Module>.lean` (and any
   modules under `<Module>/`) that triggers the bug, and a `fixture.json`:

   ```json
   {
     "description": "What went wrong, in a sentence or two.",
     "upstream_fixes": ["<full upstream commit id>"],
     "module": "<Module>",
     "mathlib": false,
     "docstrings": [
       {"text": "A docstring in the fixture.", "declaration": "Full.Name"}
     ]
   }
   ```

   Set `"mathlib": true` to build against Mathlib at the branch's release tag. A docstring entry
   may name a different `"module"` of the fixture, and may say `"indexed": false` when Verso
   renders it without indexing it. Check that the fixture fails on a branch without the fix.
2. Add the upstream commit to `required_fixes` in PalomarSubmission's `verso-toolchains.json`.
   Its CI is red until every branch in the window has the fix.
3. On each window branch whose release predates the fix (and on any kept branch that should get
   it too):

   ```sh
   git switch palomar/<tag>
   git cherry-pick -x <upstream commit>
   git push origin palomar/<tag>
   ```

   Resolve any conflict by adapting the fix to the release, and say how in the commit message,
   above the `(cherry picked from commit ...)` line.
4. Dispatch this workflow, then update the pinned commits in `verso-toolchains.json` and add the
   fix to each updated entry's `fixes`.

## Lean versions in and out of the window

PalomarSubmission's `verso-toolchains.json` records the support window: the Lean versions whose
branches must carry every required fix. Its daily `Verso toolchains` workflow opens an issue when
the window changes. For a version entering it, push `palomar/<tag>` from upstream's `<tag>` with
the required fixes it lacks, then add it to `verso-toolchains.json` and its window.

Branches are never retired. A version that leaves the window keeps its branch here and its entry
in `verso-toolchains.json`, and Palomar keeps rendering it with that branch, so a version only ever
gains fixes. Leaving the window only means that new required fixes are no longer mandatory for it.
Each entry's `fixes` lists the required fixes its commit contains, and the fixtures for exactly
those fixes keep running on its branch, here and in PalomarSubmission's CI. Never delete or
rewrite a `palomar/*` branch; PalomarSubmission's CI fails when a branch has no entry or an entry
loses a fix.
