"""Refuse a CSL source archive that would make internal information public.

Run before every upload of a CSL archive to a csl-source-* release:
    python3 scripts/check-csl-archive.py ARCHIVE.tar.gz BASELINE.tar.gz
BASELINE is the CSL 7ac16fd0 archive of csl-source-1, public before the CSL
repository became private. Every file is listed for the reviewer. Refused:
  - anything under shapes/;
  - any email address of a real domain, in any file (test domains and
    package@version strings are fine);
  - a file naming agents, machines, people or session ids, unless it is
    byte-identical to a file of BASELINE, or the same path in BASELINE
    already names each of them (nothing new becomes public).
"""

import hashlib
import re
import sys
import tarfile

REFUSED_PATH = re.compile(r"(^|/)shapes(/|$)")
EMAIL = re.compile(rb"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")
TEST_DOMAIN = re.compile(rb"(^|\.)(test|invalid|example|localhost)$|^v?\d+(\.\d+)*(-[a-z0-9-]+)?$")  # or a version
REVIEWED_EMAILS = {b"user@auth.openai.com"}  # a test fixture's issuer address
INTERNAL = re.compile(
    rb"\b(cl|cx)-[a-z]+\b|\b(laptop|comms)-orchestrator\b|\borch-2\b|\bfable-next\b|"
    rb"\bthreadripper\b|\bCold\d+\b|\bclv\d+[a-z]*\b|\bvitral-mac-\d+\b|\brehearsal-[a-z]\d+\b|\boperative\d+\b|"
    rb"\bLuis\b|\bRueda\b|\blrueda\b|"
    rb"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
    re.IGNORECASE,
)
# CSL's synthetic test sessions: an all-zero UUID v4 that differs only in its last group.
SYNTHETIC_ID = re.compile(rb"00000000-0000-4000-8000-[0-9a-f]{12}", re.IGNORECASE)


def files(path):
    with tarfile.open(path, "r:gz") as archive:
        for member in archive:
            if not (member.isfile() or member.isdir()):
                raise SystemExit(f"REFUSED: {member.name} is not a plain file or folder")
            if member.isfile():
                name = member.name.split("/", 1)[1] if "/" in member.name else member.name
                yield name, archive.extractfile(member).read()


def main():
    baseline, named = set(), {}
    for path, data in files(sys.argv[2]):
        baseline.add(hashlib.sha256(data).digest())
        named[path] = {m.group(0).lower() for m in INTERNAL.finditer(data)}
    refused = []
    for path, data in files(sys.argv[1]):
        print(path)
        if REFUSED_PATH.search(path):
            refused.append(f"{path}: shapes/ is never published")
            continue
        emails = sorted({m.group(0).decode() for m in EMAIL.finditer(data)
                         if not TEST_DOMAIN.search(m.group(1).lower()) and m.group(0) not in REVIEWED_EMAILS})
        if emails:
            refused.append(f"{path}: email {', '.join(emails[:3])}")
        elif hashlib.sha256(data).digest() not in baseline:
            found = sorted({m.group(0).decode(errors="replace") for m in INTERNAL.finditer(data)
                            if m.group(0).lower() not in named.get(path, set())
                            and not SYNTHETIC_ID.fullmatch(m.group(0))})
            if found:
                refused.append(f"{path}: new, names {', '.join(found[:5])}")
    if refused:
        print("\nREFUSED:", *refused, sep="\n  ", file=sys.stderr)
        raise SystemExit(1)
    print("\nOK: no shapes/, no real email address, nothing internal beyond the public baseline", file=sys.stderr)


if __name__ == "__main__":
    main()
