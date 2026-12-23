"""The order in which zone_build.yml starts the zones: the biggest first.

    python zone_order.py '["ti_0_0", "ti_1_0"]' sizes.tsv        -> the same list, sorted, as JSON

sizes.tsv: "<asset name>\\t<bytes>" of the release with an earlier build of the zones (<zone>.zip and <zone>_part<n>.zip,
their sizes together). A zone that is not there comes first, since nothing says that it is small; zones of the same size
keep the order of the list.
"""
import json
import os
import re
import sys


def order(zones, sizes):
    total = {}
    for name, size in sizes:
        m = re.fullmatch(r"(ti_m?\d+_m?\d+)(_part\d+)?\.zip", name)
        if m:
            total[m[1]] = total.get(m[1], 0) + size
    return sorted(zones, key=lambda z: -total.get(z, float("inf")))


def main(zones, path):
    rows = []
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            f = line.rstrip("\n").split("\t")
            if len(f) == 2 and f[1].isdigit():
                rows.append((f[0], int(f[1])))
    print(json.dumps(order(json.loads(zones), rows)))


if __name__ == "__main__":
    main(*sys.argv[1:3])
