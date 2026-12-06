"""Check commit subjects against Conventional Commits.

Usage: python3 tools/commit_msg.py SUBJECT...   or   git log --format=%s A..B | python3 tools/commit_msg.py

Exits 1 and lists every subject that does not match. See docs/design.md, "Releases and commit messages".
"""
import re
import sys

TYPES = ('feat', 'fix', 'perf', 'refactor', 'docs', 'test', 'build', 'ci', 'chore', 'style', 'revert')
PATTERN = re.compile(r'^(%s)(\([\w.-]+\))?!?: \S.*' % '|'.join(TYPES))
GIT_GENERATED = re.compile(r'^(Merge |Revert ")')


def is_valid(subject):
    return bool(PATTERN.match(subject) or GIT_GENERATED.match(subject))


def invalid_subjects(subjects):
    return [s for s in subjects if s.strip() and not is_valid(s)]


def main(argv):
    subjects = argv[1:] if len(argv) > 1 else sys.stdin.read().splitlines()
    bad = invalid_subjects(subjects)
    for subject in bad:
        print('Not a Conventional Commit: %r' % subject, file=sys.stderr)
    if bad:
        print('Expected "<type>[(scope)][!]: <description>" with type one of: %s' % ', '.join(TYPES),
              file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
