"""The NC Export button in the Manufacture workspace and its command."""

import os
import traceback
from html import escape

import adsk.core

from ..core import preview
from ..core import settings as stored
from ..core.planner import make_plan
from ..core.validation import (
    export_problems, folder_problem, plan_problems)
from ..fusion import posts as post_library
from ..fusion import reader
from ..fusion import settings as document_settings
from . import export_job

COMMAND_ID = 'NCExport_exportCommand'
COMMAND_NAME = 'NC Export'
TOOLTIP = 'Export one .nc file per folder per setup'
WORKSPACE_ID = 'CAMEnvironment'
PANEL_ID = 'CAMActionPanel'
TABLE_ID = 'setups'
PREVIEW_ID = 'preview'
PREVIEW_COLORS = {preview.CONFLICT: '#d02020', preview.BLOCKED: '#d02020',
                  preview.MIXED_TOOLS: '#d02020',
                  preview.REPLACE: '#c07000'}
FOLDER_ID = 'folder'
BROWSE_ID = 'browse'
POST_ID = 'post'
OVERWRITE_ID = 'overwrite'
STATUS_ID = 'status'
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


class _DialogState:
    """What one open dialog knows beyond its inputs."""

    def __init__(self, setups, posts):
        self.setups = setups
        self.posts = posts
        # Read once: the document cannot change while the dialog is open,
        # and the preview is refreshed often. Keyed by operation ID.
        self.contents = {setup.operationId: reader.read_setup(setup)
                         for setup in setups}
        self.preview_cells = []    # one tuple of inputs per preview row
        self.shown_preview = None  # the rows the preview currently shows
        self.folder = ''
        self.shown_problems = None  # what the status line currently says


def _build_dialog(command, setups, posts, unreadable, remembered, unchecked):
    command.okButtonText = 'Export'
    # Starting another command must never trigger an export.
    command.isExecutedWhenPreEmpted = False
    command.setDialogInitialSize(560, 680)
    command.setDialogMinimumSize(420, 400)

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
            not suppressed and setup.operationId not in unchecked)
        checkbox.isEnabled = not suppressed
        label = escape(setup.name) + (' (suppressed)' if suppressed else '')
        name = children.addTextBoxCommandInput(
            f'setup_name_{setup.operationId}', '', label, 1, True)
        table.addCommandInput(checkbox, row, 0)
        table.addCommandInput(name, row, 1)

    # Command dialogs have no directory input, so: text field plus button.
    folder = inputs.addTextBoxCommandInput(FOLDER_ID, 'Export folder', '', 2, True)
    browse = inputs.addBoolValueInput(BROWSE_ID, ' ', False, '', False)
    browse.text = 'Browse...'
    dropdown = inputs.addDropDownCommandInput(
        POST_ID, 'Post processor',
        adsk.core.DropDownStyles.TextListDropDownStyle)
    dropdown.maxVisibleItems = 15
    for post in posts:
        # Only preselect when there is nothing to choose between.
        dropdown.listItems.add(
            post.label,
            len(posts) == 1 or post.url == remembered.post_url)
    if unreadable:
        warning = inputs.addTextBoxCommandInput('post_warning', '', '', 2, True)
        warning.isFullWidth = True
        warning.text = ('Some posts could not be read from: '
                        + ', '.join(unreadable)
                        + '. Details are in the Text Commands window.')

    # Off at first: replacing files must be a deliberate choice.
    overwrite = inputs.addBoolValueInput(
        OVERWRITE_ID, 'Overwrite existing files', True, '',
        remembered.overwrite)
    overwrite.tooltip = ('If unchecked, nothing is exported when one of the '
                         'files already exists.')

    status = inputs.addTextBoxCommandInput(STATUS_ID, '', '', 5, True)
    status.isFullWidth = True
    _show_folder(inputs, '')


def _add_preview(inputs, state):
    # One row for everything that could ever be listed. Unused rows are
    # hidden, so nothing has to be created or deleted later.
    count = sum(len(content.folders) + bool(content.loose)
                for content in state.contents.values())
    table = inputs.addTableCommandInput(PREVIEW_ID, 'Preview', 3, '6:1:4')
    table.maximumVisibleRows = 10
    table.minimumVisibleRows = min(max(count, 2), 6)
    children = table.commandInputs
    for row in range(count):
        cells = tuple(
            children.addTextBoxCommandInput(
                f'preview_{row}_{column}', '', '', 1, True)
            for column in range(3))
        for column, cell in enumerate(cells):
            table.addCommandInput(cell, row, column)
        state.preview_cells.append(cells)


def _show_preview(inputs, state):
    rows = preview.preview_rows(
        _make_plan(inputs, state), _known_folder(inputs, state),
        _is_overwrite(inputs))
    # Like the status line, only touch what really changes.
    shown = state.shown_preview
    if rows == shown:
        return
    state.shown_preview = rows
    for index, cells in enumerate(state.preview_cells):
        row = rows[index] if index < len(rows) else None
        if shown is not None:
            before = shown[index] if index < len(shown) else None
            if row == before:
                continue
        for cell in cells:
            cell.isVisible = row is not None
        if row:
            name, operations, status = cells
            name.text = row.name
            name.tooltip = row.name  # long names are cut off
            operations.text = row.operations
            color = PREVIEW_COLORS.get(row.status)
            text = escape(row.status)
            status.formattedText = (
                f'<font color="{color}"><b>{text}</b></font>' if color
                else text)


def _make_plan(inputs, state):
    post = _selected_post(inputs, state.posts)
    selected = _selected_setups(inputs, state.setups)
    return make_plan([state.contents[setup.operationId] for setup in selected],
                     post.extension if post else '')


def _selected_post(inputs, posts):
    dropdown = adsk.core.DropDownCommandInput.cast(inputs.itemById(POST_ID))
    item = dropdown.selectedItem
    # Items were added in the order of posts, without separators.
    return posts[item.index] if item else None


def _is_overwrite(inputs):
    checkbox = adsk.core.BoolValueCommandInput.cast(
        inputs.itemById(OVERWRITE_ID))
    return checkbox.value


def _problems(inputs, state):
    selected = _selected_setups(inputs, state.setups)
    problems = export_problems(
        len(selected), state.folder, _selected_post(inputs, state.posts))
    if selected:
        problems += plan_problems(
            _make_plan(inputs, state), _known_folder(inputs, state),
            _is_overwrite(inputs))
    return problems


def _known_folder(inputs, state):
    """The export folder, or '' while the final paths are not known."""
    ready = (_selected_post(inputs, state.posts)
             and not folder_problem(state.folder))
    return state.folder if ready else ''


def _show_folder(inputs, folder):
    field = adsk.core.TextBoxCommandInput.cast(inputs.itemById(FOLDER_ID))
    # .text, unlike .formattedText, shows special characters literally.
    field.text = folder or '(none selected)'
    field.tooltip = folder


def _show_problems(inputs, state, problems):
    # Validation runs often, and changing an input can trigger it again,
    # so only touch the status line when its content really changes.
    if problems == state.shown_problems:
        return
    state.shown_problems = problems
    status = adsk.core.TextBoxCommandInput.cast(inputs.itemById(STATUS_ID))
    status.formattedText = '<br>'.join(
        f'<font color="#d02020"><b>Error:</b> {escape(problem)}</font>'
        for problem in problems)


def _choose_folder(initial):
    """Asks for a folder. Returns None if the user cancels."""
    ui = adsk.core.Application.get().userInterface
    dialog = ui.createFolderDialog()
    dialog.title = 'Choose the export folder'
    if initial and not folder_problem(initial):
        dialog.initialDirectory = initial
    if dialog.showDialog() != adsk.core.DialogResults.DialogOK:
        return None
    return dialog.folder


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


def _unchecked_setups(cam):
    try:
        return document_settings.unchecked_setups(cam)
    except Exception:
        _log()  # the dialog works without
        return set()


def _remember(inputs, state):
    """Stores the settings of an export. Failing to do so is no reason to
    stop the export."""
    post = _selected_post(inputs, state.posts)
    try:
        stored.save(stored.default_path(), stored.Settings(
            state.folder, post.url, _is_overwrite(inputs)))
    except Exception:
        _log()
    checked = {setup.operationId
               for setup in _selected_setups(inputs, state.setups)}
    try:
        document_settings.store_unchecked_setups(
            reader.active_cam(),
            {setup.operationId for setup in state.setups} - checked)
    except Exception:
        _log()


def _log():
    adsk.core.Application.get().log(traceback.format_exc())


class _CommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    def notify(self, args):
        try:
            ui = adsk.core.Application.get().userInterface
            if export_job.is_running():
                ui.messageBox('An export is still running.', COMMAND_NAME)
                return
            if export_job.discard_undelivered():
                ui.messageBox(
                    'The previous export never started, because Fusion did '
                    'not deliver its event. Nothing was exported. Details '
                    'are in the Text Commands window.', COMMAND_NAME)

            cam = reader.active_cam()
            setups = reader.setups(cam) if cam else []
            if not setups:
                ui.messageBox(
                    'This document has no setups. Create a setup in the '
                    'Manufacture workspace first.', COMMAND_NAME)
                return

            command = args.command
            inputs = command.commandInputs
            posts, unreadable = post_library.find_posts()
            remembered = stored.load(stored.default_path())
            _build_dialog(command, setups, posts, unreadable, remembered,
                          _unchecked_setups(cam))
            state = _DialogState(setups, posts)
            # A folder that no longer exists is not offered again.
            if remembered.folder and not folder_problem(remembered.folder):
                state.folder = remembered.folder
                _show_folder(inputs, state.folder)
            _add_preview(inputs, state)
            _show_preview(inputs, state)
            _show_problems(inputs, state, _problems(inputs, state))
            for event, handler in (
                    (command.inputChanged, _InputChangedHandler(state)),
                    (command.validateInputs, _ValidateHandler(state)),
                    (command.execute, _ExecuteHandler(state)),
                    (command.destroy, _DestroyHandler())):
                event.add(handler)
                _command_handlers.append(handler)
        except Exception:
            _show_error()


class _InputChangedHandler(adsk.core.InputChangedEventHandler):
    def __init__(self, state):
        super().__init__()
        self._state = state

    def notify(self, args):
        try:
            if args.input.id != BROWSE_ID:
                return
            button = adsk.core.BoolValueCommandInput.cast(args.input)
            folder = _choose_folder(self._state.folder)
            button.value = False
            if folder:
                self._state.folder = folder
                _show_folder(args.inputs, folder)
        except Exception:
            _show_error()


class _ValidateHandler(adsk.core.ValidateInputsEventHandler):
    def __init__(self, state):
        super().__init__()
        self._state = state

    def notify(self, args):
        try:
            inputs = args.inputs
            problems = _problems(inputs, self._state)
            args.areInputsValid = not problems
            _show_problems(inputs, self._state, problems)
            _show_preview(inputs, self._state)
        except Exception:
            # No message box: this event fires on every input change.
            args.areInputsValid = False
            adsk.core.Application.get().log(traceback.format_exc())


class _ExecuteHandler(adsk.core.CommandEventHandler):
    def __init__(self, state):
        super().__init__()
        self._state = state

    def notify(self, args):
        try:
            ui = adsk.core.Application.get().userInterface
            inputs = args.command.commandInputs
            # Folder and files may have changed on disk since validation.
            problems = _problems(inputs, self._state)
            if problems:
                ui.messageBox('\n'.join(problems), COMMAND_NAME)
                return

            _remember(inputs, self._state)
            export_job.submit(export_job.Job(
                adsk.core.Application.get().activeDocument,
                tuple(setup.operationId for setup in
                      _selected_setups(inputs, self._state.setups)),
                self._state.folder,
                _selected_post(inputs, self._state.posts),
                _is_overwrite(inputs),
                _make_plan(inputs, self._state)))
        except Exception:
            _show_error()


class _DestroyHandler(adsk.core.CommandEventHandler):
    def notify(self, args):
        _command_handlers.clear()
        try:
            export_job.run_when_idle()  # if the dialog submitted a job
        except Exception:
            _show_error()
