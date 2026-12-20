---
name: pr-release
description: Release the current feature/ or bugfix/ branch. Review its changes, bump the version, open a PR into main and merge it, then make the release build and publish a GitHub release vX.Y.Z with the exe and its checksum, following the process in CLAUDE.md.
argument-hint: "[patch | minor | X.Y.Z]"
disable-model-invocation: true
---

# pr-release

Release the current branch: review it, bump the version, open a pull request into `main`, merge it,
and publish a GitHub release. This follows **Branches and pull requests** and **Releasing** in
CLAUDE.md; if CLAUDE.md now says something different, follow CLAUDE.md.

The argument picks the version: `patch`, `minor`, or an exact `X.Y.Z`. Without one, a `feature/`
branch gets a minor bump and a `bugfix/` branch a patch bump.

Stop and tell the user whenever a step fails. Don't skip a step or work around it. Once the PR is
merged, don't revert anything: report how far you got and what's left.

## 1. Check the starting point

- The current branch must be `feature/<name>` or `bugfix/<name>`. On `main` or any other branch, stop.
- `git status --porcelain` must be empty. If there are uncommitted or untracked files, stop and ask
  whether to commit them on this branch or leave them out. The release build copies untracked files.
- Run `git fetch origin`. If `origin/main` has commits this branch doesn't have, merge
  `origin/main` into the branch and resolve any conflicts. If a conflict is unclear, ask.
- Find the latest release with `gh release list --limit 1`. The version in `pyproject.toml` and in
  `src/e7shop/__init__.py` must match each other and that release's tag. If they don't, stop and
  ask. Work out the new version `X.Y.Z` from it and the argument, and make sure the tag `vX.Y.Z`
  doesn't exist yet.

## 2. Review the branch

- Review `git diff origin/main...HEAD` with the `code-review` skill at `medium`. If that skill isn't
  available, review the diff yourself for correctness bugs and for breaks of CLAUDE.md's rules.
- Fix real problems on the branch and commit the fixes. If a finding needs a decision, such as a
  change in behaviour or a trade-off, stop and ask.
- Note what the review found and what you fixed: it goes in the PR body.

## 3. Check the change in a Windows build

CLAUDE.md: a change is only tested once it has worked in the built exe.

- Run `scripts/build-from-wsl.sh` (in the background: it takes a few minutes). It must pass its
  self-test.
- Unless the user already said in this conversation that they tested the change in the exe, ask
  them to run `%USERPROFILE%\e7shop-build\dist\E7SecretShop.exe` and confirm it works. It asks for
  administrator rights, so only they can start it. Wait for their answer, and stop if it doesn't
  work.

## 4. Bump the version

Set `X.Y.Z` in `pyproject.toml` (`version = "X.Y.Z"`) and `src/e7shop/__init__.py`
(`__version__ = "X.Y.Z"`). Commit only those two files, with the message `Bump the version to X.Y.Z`
and the commit attribution your instructions give.

## 5. Open the pull request

- Push the branch: `git push -u origin <branch>`.
- If the branch already has an open PR (`gh pr view --json number,url,state`), update its body with
  `gh pr edit`. Otherwise, open one with
  `gh pr create --base main --head <branch> --title "<title>" --body-file <file>`. Write the body
  file in your scratchpad, not in the repo.
- Write the body like the earlier PRs (`gh pr list --state merged --limit 3 --json title,body`):
  - what changed and why, grouped under `##` headings;
  - the version bump to `X.Y.Z`;
  - a **Testing** section saying plainly what was checked (self-test, the user's run of the exe)
    and what wasn't;
  - the PR attribution line your instructions give.

## 6. Confirm, then merge

- Draft the release notes now (see step 9), so the user can see them before anything is published.
- Show the user the PR link, the new version, what the review found, and the draft notes. Ask them
  to confirm the merge and the release. Skip the question only if they already said, when they
  started this skill, to go ahead without asking.
- If the PR has checks (`gh pr checks <number>`), wait for them, and stop if any fail.
- Merge with a merge commit, as the earlier PRs were: `gh pr merge <number> --merge`.

## 7. Switch to main

```bash
git switch main && git pull --ff-only origin main
```

Then check:

- `git status --porcelain` is empty: the release build copies untracked files too.
- `pyproject.toml` and `src/e7shop/__init__.py` both say `X.Y.Z`.

## 8. Make the release build

```bash
scripts/build-from-wsl.sh --release
```

Run it in the background. It must pass its self-test, and the self-test output must include
`release build: yes (no debug captures)`. Don't use `--no-admin` for a release.

Then write the checksum next to the exe, in the format `sha256sum` writes:

```bash
cd "$(wslpath "$(cmd.exe /c 'echo %USERPROFILE%' 2>/dev/null | tr -d '\r')")/e7shop-build/dist" && sha256sum E7SecretShop.exe > E7SecretShop.exe.sha256
```

## 9. Write the release notes

Write them to `notes.md` in your scratchpad, not in the repo. Read the latest release first
(`gh release view --json body --jq .body`) and match its shape and tone:

- An opening paragraph, then **What's new**: what changed since the last release. Take it from
  `git log --oneline v<previous>..main` and the merged PRs' descriptions, and write it for players,
  not developers.
- **Running it**: how to start the exe. Put it in a folder of its own and double-click it; Windows
  asks for administrator rights every time. To upgrade, replace the old exe: `config.json` is kept.
  Then say what's new to try.
- **Notes**: it's a release build, so it writes no `debug` folder unless `save_debug` is `true`
  (logs and run records are still written). Add any known limitations.
- **Checksum**: the SHA-256 from `E7SecretShop.exe.sha256`, and that it's also in that file.
- Last, this line, word for word: "Bundles Tesseract OCR 5.4.0 (UB Mannheim build, Apache-2.0);
  some of its DLLs have their own licences, including LGPL (libiconv) and GPL (libjbig)."

If you drafted the notes in step 6, fill in the checksum and anything that changed since.

## 10. Publish the release

Run `gh` from the repository, not from the `dist` folder: `gh` needs the git repository to know
which GitHub repo to publish to. Give the files by their full paths:

```bash
dist="$(wslpath "$(cmd.exe /c 'echo %USERPROFILE%' 2>/dev/null | tr -d '\r')")/e7shop-build/dist"
gh release create vX.Y.Z --target main --title vX.Y.Z --notes-file <scratchpad>/notes.md "$dist/E7SecretShop.exe" "$dist/E7SecretShop.exe.sha256"
```

## 11. Check and report

- Run `gh release view vX.Y.Z --json url,tagName,assets`. It must list both `E7SecretShop.exe` and
  `E7SecretShop.exe.sha256`, and the exe's size must match the local file.
- Tell the user the release link, the version, and the merged PR, plus anything you skipped or
  couldn't check.
