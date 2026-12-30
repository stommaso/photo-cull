#!/usr/bin/env python3
"""Group similar shots, shortlist likely bad JPEGs and list videos for visual review. Works on a card, a synced Drive folder or any folder. Reads the source only; writes scores, a manifest and review sheets to --out."""
import argparse, csv, datetime as dt, os, sys, time
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageOps

FIELDS = ['path', 'taken', 'sharp', 'fx', 'fy', 'dark', 'bright', 'thumb', 'kind', 'secs', 'raw']
PHOTO, VIDEO = ('.jpg', '.jpeg'), ('.mov', '.mp4', '.m4v')
RAW = ('.RAF', '.raf', '.CR3', '.CR2', '.NEF', '.ARW', '.ORF', '.RW2', '.DNG', '.dng')

def raw_of(path):
    """The RAW next to a JPEG, or in a raw subfolder."""
    folder, name = os.path.split(os.path.splitext(path)[0])
    for d in (folder, os.path.join(folder, 'raw')):
        for ext in RAW:
            if os.path.exists(os.path.join(d, name + ext)): return os.path.join(d, name + ext)
    return ''

def frames(path, spots=(0.1, 0.5, 0.9)):
    """Length in seconds and a few RGB stills of a video."""
    v = cv2.VideoCapture(path)
    n, fps = v.get(cv2.CAP_PROP_FRAME_COUNT), v.get(cv2.CAP_PROP_FPS) or 25
    out = []
    for s in spots:
        v.set(cv2.CAP_PROP_POS_FRAMES, int(n * s))
        ok, im = v.read()
        if ok: out.append(cv2.cvtColor(im, cv2.COLOR_BGR2RGB))
    v.release()
    if not out: raise ValueError('no readable frame')
    return n / fps, out

def measure_video(path, offset):
    secs, ims = frames(path)
    return dict(path=path, taken=os.path.getmtime(path) - offset, sharp=0, fx=.5, fy=.5, bright=0, thumb='',
                dark=round(min(float((cv2.cvtColor(i, cv2.COLOR_RGB2GRAY) < 16).mean()) for i in ims), 3), kind='video', secs=round(secs, 1), raw='')

def detail(a):
    """Edge crispness of the sharpest tiles, and where the best one is (as fractions of width and height)."""
    a = cv2.GaussianBlur(a, (0, 0), 1).astype(np.float32)
    gx = cv2.Sobel(a, cv2.CV_32F, 1, 0) / 8
    gy = cv2.Sobel(a, cv2.CV_32F, 0, 1) / 8
    h, w = a.shape
    out = []
    for i in range(12):
        for j in range(12):
            s = np.s_[i*h//12:(i+1)*h//12, j*w//12:(j+1)*w//12]
            if a[s].std() < 12: continue  # skip flat areas, where only grain is measured
            spread = np.percentile(a[s], 99) - np.percentile(a[s], 1)
            v = min(np.percentile(np.abs(gx[s]), 99), np.percentile(np.abs(gy[s]), 99)) / (spread + 1)
            out.append((float(v), (j + 0.5) / 12, (i + 0.5) / 12))
    if not out: return 0.0, 0.5, 0.5
    out.sort(reverse=True)
    return float(np.mean([v for v, _, _ in out[:7]])), out[0][1], out[0][2]

def measure(path):
    im = Image.open(path)
    ex = im.getexif().get_ifd(0x8769)
    try:
        t = dt.datetime.strptime(ex.get(36867), '%Y:%m:%d %H:%M:%S').timestamp() + float('0.' + str(ex.get(37521, '0')).strip())
    except (TypeError, ValueError):
        t = os.path.getmtime(path)
    im.draft('L', (1560, 1560))
    g = im.convert('L')
    g.thumbnail((1560, 1560))
    a = np.asarray(g)
    sharp, fx, fy = detail(a)
    small = cv2.resize(a, (16, 16), interpolation=cv2.INTER_AREA)
    return dict(path=path, taken=t, sharp=round(sharp, 4), fx=round(fx, 3), fy=round(fy, 3),
                dark=round(float((a < 8).mean()), 3), bright=round(float((a > 247).mean()), 3), thumb=small.tobytes().hex(), kind='photo', secs=0, raw=raw_of(path))

ORB = cv2.ORB_create(1500)

def points(path):
    """Recognisable details of a photo, used to tell whether two photos show the same scene."""
    im = Image.open(path); im.draft('L', (700, 700))
    im = ImageOps.exif_transpose(im).convert('L'); im.thumbnail((640, 640))
    keys, desc = ORB.detectAndCompute(np.asarray(im), None)
    return im.width > im.height, np.float32([k.pt for k in keys]), desc

def shared(a, b):
    """How many details line up between two photos; 0 when one is portrait and the other landscape."""
    if a[0] != b[0] or a[2] is None or b[2] is None or min(len(a[2]), len(b[2])) < 10: return 0
    pairs = [m[0] for m in cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(a[2], b[2], k=2) if len(m) == 2 and m[0].distance < 0.75 * m[1].distance]
    if len(pairs) < 8: return 0
    cv2.setRNGSeed(1)
    _, ok = cv2.findHomography(a[1][[m.queryIdx for m in pairs]], b[1][[m.trainIdx for m in pairs]], cv2.RANSAC, 8)
    return 0 if ok is None else int(ok.sum())

def short(path, src):
    """Paths are stored relative to the source, so a review can be continued on another computer."""
    return os.path.relpath(path, src).replace(os.sep, '/') if path else ''

def full(path, src):
    return os.path.normpath(os.path.join(src, path)) if path else ''

def compare(rows, out, src, deadline):
    """Compare each photo with the one before it: {(path, path): shared details}, or None if time runs out."""
    cache, found, last = os.path.join(out, 'matches.csv'), {}, (None, None)
    if os.path.exists(cache):
        with open(cache, newline='') as f: found = {(r[0], r[1]): int(r[2]) for r in csv.reader(f) if len(r) == 3}
    rows = sorted((r for r in rows if r['kind'] == 'photo'), key=lambda r: (r['taken'], r['path']))
    with open(cache, 'a', newline='') as f:
        for q, r in zip(rows, rows[1:]):
            key = (short(q['path'], src), short(r['path'], src))
            if key in found or r['taken'] - q['taken'] > 90: continue
            if time.time() > deadline: return None
            a = last[1] if last[0] == q['path'] else points(q['path'])
            b = points(r['path']); last = (r['path'], b)
            found[key] = shared(a, b); csv.writer(f).writerow([*key, found[key]]); f.flush()
    return found

def flag(rows, matches, src):
    """Return (row, group, reasons): similar shots, single shots that look soft or badly exposed, then every video."""
    videos = sorted((r for r in rows if r['kind'] == 'video'), key=lambda r: (r['taken'], r['path']))
    rows = [r for r in rows if r['kind'] == 'photo']
    days = {}
    for r in rows:
        days.setdefault(dt.date.fromtimestamp(r['taken']), []).append(r['sharp'])
    limit = {d: min(float(np.percentile(v, 8)), 0.75 * float(np.median(v))) for d, v in days.items()}
    def own(r):
        why = []
        if r['sharp'] <= limit[dt.date.fromtimestamp(r['taken'])]: why.append('possibly soft')
        if r['dark'] > 0.9: why.append('almost black')
        if r['bright'] > 0.75: why.append('almost white')
        return why
    vec = lambda r: np.frombuffer(bytes.fromhex(r['thumb']), np.uint8).astype(int)
    def alike(r, q):
        gap, a, b = r['taken'] - q['taken'], vec(r), vec(q)
        if gap <= 3 and np.abs(a - b).mean() <= 25: return True  # burst
        if gap > 90: return False
        a, b = a - a.mean(), b - b.mean()  # another take of the same scene, even if the exposure changed
        layout = (a * b).sum() / max(np.sqrt((a * a).sum() * (b * b).sum()), 1)
        same = matches.get((short(q['path'], src), short(r['path'], src)), 0)
        return layout >= 0.85 or same >= 35 or layout >= 0.75 and same >= 15
    groups, group = [], []
    for r in sorted(rows, key=lambda r: (r['taken'], r['path'])):
        if group and not alike(r, group[-1]):
            groups.append(group); group = []
        group.append(r)
    if group: groups.append(group)
    out, n = [], 0
    for g in groups:
        if len(g) == 1:
            why = own(g[0])
            if why: out.append((g[0], '', '; '.join(why)))
            continue
        n += 1
        best = max(r['sharp'] for r in g)
        for r in g:
            why = own(r) + (['softest of similar'] if r['sharp'] < 0.8 * best else [])
            out.append((r, n, '; '.join(why) or 'similar'))
    for r in videos:
        out.append((r, '', '; '.join(['video'] + ['very short'] * (r['secs'] < 2) + ['almost black'] * (r['dark'] > 0.95))))
    return out

def cell(r, label, height=380):
    """One labelled picture for a sheet; a video shows its start, middle and end."""
    if r['kind'] == 'video':
        ims = [Image.fromarray(a) for a in frames(r['path'])[1]]
        label += f"  {r['secs']:.0f}s"
        height = 200
    else:
        im = Image.open(r['path']); im.draft('RGB', (1200, 1200))
        ims = [ImageOps.exif_transpose(im).convert('RGB')]
    ims = [im.resize((round(im.width * height / im.height), height), Image.LANCZOS) for im in ims]
    out = Image.new('RGB', (sum(im.width + 4 for im in ims), height + 16), 'black')
    x = 0
    for im in ims: out.paste(im, (x, 0)); x += im.width + 4
    ImageDraw.Draw(out).text((3, height + 2), label, fill='white')
    return out

def pages(flagged, size=16):
    """Split the shortlist into sheets of about 16 without cutting a group in two."""
    out, last = [[]], None
    for item in flagged:
        same = item[1] and item[1] == last
        if len(out[-1]) >= size and not (same and len(out[-1]) < 2 * size): out.append([])
        out[-1].append(item); last = item[1]
    return [p for p in out if p]

def base_of(src):
    """Where the review folder lives: in the photo folder itself, or beside DCIM on a camera card."""
    return os.path.dirname(src) if os.path.basename(src).upper() == 'DCIM' else src

def main():
    p = argparse.ArgumentParser()
    p.add_argument('source'); p.add_argument('--out', help='review folder; by default _photo-review inside the source, or beside DCIM on a card')
    p.add_argument('--name', default='', help='subfolder of _photo-review, for example 2026-04, to keep several reviews of one card apart')
    p.add_argument('--budget', type=float, default=140, help='seconds; rerun until it reports DONE')
    p.add_argument('--limit', type=int, default=0, help='only the first N photos, for a trial')
    p.add_argument('--from', dest='first', help='only files dated from this day, YYYY-MM-DD')
    p.add_argument('--to', dest='last', help='only files dated up to this day, YYYY-MM-DD')
    p.add_argument('--online', choices=['ask', 'skip', 'download'], default='ask', help='what to do with cloud files that are not on this computer')
    p.add_argument('--empty-ok', action='store_true', help='go on although some folders look empty')
    a = p.parse_args()
    t0 = time.time()
    src = os.path.realpath(a.source)
    if not os.path.isdir(src): sys.exit(f'cannot find {src}')
    out = os.path.realpath(a.out or os.path.join(base_of(src), '_photo-review', a.name))
    if (out + os.sep).startswith(src + os.sep) and '_photo-review' not in os.path.relpath(out, src).split(os.sep): sys.exit('inside the source, the review folder must be called _photo-review')
    empty = [os.path.relpath(d, src) for d, ds, fs in os.walk(src) if not ds and not fs and not {'_to_delete', '_photo-review'} & set(d.split(os.sep))]
    if empty and not a.empty_ok: sys.exit(f"these folders look empty: {', '.join(empty)}. A cloud folder can look empty until it is opened on this computer. Open them, or add --empty-ok if they really are empty.")
    os.makedirs(os.path.join(out, 'sheets'), exist_ok=True)
    photos = sorted(os.path.join(d, f) for d, _, fs in os.walk(src) if not {'_to_delete', '_photo-review'} & set(d.split(os.sep)) for f in fs
                    if f.lower().endswith(PHOTO + VIDEO) and not f.startswith('._'))
    photos.sort(key=lambda x: x.lower().endswith(VIDEO))  # videos last
    day = lambda x: dt.date.fromtimestamp(os.path.getmtime(x)).isoformat()
    if a.first or a.last: photos = [x for x in photos if (a.first or '') <= day(x) <= (a.last or '9999')]
    if a.limit: photos = photos[:a.limit]
    if not photos: sys.exit('no photos or videos found')
    if a.online != 'download':
        away = {x: s.st_size for x in photos for s in [os.stat(x)] if s.st_size and getattr(s, 'st_blocks', 1) == 0}
        if away and a.online == 'ask':
            sys.exit(f'{len(away)} of {len(photos)} files ({sum(away.values()) / 1e9:.1f} GB) are online only and would be downloaded. Add --online skip or --online download.')
        photos = [x for x in photos if x not in away]
    cache = os.path.join(out, 'scores.csv'); done = {}
    if os.path.exists(cache):
        with open(cache, newline='') as f:
            for r in csv.DictReader(f):
                if 'kind' not in r: r.update(kind='photo', secs=0, raw=raw_of(r['path']))  # made by an older version
                for k in ('taken', 'sharp', 'fx', 'fy', 'dark', 'bright', 'secs'): r[k] = float(r[k])
                r.update(path=full(r['path'], src), raw=full(r['raw'], src))
                done[r['path']] = r
        with open(cache, 'w', newline='') as f:
            w = csv.DictWriter(f, FIELDS); w.writeheader(); w.writerows(dict(r, path=short(r['path'], src), raw=short(r['raw'], src)) for r in done.values())
    new = not os.path.exists(cache)
    offset = None  # file dates can be hours off the camera clock
    with open(cache, 'a', newline='') as f:
        w = csv.DictWriter(f, FIELDS)
        if new: w.writeheader()
        for path in photos:
            if path in done: continue
            if time.time() - t0 > a.budget: break
            if path.lower().endswith(VIDEO) and offset is None:
                gaps = [os.path.getmtime(x) - done[x]['taken'] for x in photos if x in done and done[x]['kind'] == 'photo']
                offset = round(float(np.median(gaps)) / 900) * 900 if gaps else 0
                if abs(offset) > 14 * 3600: offset = 0
            try: r = measure_video(path, offset) if path.lower().endswith(VIDEO) else measure(path)
            except Exception as e:
                print('UNREADABLE', path, e); continue
            w.writerow(dict(r, path=short(path, src), raw=short(r['raw'], src))); f.flush(); done[path] = r
    left = [x for x in photos if x not in done]
    print(f'scored {len(photos) - len(left)} of {len(photos)}')
    if left and time.time() - t0 > a.budget: return print('RERUN to continue')
    rows = [done[x] for x in photos if x in done]
    matches = compare(rows, out, src, t0 + a.budget)
    if matches is None: return print('RERUN to finish comparing photos')
    flagged = flag(rows, matches, src)
    manifest = os.path.join(out, 'review.csv'); old = {}
    if os.path.exists(manifest):
        with open(manifest, newline='') as f:
            old = {full(r['file'], src): r for r in csv.DictReader(f)}
    names, listing = '\n'.join(['groups'] + [short(r['path'], src) for r, _, _ in flagged]), os.path.join(out, 'sheets', 'shortlist.txt')
    if not os.path.exists(listing) or open(listing).read() != names:
        with open(listing, 'w') as f: f.write(names)  # sheets older than this file are redrawn
    sheets = pages(flagged)
    with open(manifest, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['file', 'raw_pair', 'burst', 'sharpness', 'reason', 'action', 'comment', 'sheet'])
        for n, page in enumerate(sheets, 1):
            for r, burst, why in page:
                mine = old.get(r['path'], {})  # keep notes already made
                w.writerow([short(r['path'], src), short(r['raw'], src), burst, r['sharp'], why, mine.get('action') or 'undecided', mine.get('comment') or '', n])
    for n, page in enumerate(sheets, 1):
        name = os.path.join(out, 'sheets', f'sheet_{n:03}.jpg')
        if os.path.exists(name) and os.path.getmtime(name) >= os.path.getmtime(listing): continue
        if time.time() - t0 > a.budget: return print('RERUN to finish the sheets')
        x = y = tall = 0; spots, last = [], None
        for r, burst, why in page:
            c = cell(r, ' '.join([os.path.splitext(os.path.basename(r['path']))[0], f'G{burst}' if burst else '', '' if why == 'similar' else why]))
            if x and (x + c.width > 1800 or burst != last and x > 1300): x, y, tall = 0, y + tall + 6, 0
            elif x and burst != last: x += 24  # a gap between groups
            spots.append((c, x, y)); x += c.width; tall = max(tall, c.height); last = burst
        sheet = Image.new('RGB', (max(x + c.width for c, x, _ in spots), y + tall), 'gray')
        for c, x, y in spots: sheet.paste(c, (x, y))
        sheet.save(name, quality=85)
    print(f'DONE: {len(flagged)} to review of {len(photos)}; see {out}/review.csv and sheets/')

if __name__ == '__main__': main()
