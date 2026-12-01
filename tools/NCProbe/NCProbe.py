"""Records how NC Programs behave. Development aid, not part of the add-in.

Creates one NC Program, posts it into a temporary directory and deletes both
again. Results go to report.txt next to this file.
"""

import os
import tempfile
import traceback

import adsk.cam
import adsk.core

TITLE = 'NC Probe'
REPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'report.txt')

lines = []


def note(text=''):
    lines.append(str(text))


def attempt(label, function):
    """Notes the result or the error of a call, and returns the result."""
    try:
        result = function()
        note(f'{label}: {result!r}')
        return result
    except Exception as error:
        note(f'{label}: ERROR {error}')
        return None


def items(collection):
    return [collection.item(i) for i in range(collection.count)]


def dump(parameters):
    for p in items(parameters):
        try:
            value = getattr(p.value, 'value', '?')
            note(f'  {p.name} = {p.expression}  [value {value!r}, '
                 f'{type(p.value).__name__}, editable {p.isEditable}]')
        except Exception as error:
            note(f'  {p.name}: ERROR {error}')


def describe(item):
    """The tree below an item, with the state of each operation."""
    result = []

    def walk(item, depth):
        kind = type(item).__name__
        state = getattr(item, 'operationState', '-')
        result.append(f'{"  " * depth}{kind} id={item.operationId} '
                      f'suppressed={item.isSuppressed} state={state}')
        if hasattr(item, 'children'):
            for child in items(item.children):
                walk(child, depth + 1)
    walk(item, 1)
    return result


def choose_folder(cam):
    """A top-level folder, preferably one with a suppressed operation."""
    candidates = []
    for setup in items(cam.setups):
        if setup.isSuppressed:
            continue
        for child in items(setup.children):
            if (adsk.cam.CAMFolder.cast(child)
                    and not adsk.cam.CAMPattern.cast(child)
                    and not child.isSuppressed):
                tree = '\n'.join(describe(child))
                if 'state=0' in tree:
                    candidates.append(('state=2' in tree, child))
    candidates.sort(key=lambda candidate: not candidate[0])
    return candidates[0][1] if candidates else None


def find_post(library):
    url = library.urlByLocation(
        adsk.cam.LibraryLocations.LocalLibraryLocation)
    for asset in library.childAssetURLs(url) or []:
        post = library.postConfigurationAtURL(asset)
        if post and post.capability & adsk.cam.PostCapabilities.Milling:
            note(f'post: {asset.toString()} extension={post.extension!r}')
            return post
    return None


def listing(directory):
    return sorted((name, os.path.getsize(os.path.join(directory, name)))
                  for name in os.listdir(directory))


def post(program, directory, filename, behavior_name):
    """Posts with the given behavior and notes what was written."""
    note(f'-- posting {filename!r}, {behavior_name}')
    before = {name for name, _ in listing(directory)}
    parameters = program.parameters
    attempt('set filename', lambda: setattr(
        parameters.itemByName('nc_program_filename').value, 'value', filename))
    options = adsk.cam.NCProgramPostProcessOptions.create()
    options.postProcessExecutionBehavior = getattr(
        adsk.cam.PostProcessExecutionBehaviors, behavior_name)
    attempt('postProcess', lambda: program.postProcess(options))
    for name, size in listing(directory):
        if name in before:
            continue
        note(f'written: {name!r} ({size} bytes)')
        with open(os.path.join(directory, name), errors='replace') as file:
            for line in file.read().splitlines()[:12]:
                note(f'    | {line}')


def probe(cam, ui, directory):
    note(f'Fusion {adsk.core.Application.get().version}')
    note(f'existing NC Programs: {cam.ncPrograms.count}')

    folder = choose_folder(cam)
    if not folder:
        note('No top-level folder with a valid toolpath found.')
        return
    note('\n== Chosen folder')
    lines.extend(describe(folder))

    program_input = cam.ncPrograms.createInput()
    note('\n== Parameters of a new NCProgramInput')
    dump(program_input.parameters)

    library = adsk.cam.CAMManager.get().libraryManager.postLibrary
    post_config = find_post(library)
    if not post_config:
        note('No local milling post found.')
        return

    note('\n== Creating')
    program = None
    try:
        attempt('set operations', lambda: setattr(
            program_input, 'operations', [folder]))
        attempt('set displayName', lambda: setattr(
            program_input, 'displayName', '1-1-Probe-Ab'))
        program = attempt('add', lambda: cam.ncPrograms.add(program_input))
        if not program:
            return
        attempt('set post', lambda: setattr(
            program, 'postConfiguration', post_config))
        attempt('name', lambda: program.name)
        attempt('operations', lambda: [
            (type(op).__name__, op.operationId) for op in program.operations])
        attempt('filteredOperations', lambda: [
            (type(op).__name__, op.operationId)
            for op in program.filteredOperations])

        note('\n== Attributes and renaming')
        attempt('attributes.add', lambda: program.attributes.add(
            'NCExportProbe', 'key', 'value'))
        attempt('attribute read back', lambda: program.attributes.itemByName(
            'NCExportProbe', 'key').value)
        attempt('rename', lambda: setattr(program, 'name', '1-2-Probe-Ab'))
        attempt('name after renaming', lambda: program.name)

        note('\n== Posting')
        parameters = program.parameters
        for name, value in (('nc_program_output_folder', directory),
                            ('nc_program_openInEditor', False),
                            ('nc_program_name', '1-1-Probe-Ab'),
                            ('nc_program_postToFusionTeam', False)):
            attempt(f'set {name}', lambda name=name, value=value: setattr(
                parameters.itemByName(name).value, 'value', value))
        post(program, directory, '1-1-Probe-Ab',
             'PostProcessExecutionBehavior_Fail')
        post(program, directory, '2-ext.nc',
             'PostProcessExecutionBehavior_Fail')
        post(program, directory, '3-omit',
             'PostProcessExecutionBehavior_OmitInvalidAndEmptyOperations')
        note('-- posting 1-1-Probe-Ab again, over the existing file')
        path = os.path.join(directory, '1-1-Probe-Ab.nc')
        if os.path.exists(path):
            open(path, 'w').close()
            attempt('set filename', lambda: setattr(
                parameters.itemByName('nc_program_filename').value, 'value',
                '1-1-Probe-Ab'))
            attempt('postProcess', lambda: program.postProcess(
                adsk.cam.NCProgramPostProcessOptions.create()))
            note(f'replaced: {os.path.getsize(path) > 0}')

        note('\n== Parameters of the NC Program afterwards')
        dump(program.parameters)
        note('\n== Post parameters')
        dump(program.postParameters)
    finally:
        if program:
            attempt('\ndelete program', program.deleteMe)
        note(f'NC Programs at the end: {cam.ncPrograms.count}')


def run(context):
    ui = adsk.core.Application.get().userInterface
    try:
        document = adsk.core.Application.get().activeDocument
        cam = adsk.cam.CAM.cast(
            document.products.itemByProductType('CAMProductType'))
        if not cam:
            ui.messageBox('This document has no CAM data.', TITLE)
            return
        answer = ui.messageBox(
            'The probe creates a temporary NC Program, posts it into a '
            'temporary directory and deletes both again. Run it on a copy '
            'of your document.\n\nContinue?', TITLE,
            adsk.core.MessageBoxButtonTypes.YesNoButtonType)
        if answer != adsk.core.DialogResults.DialogYes:
            return
        lines.clear()
        try:
            with tempfile.TemporaryDirectory(prefix='nc probe ä ') as path:
                probe(cam, ui, path)
        except Exception:
            note(traceback.format_exc())
        with open(REPORT, 'w', encoding='utf-8') as file:
            file.write('\n'.join(lines) + '\n')
        ui.messageBox(f'Done. The report is in\n{REPORT}', TITLE)
    except Exception:
        ui.messageBox(traceback.format_exc(), TITLE)
