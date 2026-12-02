"""Finds out what marks NC Programs as out of date. Development aid.

Creates NC Programs that are posted in different ways and leaves them in the
document, because their state is only visible in the browser.
"""

import os
import shutil
import tempfile
import traceback

import adsk.cam
import adsk.core

TITLE = 'NC Status Probe'
HERE = os.path.dirname(os.path.abspath(__file__))
REPORT = os.path.join(HERE, 'report.txt')
OUT = os.path.join(HERE, 'out')

lines = []


def items(collection):
    return [collection.item(i) for i in range(collection.count)]


def choose_folder(cam):
    """A top-level folder whose active operations are all up to date."""
    states = adsk.cam.OperationStates
    for setup in items(cam.setups):
        if setup.isSuppressed:
            continue
        for child in items(setup.children):
            if (not adsk.cam.CAMFolder.cast(child)
                    or adsk.cam.CAMPattern.cast(child) or child.isSuppressed):
                continue
            operations = [adsk.cam.Operation.cast(op)
                          for op in items(child.allOperations)]
            found = [op.operationState for op in operations if op]
            if (states.IsValidOperationState in found
                    and not {states.IsInvalidOperationState,
                             states.NoToolpathOperationState} & set(found)):
                return child
    return None


def find_post():
    library = adsk.cam.CAMManager.get().libraryManager.postLibrary
    url = library.urlByLocation(
        adsk.cam.LibraryLocations.LocalLibraryLocation)
    for asset in library.childAssetURLs(url) or []:
        post = library.postConfigurationAtURL(asset)
        if post and post.capability & adsk.cam.PostCapabilities.Milling:
            return post
    return None


def set_value(program, name, value):
    program.parameters.itemByName(name).value.value = value


def create(cam, folder, config, name, minimal=False):
    program_input = cam.ncPrograms.createInput()
    program_input.operations = [folder]
    program_input.displayName = name
    program = cam.ncPrograms.add(program_input)
    program.postConfiguration = config
    set_value(program, 'nc_program_filename', name)
    set_value(program, 'nc_program_openInEditor', False)
    if not minimal:  # what the add-in also does
        program.operations = [folder]
        program.attributes.add('NCExportStatusProbe', 'key', name)
        set_value(program, 'nc_program_orderByTool', False)
        set_value(program, 'nc_program_postToFusionTeam', False)
        set_value(program, 'nc_program_name', name)
    return program


def post(program, directory):
    set_value(program, 'nc_program_output_folder', directory)
    options = adsk.cam.NCProgramPostProcessOptions.create()
    options.postProcessExecutionBehavior = (
        adsk.cam.PostProcessExecutionBehaviors
        .PostProcessExecutionBehavior_Fail)
    if not program.postProcess(options):
        raise RuntimeError('postProcess returned False')


def probe(cam, folder, config, staging):
    def path(name):
        return os.path.join(OUT, f'{name}.nc')

    def posted_only(name):
        post(create(cam, folder, config, name), OUT)

    def minimal(name):
        post(create(cam, folder, config, name, minimal=True), OUT)

    def folder_changed(name):  # what the add-in does now
        program = create(cam, folder, config, name)
        post(program, staging)
        set_value(program, 'nc_program_output_folder', OUT)

    def posted_twice(name):
        program = create(cam, folder, config, name)
        post(program, staging)
        post(program, OUT)

    def file_deleted(name):
        post(create(cam, folder, config, name), OUT)
        os.remove(path(name))

    def file_replaced(name):
        post(create(cam, folder, config, name), OUT)
        copy = os.path.join(staging, name)
        shutil.copyfile(path(name), copy)
        os.replace(shutil.copyfile(copy, path(name) + '.part'), path(name))

    for name, action in (('A-posted-only', posted_only),
                         ('B-minimal-settings', minimal),
                         ('C-folder-changed-after', folder_changed),
                         ('D-posted-twice', posted_twice),
                         ('E-file-deleted-after', file_deleted),
                         ('F-file-replaced-after', file_replaced)):
        try:
            action(name)
            lines.append(f'{name}: done')
        except Exception:
            lines.append(f'{name}: {traceback.format_exc()}')

    lines.append('')
    for program in items(cam.ncPrograms):
        state = [f'{name}={getattr(program, name)!r}'
                 for name in ('hasWarning', 'warning', 'hasError', 'error',
                              'operationState', 'isToolpathValid')
                 if hasattr(program, name)]
        lines.append(f'{program.name}: {", ".join(state)}')


def run(context):
    ui = adsk.core.Application.get().userInterface
    try:
        document = adsk.core.Application.get().activeDocument
        cam = adsk.cam.CAM.cast(
            document.products.itemByProductType('CAMProductType'))
        folder = choose_folder(cam) if cam else None
        config = find_post()
        if not folder or not config:
            ui.messageBox('Needs a local milling post and a top-level folder '
                          'with up-to-date toolpaths.', TITLE)
            return
        answer = ui.messageBox(
            'The probe adds six NC Programs, A to F, to this document and '
            'leaves them there. Run it on a copy, and close that without '
            'saving.\n\nContinue?', TITLE,
            adsk.core.MessageBoxButtonTypes.YesNoButtonType)
        if answer != adsk.core.DialogResults.DialogYes:
            return
        lines.clear()
        os.makedirs(OUT, exist_ok=True)
        try:
            with tempfile.TemporaryDirectory(prefix='NCStatusProbe-') as path:
                probe(cam, folder, config, path)
        except Exception:
            lines.append(traceback.format_exc())
        with open(REPORT, 'w', encoding='utf-8') as file:
            file.write('\n'.join(lines) + '\n')
        ui.messageBox('Done. Please note which of the NC Programs A to F are '
                      'shown as out of date in the browser.', TITLE)
    except Exception:
        ui.messageBox(traceback.format_exc(), TITLE)
