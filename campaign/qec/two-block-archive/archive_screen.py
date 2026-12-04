"""Screen the two Lin–Pryadko 2BGA archive tables for reported parameters."""
import re
import sys
from collections import Counter
from pathlib import Path
from zipfile import ZipFile


def load(path):
    records = []
    with ZipFile(path) as archive:
        for name in archive.namelist():
            tags = re.fullmatch(
                r'diswt(nonabelian|abelian)_wt(\d+)wtL(\d+)_order(\d+)_k(\d+)\.txt',
                name,
            )
            assert tags, name
            family, weight, left, order, dimension = tags.groups()
            weight, left, order, dimension = map(int, (weight, left, order, dimension))
            for row in archive.read(name).decode().splitlines():
                if not row.strip():
                    continue
                match = re.fullmatch(
                    r'\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\[[^\]]*\])\s+(\[[^\]]*\])\s*',
                    row,
                )
                assert match, (name, row)
                gorder, gid, k, d, a, b = match.groups()
                gorder, gid, k, d = map(int, (gorder, gid, k, d))
                assert (gorder, k) == (order, dimension), (name, row)
                assert len([v for v in re.findall(r'\d+', a) if v != '1']) + 1 == left, (name, row)
                assert left + len([v for v in re.findall(r'\d+', b) if v != '1']) + 1 == weight, (name, row)
                records.append((2*order, k, d, weight, family, gid, a, b, name))
    return records


def report(label, records, limit, minimum_k, rate_num, rate_den, target):
    pool = [
        r for r in records
        if r[0] <= limit and r[1] >= minimum_k and r[3] <= 6
        and r[1] * rate_den >= r[0] * rate_num
    ]
    matches = [r for r in pool if r[2] >= target]
    print(f'{label}: {len(pool)} size/dimension/rate/weight rows; {len(matches)} at target d>={target}')
    print(f'  pool by family: {dict(Counter(r[4] for r in pool))}; distance counts: {dict(sorted(Counter(r[2] for r in pool).items()))}')
    for family in ('abelian', 'nonabelian'):
        rows = [r for r in pool if r[4] == family]
        best = sorted(rows, key=lambda r: (-r[2], -r[1], r[0], r[3], r[5]))
        print(f'  {family} maximum distance examples:')
        for r in best[:5]:
            print(f'    {r}')
    return matches


if __name__ == '__main__':
    records = []
    for filename in sys.argv[1:]:
        path = Path(filename)
        rows = load(path)
        print(path.name, len(rows), 'rows', 'weights', dict(sorted(Counter(r[3] for r in rows).items())))
        records.extend(rows)
    report('BB72 record leg', records, 72, 12, 1, 6, 7)
    report('BB144 record leg', records, 144, 12, 1, 12, 13)
    report('Issue #26 reference rate', records, 144, 1, 3, 20, 7)
