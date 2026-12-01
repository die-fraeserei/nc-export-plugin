# NC Export: Usage

Fusion add-in that exports one .nc file per folder per setup.
See [design.md](design.md) for how it works.

**Status: step 2 of 12.** Setups can be selected. Nothing is exported yet.

## Install

1. In Fusion, open **Utilities > Add-Ins > Scripts and Add-Ins** (Shift+S).
2. Click **+** and add an existing script or add-in from your device.
3. Select the `NCExport` folder of this project (the one containing `NCExport.manifest`).
4. Select **NCExport** in the list and run it.

The menu wording differs slightly between Fusion versions.
After code changes, stop and run the add-in again.

## Use

Switch to the **Manufacture** workspace and click **NC Export** in the **Actions** panel.

1. **Setups**: check the setups to export. All are checked at first, except suppressed
   setups, which cannot be selected. At least one is required.
   Setups are numbered by their position among the checked ones, in browser order.
2. Click **Export**. For now this only lists the selected setups.

## Test checklist

### Step 1: scaffolding

- [ ] The add-in runs without an error message.
- [ ] The **NC Export** button appears under Manufacture > Actions.
- [ ] Stopping the add-in removes the button.
- [ ] Running it again adds exactly one button.

### Step 2: setup selection

- [ ] All setups are listed in browser order, with their exact names.
- [ ] Unchecking a setup renumbers the rest in the resulting list.
- [ ] With nothing checked, **Export** is disabled.
- [ ] A suppressed setup is marked and cannot be checked.
- [ ] **Cancel** shows no list, and neither does starting another command.
- [ ] A document without setups shows a message instead of the dialog.
