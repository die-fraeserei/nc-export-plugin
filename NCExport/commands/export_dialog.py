"""The NC Export button in the Manufacture workspace and its command."""

import os
import traceback
from html import escape

import adsk.core

from ..fusion import reader

COMMAND_ID = 'NCExport_exportCommand'
COMMAND_NAME = 'NC Export'
TOOLTIP = 'Export one .nc file per folder per setup'
WORKSPACE_ID = 'CAMEnvironment'
PANEL_ID = 'CAMActionPanel'
TABLE_ID = 'setups'
CHECKBOX_PREFIX = 'setup_check_'
RESOURCES = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'resources', 'export')

# Fusion does not keep Python event handlers alive, so we have to.
_handlers = []          # for the lifetime of the add-in
_command_handlers = []  # for the lifetime of one open dialog


def start():
    ui = adsk.core.Application.get().userInterface
    stop()  # remove leftovers of a previous run that ended in an error

    panel = _panel(ui)
    if not panel:
        raise RuntimeError(f'Panel {PANEL_ID} not found in {WORKSPACE_ID}.')

    definition = ui.commandDefinitions.addButtonDefinition(
        COMMAND_ID, COMMAND_NAME, TOOLTIP, RESOURCES)
    on_created = _CommandCreatedHandler()
    definition.commandCreated.add(on_created)
    _handlers.append(on_created)

    control = panel.controls.addCommand(definition)
    control.isPromotedByDefault = True
    control.isPromoted = True


def stop():
    ui = adsk.core.Application.get().userInterface
    panel = _panel(ui)
    control = panel.controls.itemById(COMMAND_ID) if panel else None
    if control:
        control.deleteMe()
    definition = ui.commandDefinitions.itemById(COMMAND_ID)
    if definition:
        definition.deleteMe()
    _handlers.clear()
    _command_handlers.clear()


def _panel(ui):
    workspace = ui.workspaces.itemById(WORKSPACE_ID)
    return workspace.toolbarPanels.itemById(PANEL_ID) if workspace else None


def _show_error():
    ui = adsk.core.Application.get().userInterface
    ui.messageBox(traceback.format_exc(), COMMAND_NAME)


def _build_dialog(command, setups):
    command.okButtonText = 'Export'
    # Starting another command must never trigger an export.
    command.isExecutedWhenPreEmpted = False
    command.setDialogInitialSize(420, 400)
    command.setDialogMinimumSize(320, 250)

    inputs = command.commandInputs
    table = inputs.addTableCommandInput(TABLE_ID, 'Setups', 2, '1:8')
    # Maximum first: Fusion rejects a minimum above the current maximum.
    table.maximumVisibleRows = 8
    table.minimumVisibleRows = min(max(len(setups), 2), 8)
    children = table.commandInputs

    for row, setup in enumerate(setups):
        suppressed = setup.isSuppressed
        # The ID stays valid if setups are renamed; names need not.
        checkbox = children.addBoolValueInput(
            f'{CHECKBOX_PREFIX}{setup.operationId}', setup.name, True, '',
            not suppressed)
        checkbox.isEnabled = not suppressed
        label = escape(setup.name) + (' (suppressed)' if suppressed else '')
        name = children.addTextBoxCommandInput(
            f'setup_name_{setup.operationId}', '', label, 1, True)
        table.addCommandInput(checkbox, row, 0)
        table.addCommandInput(name, row, 1)


def _selected_setups(inputs, setups):
    """The checked setups, in browser order."""
    table = adsk.core.TableCommandInput.cast(inputs.itemById(TABLE_ID))
    selected = []
    for row, setup in enumerate(setups):
        checkbox = adsk.core.BoolValueCommandInput.cast(
            table.getInputAtPosition(row, 0))
        if checkbox and checkbox.isEnabled and checkbox.value:
            selected.append(setup)
    return selected


class _CommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    def notify(self, args):
        try:
            ui = adsk.core.Application.get().userInterface
            cam = reader.active_cam()
            setups = reader.setups(cam) if cam else []
            if not setups:
                ui.messageBox(
                    'This document has no setups. Create a setup in the '
                    'Manufacture workspace first.', COMMAND_NAME)
                return

            command = args.command
            _build_dialog(command, setups)
            for event, handler in (
                    (command.validateInputs, _ValidateHandler(setups)),
                    (command.execute, _ExecuteHandler(setups)),
                    (command.destroy, _DestroyHandler())):
                event.add(handler)
                _command_handlers.append(handler)
        except Exception:
            _show_error()


class _ValidateHandler(adsk.core.ValidateInputsEventHandler):
    def __init__(self, setups):
        super().__init__()
        self._setups = setups

    def notify(self, args):
        try:
            args.areInputsValid = bool(
                _selected_setups(args.inputs, self._setups))
        except Exception:
            # No message box: this event fires on every input change.
            args.areInputsValid = False
            adsk.core.Application.get().log(traceback.format_exc())


class _ExecuteHandler(adsk.core.CommandEventHandler):
    def __init__(self, setups):
        super().__init__()
        self._setups = setups

    def notify(self, args):
        try:
            selected = _selected_setups(
                args.command.commandInputs, self._setups)
            lines = [f'{number}. {setup.name}'
                     for number, setup in enumerate(selected, start=1)]
            ui = adsk.core.Application.get().userInterface
            ui.messageBox(
                'Selected setups:\n\n' + '\n'.join(lines), COMMAND_NAME)
        except Exception:
            _show_error()


class _DestroyHandler(adsk.core.CommandEventHandler):
    def notify(self, args):
        _command_handlers.clear()
