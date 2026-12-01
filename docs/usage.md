# NC Export: Usage

Fusion add-in that exports one .nc file per folder per setup.
See [design.md](design.md) for how it works.

**Status: step 1 of 12.** The add-in loads and shows a button. It does not export anything yet.

## Install

1. In Fusion, open **Utilities > Add-Ins > Scripts and Add-Ins** (Shift+S).
2. Click **+** and add an existing script or add-in from your device.
3. Select the `NCExport` folder of this project (the one containing `NCExport.manifest`).
4. Select **NCExport** in the list and run it.

The menu wording differs slightly between Fusion versions.
After code changes, stop and run the add-in again.

## Use

Switch to the **Manufacture** workspace and click **NC Export** in the **Actions** panel.

## Test checklist

### Step 1: scaffolding

- [ ] The add-in runs without an error message.
- [ ] The **NC Export** button appears under Manufacture > Actions.
- [ ] Clicking it shows "NC Export is loaded."
- [ ] Stopping the add-in removes the button.
- [ ] Running it again adds exactly one button.
