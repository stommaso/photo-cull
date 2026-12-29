#!/usr/bin/env python3
"""Move rejected photos into a _to_delete folder beside the reviewed folder (card, Drive folder or any other). Deletes nothing. Shows the plan unless --go is given; --undo puts everything back."""
import argparse, csv, os, sys

def main():
    p = argparse.ArgumentParser()
    p.add_argument('decisions', help='decisions.csv saved from the review page')
    p.add_argument('--source', required=True, help='the folder that was reviewed, for example /Volumes/CARD/DCIM')
    p.add_argument('--raw-too', action='store_true', help='also set aside the RAW of photos kept as JPEG only')
    p.add_argument('--raw-untouched', action='store_true', help='also set aside the RAW of photos the user never decided on; ask first')
    p.add_argument('--go', action='store_true', help='move the files; without it, only show the plan')
    p.add_argument('--undo', action='store_true', help='move the files in _to_delete back')
    a = p.parse_args()
    src = os.path.realpath(a.source)
    if not os.path.isdir(src): sys.exit(f'cannot find {src}')
    bin_ = os.path.join(os.path.dirname(src), '_to_delete')  # beside the reviewed folder, so same card and no copying
    moves, skipped = [], []
    with open(a.decisions, newline='', encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            if r['decided'] != 'yes':  # leave these alone, unless their RAWs were asked for
                if not a.raw_untouched: continue
                todo = [('raw_not_kept', r['raw_pair'])]
            elif r['choice'] == 'reject': todo = [('rejected', r['file']), ('rejected', r['raw_pair'])]
            elif r['choice'] == 'jpeg' and a.raw_too: todo = [('raw_not_kept', r['raw_pair'])]
            else: continue
            for kind, rel in todo:
                if not rel: continue
                here, there = os.path.realpath(os.path.join(src, rel)), os.path.join(bin_, kind, os.path.basename(src), rel)
                if os.path.commonpath([here, src]) != src: sys.exit(f'outside the source: {rel}')
                if a.undo: here, there = there, here
                if not os.path.exists(here): skipped.append(f'not there: {rel}')
                elif os.path.exists(there): skipped.append(f'already at the destination: {rel}')
                else: moves.append((here, there, os.path.getsize(here)))
    for s in skipped: print('SKIP', s)
    print(f'{len(moves)} files, {sum(m[2] for m in moves) / 1e9:.2f} GB', '-> back in place' if a.undo else f'-> {bin_}')
    if not a.go: return print('PLAN ONLY, nothing moved. Add --go to move them.')
    for here, there, size in moves:
        os.makedirs(os.path.dirname(there), exist_ok=True)
        os.rename(here, there)  # a rename cannot cross disks, so it never copies
        if os.path.getsize(there) != size: sys.exit(f'STOPPED: size changed for {there}')
    print(f'MOVED {len(moves)} files')

if __name__ == '__main__': main()
