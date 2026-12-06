# NC Export: Usage

Fusion add-in that exports one .nc file per folder per setup.
See [design.md](design.md) for how it works.

**Status: complete (step 12 of 12).**

## Install

1. Download `NCExport-<version>.zip` from the
   [latest release](https://github.com/die-fraeserei/nc-export-plugin/releases/latest) and unzip it,
   or clone this repository.
2. In Fusion, open **Utilities > Add-Ins > Scripts and Add-Ins** (Shift+S).
3. Click **+** and add an existing script or add-in from your device.
4. Select the `NCExport` folder (the one containing `NCExport.manifest`).
5. Select **NCExport** in the list and run it.

The menu wording differs slightly between Fusion versions.
After code changes, stop and run the add-in again.

## Use

Switch to the **Manufacture** workspace and click **NC Export** in the **Actions** panel.

1. **Setups**: check the setups to export. At first all are checked, then those checked at the last export,
   but never suppressed setups, which cannot be selected. At least one is required.
   Setups are numbered by their position among the checked ones, in browser order.
2. **Export folder**: click **Browse...** and choose an existing, writable folder.
3. **Post processor**: choose one of the posts from your local and cloud libraries. Each is
   shown as description, file name and library. If there is only one, it is preselected.
   Posts that only produce setup sheets or similar are left out.
4. **Overwrite existing files**: off the first time, then as at the last export. If it is off and any of the target files
   already exists, nothing will be exported.
5. **Preview**: the files that would be written, with their number of operations, and
   whether each is new, already exists (red) or will be replaced (orange).
6. Click **Export**. The dialog closes, and outdated or missing toolpaths of the planned
   files are regenerated. Suppressed operations and unchecked setups are left alone. If an
   operation still has no usable toolpath, nothing is exported and the operation is named.
   Then all files are posted into a temporary directory. Only if all of them succeed are
   they put into the export folder, followed by a summary.

A progress dialog is shown meanwhile. **Cancel** takes effect after the current file, and
leaves the export folder unchanged. Once files are being put into the export folder, the
export can no longer be cancelled. Fusion offers no way to stop a running toolpath
generation, so it can continue in the background after cancelling. Toolpaths that were
regenerated, and NC Programs that were created or changed, remain so.

The export creates one NC Program per file in your document, and reuses it the next time.
Save the document to keep them. Fusion shows these NC Programs as out of date even right after the export,
although their files match what posting by hand produces. The cause is unknown. Changes you make to these NC Programs, such as their post
processor or post properties, can be lost with the next export. Your own NC Programs are
not touched. Files from earlier exports with other names are never deleted.

## File names

`<setup number>-<folder number>-<setup>-<folder>`, plus the extension declared by the post.

- Setups are numbered by their position among the checked setups.
- Folders are numbered by their position in the setup. Folders without active operations
  produce no file but keep their number.
- In names, each character other than `A-Z`, `a-z` and `0-9` becomes `-`.
- In the resulting file name, several `-` in a row become a single `-`.
- Nested folders, and patterns inside folders, belong to the file of their top-level folder.
- Operations and patterns directly under a setup go into one file per setup, named
  `<setup number>-<setup>`. They are assumed to use the same tool.
- Suppressed items are ignored.

The add-in remembers the choices of the last export:

- export folder, post processor and overwrite for all documents, in
  `~/Library/Application Support/NCExport/settings.json` (macOS) or
  `%APPDATA%\NCExport\settings.json` (Windows). A folder or post that no longer exists is
  not preselected.
- the setup selection in each document. Setups created since then are checked. Save the
  document to keep the selection.

Settings are only remembered when **Export** is clicked, not on **Cancel**. Overwrite
is remembered as well, so check it before each export.

While **Export** is disabled, the red text above the preview says why:

- no setup checked, no usable export folder, or no post processor
- the checked setups contain no active operations
- a folder contains operations with different tools
- a target file already exists and overwriting is off
- a folder on disk has the name of a target file, even if overwriting is on

Operations directly under a setup are not checked for different tools.

## Unit tests

Run in the project directory; Fusion is not needed:

    python3 -m unittest discover -s tests -t .

## Test checklist

### Step 1: scaffolding

- [ ] The add-in runs without an error message.
- [ ] The **NC Export** button appears under Manufacture > Actions.
- [ ] Stopping the add-in removes the button.
- [ ] Running it again adds exactly one button.

### Step 2: setup selection

- [ ] All setups are listed in browser order, with their exact names.
- [ ] Unchecking a setup renumbers the rest in the planned file names.
- [ ] With nothing checked, **Export** is disabled.
- [ ] A suppressed setup is marked and cannot be checked.
- [ ] **Cancel** shows no list, and neither does starting another command.
- [ ] A document without setups shows a message instead of the dialog.
- [ ] A document with more than four setups opens the dialog without an error.

### Step 3: export folder

- [ ] Without a folder, **Export** is disabled and a red error says to choose one.
- [ ] **Browse...** opens a folder dialog, and the chosen path is shown.
- [ ] **Export** is enabled once a folder is chosen and a setup is checked.
- [ ] Cancelling the folder dialog keeps the previous folder.
- [ ] Browsing again starts in the previous folder.
- [ ] A folder with spaces and umlauts in its path works.
- [ ] A folder without write permission is rejected.
- [ ] Deleting the chosen folder and clicking **Export** shows a red error saying that
      the folder does not exist.
- [ ] Choosing another folder clears the error and enables **Export**.
- [ ] With no setup checked, a red error says to check one.

### Step 4: post processor

- [ ] `masso.cps` is listed as a local post.
- [ ] Cloud posts, if any, are listed too, including those in subfolders.
- [ ] Without a chosen post, **Export** is disabled and a red error says to choose one.
- [ ] **Export** lists the post that was chosen, with its URL.
- [ ] The dialog opens without a noticeable delay.
- [ ] Without an internet connection the dialog still opens and lists the local posts.

### Step 5: overwrite checkbox

- [ ] The checkbox is unchecked each time the dialog opens.
- [ ] **Export** lists "no" when it is unchecked and "yes" when it is checked.
- [ ] Toggling it does not change whether **Export** is enabled.

### Step 6: numbering and naming

- [ ] File names and operation counts match the browser.
- [ ] Operations in a nested folder count towards the top-level folder.
- [ ] A suppressed operation is not counted.
- [ ] An empty folder, a suppressed folder, and one with only suppressed operations are
      listed as skipped, and the folders after them keep their numbers.
- [ ] Operations and patterns directly under a setup are listed as one file per setup,
      without a folder number, and do not affect the numbers of the folders.
- [ ] A pattern inside a folder counts towards that folder.

### Step 7: preview

- [ ] The preview lists the same files as **Export** does.
- [ ] Checking and unchecking setups updates it immediately, including the numbers.
- [ ] Rows no longer needed disappear completely, and come back when needed.
- [ ] Before a post is chosen, names have no extension and no status.
- [ ] A file that exists in the export folder is marked red, and orange with overwrite on.
- [ ] Changing the export folder or the post updates the marks.
- [ ] With many files the table scrolls, and the dialog stays responsive.

### Step 8: validation

- [ ] A folder with two different tools disables **Export**, with both tools in the error.
- [ ] Suppressing the operation with the other tool and reopening the dialog clears it.
- [ ] Several operations with the same tool, also with different feeds or presets, are fine.
- [ ] A manual NC operation in a folder is not reported as a different tool.
- [ ] Different tools directly under a setup are not reported.
- [ ] All existing files are listed, and checking overwrite clears the error.
- [ ] A folder on disk named like a target file blocks the export even with overwrite on.
- [ ] Unchecking the affected setup clears its errors.

### Step 9: regeneration (use a copy of your document)

- [ ] With everything up to date, nothing is regenerated.
- [ ] After a change to the model, exactly the outdated operations are regenerated.
- [ ] An operation without a toolpath is generated.
- [ ] A suppressed outdated operation and those in unchecked setups stay untouched.
- [ ] A manual NC operation is neither regenerated nor reported.
- [ ] A rest machining operation that depends on a changed one is up to date afterwards.
- [ ] A failing operation is named with its error, and nothing is exported.
- [ ] Operations with warnings are listed, but do not block.
- [ ] Switching to another document during the generation ends the export.

### Step 10: posting (use a copy of your document and an empty folder)

- [ ] The exported files match the preview, and nothing else is in the folder.
- [ ] Their contents match what Fusion posts by hand for the same folder.
- [ ] A folder with a suppressed operation is exported without it.
- [ ] Nested folders and patterns in a folder are included completely.
- [ ] Operations directly under a setup are exported into one file.
- [ ] A second export with overwrite creates no additional NC Programs.
- [ ] After unchecking the first setup, the same NC Programs are reused with new names.
- [ ] The output folder of the NC Programs is the export folder.
- [ ] Your own NC Programs are unchanged.
- [ ] No editor window opens.

### Step 11: progress and cancel

- [ ] The dialog shows the progress of regenerating and posting.
- [ ] Toolpaths are generated while the dialog is open.
- [ ] Cancelling while regenerating ends the export, and the export folder is unchanged.
- [ ] Cancelling while posting does too, also with overwrite on.
- [ ] After cancelling, another export works.
- [ ] The dialog is gone when the summary or an error is shown.

### Step 12: remembered settings

- [ ] After an export, reopening the dialog shows the same folder, post and overwrite.
- [ ] The same holds after restarting Fusion, and in another document.
- [ ] Each document remembers its own setup selection, once saved.
- [ ] A setup added after the last export is checked.
- [ ] Cancelling the dialog does not change the remembered settings.
- [ ] A deleted export folder is not preselected; neither is a removed post.
- [ ] A broken `settings.json` does not stop the dialog from opening.
