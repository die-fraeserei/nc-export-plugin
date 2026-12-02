# NC Export

An add-in for Autodesk Fusion that exports the NC programs of a CAM model with one click:
**one `.nc` file per folder per setup**, numbered in machining order.

It suits a workflow where every **setup** is one way of clamping the part on the machine,
and every **folder** inside a setup holds the operations of one tool. Each exported file then
needs exactly one tool, and the numbers tell you the order in which to run them:

```
1-1-Top-6mm-flat.nc          setup 1, folder 1
1-2-Top-3mm-ball.nc          setup 1, folder 2
1-Top.nc                     setup 1, operations directly under the setup
2-1-Bottom-6mm-flat.nc       setup 2, folder 1
```

## What it does

- Shows a dialog in the **Manufacture** workspace to choose the setups, the export folder,
  the post processor (from your local and cloud post libraries) and whether to overwrite.
- Previews the files before exporting, and refuses to export when a file exists, a folder
  mixes tools, or the folder is unusable.
- Regenerates outdated toolpaths first, and ignores suppressed operations.
- Posts all files into a temporary directory and writes them into the export folder only if
  all of them succeeded, with progress display and cancel.
- Remembers your choices for the next export.

Names: `<setup number>-<folder number>-<setup>-<folder>`, where each character other than
`A-Z`, `a-z` and `0-9` becomes `-`, and runs of `-` collapse to one. Setups are numbered
among the checked ones, folders by their position in the setup.

## Getting started

1. In Fusion, open **Utilities > Add-Ins > Scripts and Add-Ins** (Shift+S).
2. Click **+**, add the `NCExport` folder of this repository, and run it.
3. In **Manufacture**, click **NC Export** in the **Actions** panel.

Details are in the [usage guide](docs/usage.md).

## Documentation

| File                             | Contents                                                                           |
|----------------------------------|------------------------------------------------------------------------------------|
| [docs/usage.md](docs/usage.md)   | Installation, the dialog, file names, and a test checklist per step                |
| [docs/design.md](docs/design.md) | Decisions, Fusion API gaps and their workarounds, observed API behavior, structure |

## Repository layout

| Path                                        | Contents                                                                              |
|---------------------------------------------|---------------------------------------------------------------------------------------|
| [NCExport/](NCExport)                       | The add-in, the folder you load in Fusion                                             |
| [NCExport/commands/](NCExport/commands)     | Toolbar button, dialog, export job, progress dialog                                   |
| [NCExport/core/](NCExport/core)             | Naming, planning, validation, file handling, settings. No Fusion imports, unit-tested |
| [NCExport/fusion/](NCExport/fusion)         | Everything that talks to the Fusion CAM API                                           |
| [tests/](tests)                             | Unit tests, partly against stand-ins for the Fusion API                               |
| [tools/NCProbe/](tools/NCProbe)             | Script that records how NC Programs behave in your Fusion version                     |
| [tools/NCStatusProbe/](tools/NCStatusProbe) | Script that investigates the "out of date" marker of NC Programs                      |

The probes are development aids. They create NC Programs, so run them on a copy of a document.

## Development

The tests need only Python 3.9 or later, not Fusion. Run them in the repository root:

```
python3 -m unittest discover -s tests -t .
```

After changing the add-in, stop and run it again in **Scripts and Add-Ins**.
Fusion-specific behavior can only be checked in Fusion; [docs/usage.md](docs/usage.md) has
the checklists.

## TODO

- [ ] **"Out of date" NC Programs:** Fusion marks the NC Programs created by the export as out
  of date, even right after posting, although the files match hand-posted ones. Find out
  whether posting through the API can record its result, e.g. by posting one by hand and
  comparing ([details](docs/design.md#observed-in-fusion-2706117)).
- [ ] **Tool check for operations directly under a setup:** they are assumed to share one tool
  and are not checked, unlike folders. A mistake would cause an unexpected tool change.
- [ ] **Trailing dash:** names ending with a special character keep one `-` at the end, e.g.
  `1-2-Top-6mm-flat-.nc`.
- [ ] **Remembered overwrite:** overwrite stays on for later exports once used. Decide whether
  it should always start unchecked.
- [ ] **Windows:** untested. Paths and the settings location are written for it, but have not run.
- [ ] **Fusion for Personal Use:** posting several tools into one file is likely refused. Check
  how the export reports that for operations directly under a setup.
- [ ] **Release:** add a license and the author to the manifest, tag a version, and decide
  whether the add-in starts with Fusion (`runOnStartup`).
