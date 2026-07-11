#!/usr/bin/env python3
"""
clean_generated.py - remove LibreOffice scratch left behind by docx->PDF export.

Every PDF export drops two kinds of junk into resumes/generated/ (and now its
candidate sub-folders): `lu*.tmp` scratch files and `.~lock.<name>#` lock files.
They are never deliverables. This removes them, recursively, so the resume
folders stay clean.

    python scripts/clean_generated.py            # delete junk
    python scripts/clean_generated.py --dry-run  # just list what would go

Called automatically at the end of scripts/refresh.py. Safe to run any time:
it only ever touches *.tmp files and .~lock.*# lock files, nothing else.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GENERATED = os.path.join(ROOT, "resumes", "generated")

JUNK = re.compile(r"\.tmp$|^\.~lock\..*#$")


def find_junk(base=GENERATED):
    for dirpath, _dirs, files in os.walk(base):
        for name in files:
            if JUNK.search(name):
                yield os.path.join(dirpath, name)


def main():
    dry = "--dry-run" in sys.argv
    removed = 0
    for path in find_junk():
        rel = os.path.relpath(path, ROOT)
        if dry:
            print("would remove", rel)
            removed += 1
            continue
        try:
            os.remove(path)
            print("removed", rel)
            removed += 1
        except OSError as e:
            print("could not remove %s (%s)" % (rel, e))
    print("%s %d junk file(s)." % ("Would remove" if dry else "Removed", removed))


if __name__ == "__main__":
    main()
