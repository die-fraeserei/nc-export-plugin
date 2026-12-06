# NC Export: Design

## Context

CAM operations are organized as setup (= holding/position) > folder (= tool). Posting each folder by hand is slow and
error-prone. The add-in asks for setups, target folder and post, then exports consistently named files. The project
directory is empty (greenfield, not a git repo).

Checked against the local API stubs (Fusion 2706.1.17). Not yet run in Fusion: the `fusion` MCP server was unreachable.

## Decisions

| Topic                                          | Behavior                                                                                                                      |
|------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------|
| File name                                      | `<SETUP-NO>-<FOLDER-NO>-<SETUP>-<FOLDER>` + the post's extension                                                              |
| Setup number                                   | Position among the *selected* setups, in browser order, from 1. Changing the selection can change names                       |
| Folder number                                  | Position among the setup's top-level folders, from 1. Folders without active operations produce no file but keep their number |
| Sanitizing                                     | Each character outside `[A-Za-z0-9]` becomes `-` (umlauts too). Then runs of `-` in the resulting name collapse to one        |
| Nested folders                                 | Flattened into their top-level folder's file                                                                                  |
| Operations / patterns directly under a setup   | One file per setup, named `<SETUP-NO>-<SETUP>` (no folder number or name). Assumed to use one tool. Not a problem or warning  |
| Suppressed items                               | Ignored everywhere: regeneration, tool check, posting                                                                         |
| Outdated operations                            | Regenerated before export, only in exported files                                                                             |
| Failed regeneration or mixed tools in a folder | Abort before any file is written                                                                                              |
| Overwrite off and a target exists              | List all conflicts, write nothing                                                                                             |
| NC Programs                                    | Kept and reused, identified by attribute, not name                                                                            |
| Posts                                          | Local + cloud libraries                                                                                                       |

Defaults I chose: numbers are not zero-padded; two targets with the same name (case-insensitive) abort; target folder
must exist; a failed operation means `hasError` or no valid toolpath after regeneration; operations with only warnings (
`hasWarning`) are exported and listed in the summary. Stale files from earlier selections are never deleted.

## API gaps and workarounds

1. **No directory input in command dialogs**: read-only text field plus "Browse..." button opening
   `ui.createFolderDialog()`.
2. **Setups can't be picked with a selection input**: table with one checkbox row per setup.
3. **No list of "registered" posts**: walk `PostLibrary.childFolderURLs` / `childAssetURLs` from
   `urlByLocation(Local|Cloud)`; key the dropdown by URL. An unavailable cloud library (offline) must not break the
   dialog.
4. **`CAM.postProcess` is retired**: use `ncPrograms.createInput/add`, `postConfiguration`,
   `NCProgram.postProcess(options)`.
5. **Default post behavior silently omits invalid operations**: set `PostProcessExecutionBehavior_Fail`. Verify live
   that suppressed operations don't trigger it.
6. **Several posts, no transaction**: post into a temp directory, after all succeed, copy into the target folder under
   temporary names, then put them in place; set the NC Programs' output folder to the real target. A failed move is
   reported with what was and wasn't moved.
7. **Toolpath generation is asynchronous** and may stall inside a command transaction: the dialog's execute handler only
   collects settings and fires a custom event (when the dialog is destroyed; repeated from a worker thread if Fusion
   reports that it was not queued, with a token so a job runs only once); the job runs after the command ends, polling
   `GenerateToolpathFuture` with `adsk.doEvents()`.
8. **Exporting changes the document**: the user must save to keep NC Programs and stored settings.

### Observed in Fusion 2706.1.17

- `Application.fireCustomEvent` returned `False`, yet the event was delivered (directly or by a retry; not
  distinguished). Do not treat `False` as failure.
- `PostLibrary.doesPathExist` returned `False` for the local library root, which can be listed. Do not use it as a
  precondition.
- `childAssetURLs` raises "Given URL does not point to an existing folder" for a cloud library that has no folder.
- NC Programs (found with `tools/NCProbe`): `nc_program_filename` excludes the extension, which Fusion appends. Posting
  overwrites without asking. Non-ASCII paths, names like `1-1-Top-A` as program name, renaming, and attributes work.
  `filteredOperations` was empty although posting succeeded. `operations` lists the folder plus its operations.
  `nc_program_openInEditor` is on by default.
- NC Programs posted through the API are shown as out of date in the browser, also when nothing is changed after posting (`tools/NCStatusProbe`, variants A-F). Hand-posted NC Programs carry post warnings, API-posted ones carry none. Cause unknown; the files match hand-posted ones.
- A table's `minimumVisibleRows` must not exceed its current `maximumVisibleRows` (default 4).

## Structure

```
NCExport/                  # folder loaded by Fusion
  NCExport.py              # run/stop
  NCExport.manifest
  commands/export_dialog.py  # button in Manufacture, dialog, events
  commands/progress.py       # progress dialog
  commands/export_job.py     # runs the export after the dialog closed
  core/                    # no adsk imports, unit-testable
    model.py  naming.py  planner.py  preview.py  files.py  settings.py  validation.py
  fusion/                  # all adsk.cam access
    reader.py  posts.py  toolpaths.py  nc_programs.py  settings.py
  resources/               # icons
tools/NCProbe/             # script that records NC Program behavior
tools/commit_msg.py        # Conventional Commits check (CI and git hook)
tests/                     # plain unittest
docs/design.md  docs/usage.md
.githooks/commit-msg       # local hook, rejects non-conventional commit messages
.github/workflows/         # ci.yml: commit and PR title check, tests, release
.github/dependabot.yml     # weekly GitHub Actions updates
release-please-config.json  .release-please-manifest.json  CHANGELOG.md (generated)
```

Flow: `reader` (Fusion to plain dataclasses) > `planner` (targets, names) > `validation` > `toolpaths` > `nc_programs`.
The preview table and the export use the same planner, so preview always equals result.

NC Program reuse: attribute group `NCExport`, key = setup + folder `operationId` (setup only, for operations directly
under it). Posting passes the top-level folder (or the setup's direct operations and patterns) to `operations`, so
order, nesting and patterns stay native; `operations` is checked for unexpected active operations. The program name,
file name, post, output folder and order are set on every export, so changes made by hand in these NC Programs are lost.

## Releases and commit messages

Development is trunk-based: commits go directly to `main`. Releases are made by
[Release Please](https://github.com/googleapis/release-please) from the commit messages, so **every commit on `main`
must follow [Conventional Commits](https://www.conventionalcommits.org/)**: `<type>[(scope)][!]: <description>`.

| Type                                                        | Effect on the version               |
|-------------------------------------------------------------|-------------------------------------|
| `feat`                                                      | minor (`0.1.0` > `0.2.0`)           |
| `fix`, `perf`, `revert`                                     | patch (`0.1.0` > `0.1.1`)           |
| `!` after the type, or a `BREAKING CHANGE:` footer          | minor before 1.0, major from 1.0 on |
| `docs`, `chore`, `refactor`, `test`, `ci`, `build`, `style` | none, not in the changelog          |

A `Release-As: x.y.z` footer in a commit body forces that version.

Checks, all using the same pattern:

- `tools/commit_msg.py` checks subjects. The local hook `.githooks/commit-msg` rejects a bad message before the
  commit exists; turn it on once per clone with `git config core.hooksPath .githooks`.
- The `commits` job in `.github/workflows/ci.yml` checks every subject pushed to `main`. GitHub cannot refuse the
  push itself, but a failure stops the release jobs, so the commit never reaches a release. Fix it by rewording before
  more commits pile up, or accept that it is left out of the changelog.
- Contributions come as pull requests, are squash-merged with the PR title as commit message, and the `pr-title`
  job in `ci.yml` checks that title with the same script.
- Dependabot (`.github/dependabot.yml`) opens one weekly PR for GitHub Actions updates, titled `chore(deps): ...`, so it passes
  the title check and triggers no release. The add-in has no Python dependencies besides the standard library and
  Fusion's `adsk`; add a `pip` entry once that changes.

Flow:

1. Push to `main`. `commits` and the unit tests run.
2. Release Please opens or updates the release PR `chore(main): release x.y.z`, which bumps `CHANGELOG.md`,
   `version.txt` and the `version` in `NCExport/NCExport.manifest`.
3. Merge that PR whenever a release is due. Release Please tags `vx.y.z` and creates the GitHub Release; the `package`
   job attaches `NCExport-vx.y.z.zip`, which contains the `NCExport` folder.

One-time settings: *Allow GitHub Actions to create and approve pull requests* under *Actions > General* (in the
organization's settings first, if it is greyed out in the repository); squash merging with the PR title as default
message. The default workflow permissions can stay read-only, because `ci.yml` grants write access per job. No required status
checks on `main`: they would block direct pushes, and the release PR (opened with `GITHUB_TOKEN`) starts no workflows.

## Steps

Each step: implement, update `docs/usage.md` (and `design.md` if reality differs), **stop for your test in Fusion**.

1. **Scaffolding**: manifest, run/stop, button in Manufacture showing a message; `docs/design.md` (from this plan),
   `docs/usage.md` with install instructions. *Test: load via Scripts and Add-Ins, button appears, stop removes it.*
2. **Setup selection**: dialog with checkbox table; clear message without a CAM product or setups. *Test: setups appear
   in browser order.*
3. **Directory picker**: existing, writable folder required for OK.
4. **Post select box**: local + cloud, labelled by source. *Test: masso.cps is listed.*
5. **Overwrite checkbox**.
6. **Numbering and naming + unit tests**: `core/` and `reader`; OK shows the plan as text, no files yet. *Test: names
   against a real model with nested, suppressed and empty folders.*
7. **Preview table**: file names, live updates, conflicts marked.
8. **Validation**: conflicts, duplicate names, mixed tools in a folder abort. Operations directly under a setup are not
   checked for mixed tools. Tools are compared by `Tool.description` (number, geometry, description); an unreadable tool
   counts as different.
9. **Regenerate**: `cam.checkValidity()`, then regenerate only active outdated operations, waiting for the operations themselves since the future can report completion too early (and never restarting one that is generating), repeated (max. 5 passes)
   because this can invalidate dependent ones; abort on failure, document switch, or if the plan changed meanwhile.
   *Test: change the model, export; suppress an operation, confirm it stays untouched.*
10. **Post and write**: starts with a live probe that dumps NC Program parameter names (expected, unverified:
    `nc_program_filename`, `nc_program_name`, `nc_program_output_folder`, `nc_program_openInEditor`). Then create/reuse,
    staging, result summary. *Test: file count and contents versus manual posting; second export creates no duplicate NC
    Programs.*
11. **Progress and cancel**: during regeneration and posting; cancel leaves the target folder untouched. The API cannot
    cancel a running generation, so cancelling only stops waiting for it.
12. **Remember settings**: folder, post, overwrite in a user file outside the add-in; setup selection as CAM product attribute, storing the *unchecked* `operationId`s so new setups start checked. Saved on Export only. Missing folder/post/setup falls back cleanly.

## Verification

- Unit tests from step 6: `python3 -m unittest discover -s tests -t .` (system Python 3.9, so `core/` stays
  3.9-compatible). Cover umlauts, symbols, numbering with gaps, suppression, nesting, collisions, conflicts, mixed
  tools.
- Manual checklist per step in `docs/usage.md`; final end-to-end run with two setups, several tools, and a stale
  toolpath.
- Failure runs: existing file with overwrite off, broken operation, mixed tools, cancel. Target folder must be unchanged
  each time.
- Check output in a simulator or air cut before machining.
