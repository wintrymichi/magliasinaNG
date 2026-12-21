"""Check that every line of the old README landed in the new player docs.

For each non-empty line of the old README (outside code blocks it is the whole line; the
repository tree is compared line by line too) the check looks for it verbatim in
README.md, CHANGELOG.md or docs/*.md (links made relative to docs/ are put back first).
A line not found verbatim must still have all its keywords (numbers, `code`, file names,
identifiers, words of 8+ letters) somewhere in the new files.
Usage (from the repo root): python3 docs/tools/check_readme_split.py [git ref of the old README]
The default ref is the README of PR #162 (main before the split, with docs/release links).
"""
import collections
import glob
import re
import subprocess
import sys

REF = sys.argv[1] if len(sys.argv) > 1 else 'origin/claude/project-thread-zw7ytj'
old = subprocess.run(['git', 'show', REF + ':README.md'], capture_output=True, text=True, check=True).stdout
files = ['README.md', 'CHANGELOG.md'] + sorted(glob.glob('docs/*.md'))


def norm(t):
    t = t.replace('](../', '](').replace('](release/', '](docs/release/').replace('src="../', 'src="')
    t = re.sub(r'^(#+)\s*', '', t.strip())
    return re.sub(r'\s+', ' ', t)


new_lines = set()
new_text = ''
for f in files:
    for line in open(f, encoding='utf-8'):
        new_lines.add(norm(line))
    new_text += norm(open(f, encoding='utf-8').read()) + ' '


def keys(t):
    k = set(re.findall(r'`([^`]+)`', t))
    k |= set(re.findall(r'\d+(?:[.,]\d+)*', t))
    k |= set(re.findall(r'\b[\w-]+\.(?:md|py|yml|json|jpg|png|svg|zip|ps1|lua)\b', t))
    k |= set(re.findall(r'\b[A-Za-z]*_[A-Za-z0-9_]+\b', t))
    k |= {w for w in re.findall(r'[A-Za-zÀ-ÿ]{8,}', t)}
    return {norm(x) for x in k if len(x) > 1}


sec = '(header)'
stat = collections.OrderedDict()
bad = []
for line in old.split('\n'):
    if line.startswith('## '):
        sec = line[3:]
    if not line.strip() or line.strip() in ('```', '| | |', '|---|---|', '---'):
        continue
    a = stat.setdefault(sec, [0, 0, 0])
    a[0] += 1
    if norm(line) in new_lines:
        continue
    a[1] += 1
    miss = sorted(k for k in keys(line) if k not in new_text)
    if miss:
        a[2] += 1
        bad.append((sec, line[:100], miss))

print(f"{'section of the old README':58} lines  changed  missing")
for s, (n, c, m) in stat.items():
    print(f'{s[:58]:58} {n:5} {c:8} {m:8}')
for s, t, miss in bad:
    print(f'\nMISSING in [{s}] {t}\n  keywords: {miss}')
sys.exit(1 if bad else 0)
