"""The NC Export button in the Manufacture workspace and its command."""

import os
import traceback

import adsk.core

COMMAND_ID = 'NCExport_exportCommand'
COMMAND_NAME = 'NC Export'
TOOLTIP = 'Export one .nc file per folder per setup'
WORKSPACE_ID = 'CAMEnvironment'
PANEL_ID = 'CAMActionPanel'
RESOURCES = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'resources', 'export')

# Fusion does not keep Python event handlers alive, so we have to.
_handlers = []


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


def _panel(ui):
    workspace = ui.workspaces.itemById(WORKSPACE_ID)
    return workspace.toolbarPanels.itemById(PANEL_ID) if workspace else None


class _CommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    def notify(self, args):
        ui = adsk.core.Application.get().userInterface
        try:
            ui.messageBox('NC Export is looooooaded.', COMMAND_NAME)
        except Exception:
            ui.messageBox(traceback.format_exc(), COMMAND_NAME)
