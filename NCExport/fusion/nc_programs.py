"""Posts planned files through NC Programs, which are kept and reused."""

import os
import traceback

import adsk.cam
import adsk.core

from . import reader

# Identifies our NC Programs. Their names change with the selected setups.
GROUP = 'NCExport'
KEY = 'target'


class PostError(Exception):
    pass


def post_all(cam, plan, post, staging, folder, should_stop, on_progress):
    """Posts every target of the plan into the staging directory.

    Calls on_progress(done, total) before each file. Afterwards the NC Programs point to the export folder, also on failure.
    """
    library = adsk.cam.CAMManager.get().libraryManager.postLibrary
    config = library.postConfigurationAtURL(adsk.core.URL.create(post.url))
    if not config:
        raise PostError(f'The post processor {post.label} no longer exists.')

    setups = {setup.operationId: setup for setup in reader.setups(cam)}
    existing = _existing(cam)
    touched = []
    try:
        for done, target in enumerate(plan.targets):
            on_progress(done, len(plan.targets))
            reason = should_stop()
            if reason:
                raise PostError(reason)
            items = reader.items_to_post(
                setups[target.setup.id],
                target.folder.id if target.folder else None)
            key = _key(target)
            try:
                program = existing.get(key) or _create(cam, items, target, key)
                touched.append(program)
                _configure(program, items, target, config, staging)
                _check_operations(program, target)
                _post(program, target, staging)
            except PostError:
                raise
            except Exception as error:
                adsk.core.Application.get().log(traceback.format_exc())
                raise PostError(f'{target.file_name}: {error}') from error
    finally:
        for program in touched:
            try:
                _set(program, 'nc_program_output_folder', _path(folder))
            except Exception:
                adsk.core.Application.get().log(traceback.format_exc())


def _key(target):
    return f'{target.setup.id}/{target.folder.id if target.folder else ""}'


def _existing(cam):
    found = {}
    for i in range(cam.ncPrograms.count):
        program = cam.ncPrograms.item(i)
        attribute = program.attributes.itemByName(GROUP, KEY)
        if attribute:
            # A copy made by the user has the same attribute. Use the first.
            found.setdefault(attribute.value, program)
    return found


def _create(cam, items, target, key):
    program_input = cam.ncPrograms.createInput()
    program_input.operations = items
    program_input.displayName = target.stem
    program = cam.ncPrograms.add(program_input)
    if not program:
        raise PostError(f'{target.file_name}: could not create an NC Program.')
    program.attributes.add(GROUP, KEY, key)
    return program


def _configure(program, items, target, config, staging):
    # Operations first: setting them can change the program name, and the
    # machine of the setup can change the post.
    program.operations = items
    program.postConfiguration = config
    _set(program, 'nc_program_orderByTool', False)
    _set(program, 'nc_program_openInEditor', False)
    _set(program, 'nc_program_postToFusionTeam', False)
    _set(program, 'nc_program_name', target.stem)
    # Without extension, because Fusion always appends it.
    _set(program, 'nc_program_filename', target.stem)
    _set(program, 'nc_program_output_folder', _path(staging))
    if program.name != target.stem:
        try:
            program.name = target.stem
        except Exception:
            # Only cosmetic: the name may still be taken by another program.
            adsk.core.Application.get().log(traceback.format_exc())


def _check_operations(program, target):
    # filteredOperations is no help here, it can be empty before posting.
    expected = {operation.id for operation in target.operations}
    suppressed = adsk.cam.OperationStates.SuppressedOperationState
    for item in program.operations:
        operation = adsk.cam.Operation.cast(item)
        if (operation and operation.operationId not in expected
                and operation.operationState != suppressed
                and not reader.is_suppressed(operation)):
            raise PostError(f'{target.file_name}: would contain the '
                            f'unexpected operation {operation.name}.')


def _post(program, target, staging):
    options = adsk.cam.NCProgramPostProcessOptions.create()
    # The default would silently leave out operations.
    options.postProcessExecutionBehavior = (
        adsk.cam.PostProcessExecutionBehaviors
        .PostProcessExecutionBehavior_Fail)
    before = set(os.listdir(staging))
    if not program.postProcess(options):
        raise PostError(f'{target.file_name}: post processing failed.')
    written = set(os.listdir(staging)) - before
    if written != {target.file_name}:
        names = ', '.join(sorted(written)) or 'nothing'
        raise PostError(f'{target.file_name}: the post wrote {names} instead.')
    if not os.path.getsize(os.path.join(staging, target.file_name)):
        raise PostError(f'{target.file_name}: the post wrote an empty file.')


def _set(program, name, value):
    parameter = program.parameters.itemByName(name)
    if not parameter:
        raise PostError(f'This Fusion version has no parameter {name}.')
    parameter.value.value = value


def _path(path):
    return path.replace('\\', '/')
