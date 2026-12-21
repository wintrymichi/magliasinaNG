"""Check the links and images of the player docs: README.md, CHANGELOG.md and docs/*.md.

Every relative link must point to a file or folder of the repository, and every
#anchor to a heading of the target Markdown file (GitHub's slug rules).
Run from the repository root:  python docs/tools/check_readme_links.py
Exit code 1 if anything is broken.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILES = [ROOT / 'README.md', ROOT / 'CHANGELOG.md'] + sorted((ROOT / 'docs').glob('*.md'))

LINK = re.compile(r'!?\[(?:[^\[\]]|\[[^\]]*\])*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
IMG = re.compile(r'<(?:img|a)\s[^>]*(?:src|href)="([^"]+)"')


def slug(heading):
    s = heading.strip().lower()
    s = re.sub(r'<[^>]+>', '', s)
    s = re.sub(r'[`*_]', '', s)
    s = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', s)
    s = re.sub(r'[^\w\- ]', '', s)
    return s.replace(' ', '-')


def anchors(md):
    out, seen, fence = set(), {}, False
    for line in md.read_text(encoding='utf-8').splitlines():
        if line.startswith('```'):
            fence = not fence
        if fence:
            continue
        m = re.match(r'#{1,6}\s+(.*)', line)
        if m:
            a = slug(m.group(1))
            n = seen.get(a, 0)
            seen[a] = n + 1
            out.add(a if n == 0 else f'{a}-{n}')
    return out


def links(md):
    fence = False
    for i, line in enumerate(md.read_text(encoding='utf-8').splitlines(), 1):
        if line.startswith('```'):
            fence = not fence
        if fence:
            continue
        for m in list(LINK.finditer(line)) + list(IMG.finditer(line)):
            yield i, m.group(1)


def main():
    bad = n = 0
    for md in FILES:
        for line, target in links(md):
            if re.match(r'^(https?:|mailto:)', target):
                continue
            n += 1
            path, _, anchor = target.partition('#')
            dest = (md.parent / path).resolve() if path else md
            if not dest.exists():
                print(f'{md.relative_to(ROOT)}:{line}: missing {target}')
                bad += 1
                continue
            if anchor and dest.suffix == '.md' and anchor not in anchors(dest):
                print(f'{md.relative_to(ROOT)}:{line}: no heading for #{anchor} in {dest.relative_to(ROOT)}')
                bad += 1
    print(f'{n} relative links and images checked in {len(FILES)} files, {bad} broken')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
