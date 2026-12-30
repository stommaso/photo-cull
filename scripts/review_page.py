#!/usr/bin/env python3
"""Build review.html in the review folder made by screen_photos.py. Reads the photos only."""
import argparse, csv, datetime as dt, json, os, sys, time, uuid
from urllib.parse import quote
import cv2
from PIL import Image, ImageOps

PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'review_template.html')

def explain(rows):
    """Say in plain words why each photo of one group is on the shortlist: {path: (tags, text)}."""
    best = max(rows, key=lambda r: float(r['sharpness']))
    top, n, out = float(best['sharpness']), len(rows), {}
    name = lambda r: os.path.splitext(os.path.basename(r['file']))[0]
    spread = min(float(r['sharpness']) for r in rows) < 0.9 * top
    for r in rows:
        tags, text = [], []
        if n > 1:
            tags.append('similar')
            if not spread: pass  # said once for the whole group
            elif r is best: text.append('Measures sharpest of the group.')
            elif float(r['sharpness']) < 0.9 * top: text.append(f'Measures softer than {name(best)}.')
            else: text.append('Measures about as sharp as the best one.')
        if 'possibly soft' in r['reason'] and 'almost' not in r['reason']:
            tags.append('soft'); text.append('Among the softest shots of that day.')
        if 'almost black' in r['reason']: tags.append('exposure'); text.append('Almost entirely black.')
        if 'almost white' in r['reason']: tags.append('exposure'); text.append('Almost entirely white.')
        if 'video' in r['reason'] and tags or 'very short' in r['reason']: tags = ['clip']
        if 'very short' in r['reason']: text.append('Very short, maybe recorded by accident.')
        if r.get('action') == 'suggest-reject': tags.append('suggested')
        if r.get('action') == 'suggest-keep' and n > 1: tags.append('pick')
        out[r['file']] = (tags, ' '.join(text))
    if any(not r.get('comment') for r in rows):  # a pick counts only if every shot of the group was looked at
        for tags, _ in out.values():
            if 'pick' in tags: tags.remove('pick')
    return out

def base_of(src):
    """Where the review folder lives: in the photo folder itself, or beside DCIM on a camera card."""
    return os.path.dirname(src) if os.path.basename(src).upper() == 'DCIM' else src

def main():
    p = argparse.ArgumentParser()
    p.add_argument('out', nargs='?', help='review folder made by screen_photos.py; by default the one inside the source')
    p.add_argument('--name', default='', help='the --name given to screen_photos.py')
    p.add_argument('--source', required=True, help='the folder screen_photos.py was given')
    p.add_argument('--shown-as', help="that folder's path on the user's computer, if the script sees it under another one")
    p.add_argument('--budget', type=float, default=140)
    a = p.parse_args(); t0 = time.time(); src = os.path.realpath(a.source)
    if not os.path.isdir(src): sys.exit(f'cannot find {a.source} (is the card connected?)')
    out = os.path.realpath(a.out or os.path.join(base_of(src), '_photo-review', a.name))
    full = lambda x: os.path.normpath(os.path.join(src, x)) if x else ''
    with open(os.path.join(out, 'scores.csv'), newline='') as f:
        rows = [dict(r, path=full(r['path']), raw=full(r['raw'])) for r in csv.DictReader(f)]
    rows.sort(key=lambda r: (float(r['taken']), r['path']))
    with open(os.path.join(out, 'review.csv'), newline='') as f:
        review = {full(r['file']): dict(r, file=full(r['file'])) for r in csv.DictReader(f)}
    os.makedirs(os.path.join(out, 'previews'), exist_ok=True)
    together = {}
    for r in review.values(): together.setdefault(r['burst'] or r['file'], []).append(r)
    notes = {}
    for g in together.values(): notes.update(explain(g))
    groups, last = [], None
    for i, r in enumerate(rows):
        path = r['path']
        if not os.path.exists(path): continue  # moved away since the photos were scored
        name = os.path.basename(path)
        preview = f"previews/{os.path.basename(os.path.dirname(path))}_{os.path.splitext(name)[0]}.jpg"
        target = os.path.join(out, preview)
        if not os.path.exists(target):
            if time.time() - t0 > a.budget: return print(f'RERUN to continue ({i} of {len(rows)} previews)')
            if r['kind'] == 'video':
                v = cv2.VideoCapture(path); v.set(cv2.CAP_PROP_POS_FRAMES, int(v.get(cv2.CAP_PROP_FRAME_COUNT) / 2))
                ok, a_ = v.read(); v.release()
                if not ok: print('UNREADABLE', path); continue
                im = Image.fromarray(cv2.cvtColor(a_, cv2.COLOR_BGR2RGB))
            else:
                im = Image.open(path); im.draft('RGB', (900, 900))
                im = ImageOps.exif_transpose(im).convert('RGB')
            im.thumbnail((900, 900))
            im.save(target + '.tmp', 'JPEG', quality=80); os.replace(target + '.tmp', target)
        raw = r['raw'] if r['raw'] and os.path.exists(r['raw']) else ''
        info = review.get(path, {})
        tags, why = notes.get(path, ([], ''))
        with Image.open(target if r['kind'] == 'video' else path) as im:
            w, h = im.size
            if im.getexif().get(274, 1) >= 5: w, h = h, w
        item = dict(path=path, name=name, preview=preview, w=w, h=h, time=dt.datetime.fromtimestamp(float(r['taken'])).strftime('%H:%M:%S'),
                    raw=raw, jpg=os.path.getsize(path), rawsize=os.path.getsize(raw) if raw else 0,
                    tags=tags, why=why, secs=float(r['secs']), video=r['kind'] == 'video', comment=info.get('comment') or '')
        day = dt.date.fromtimestamp(float(r['taken'])).isoformat()
        burst = info.get('burst') or None
        if burst and burst == last and groups[-1]['day'] == day: groups[-1]['items'].append(item)
        else: groups.append(dict(day=day, items=[item]))
        last = burst
    seen, together = a.shown_as or src, (out + os.sep).startswith(base_of(src) + os.sep)  # in the same place: link the photos relative to the page
    mark = os.path.join(out, 'review_id.txt')  # ties saved choices to this review, on any computer
    if not os.path.exists(mark):
        with open(mark, 'w') as f: f.write(uuid.uuid4().hex)
    with open(mark) as f: key = f.read().strip()
    for g in groups:
        for item in g['items']:
            rel = os.path.relpath(item['path'], src)
            item['full'] = quote(os.path.relpath(item['path'], out).replace(os.sep, '/')) if together else 'file://' + quote(os.path.join(seen, rel))
            item['path'] = rel.replace(os.sep, '/')
            item['raw'] = os.path.relpath(item['raw'], src).replace(os.sep, '/') if item['raw'] else ''
    safe = lambda x: json.dumps(x).replace('<', '\\u003c')
    with open(os.path.join(out, 'review.html'), 'w', encoding='utf-8') as f:
        f.write(open(PAGE, encoding='utf-8').read().replace('__KEY__', safe(key)).replace('__OLDKEY__', safe(seen + '|' + os.path.basename(out))).replace('__DATA__', safe(groups)))
    print(f'DONE: {len(rows)} photos in {out}/review.html')

if __name__ == '__main__': main()
