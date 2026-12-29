# photo-cull

> Review camera photos and videos before you back them up: find blurry shots and near-duplicates, then keep or reject each one in a local web page.

It's a Claude skill that works on an SD card, a synced Google Drive folder or any other folder. The scripts also run on their own, without Claude.

## What it does

1. **Scans** the photos and videos and shortlists the ones worth a look.
2. **Suggests** the best shot of each group, with a short comment. This step needs Claude.
3. **Builds `review.html`**, where you compare, zoom and decide.
4. **Saves `decisions.csv`**, the list of your choices.
5. **Sets rejects aside** in a `_to_delete` folder, after showing you the plan. It never deletes anything.

RAW files are off by default: tick **Keep the RAW too** for the photos you may want to edit.

## Requirements

- Python 3 with the packages in `requirements.txt`
- A web browser. Chrome or Edge can save `decisions.csv` straight into the review folder. Other browsers download it.

```sh
pip install -r requirements.txt
```

## Install as a Claude skill

For Claude Code, clone or link this folder into your skills folder:

```sh
ln -s "$(pwd)" ~/.claude/skills/photo-cull
```

Then ask something like "review the photos on my SD card before I back them up".

## Use the scripts directly

```sh
SOURCE=/Volumes/CARD/DCIM
REVIEW=~/Pictures/photo-review/my-trip

# 1. Scan. Run it again while it prints RERUN.
python3 scripts/screen_photos.py "$SOURCE" --out "$REVIEW"

# 2. Build the page. Run it again while it prints RERUN.
python3 scripts/review_page.py "$REVIEW" --source "$SOURCE"

# 3. Open review.html, decide, and save decisions.csv in the review folder.
open "$REVIEW/review.html"

# 4. See what would be set aside. Add --go to move the files, or --undo --go to put them back.
python3 scripts/set_aside.py "$REVIEW/decisions.csv" --source "$SOURCE" --raw-too
```

### Options

| Script | Option | Effect |
|---|---|---|
| `screen_photos.py` | `--from`, `--to` | Only files dated in this range (`YYYY-MM-DD`) |
| | `--limit N` | Only the first N files, for a trial |
| | `--online skip` or `download` | What to do with cloud files that are not on this computer. By default it stops and tells you |
| | `--budget N` | Seconds per run before it pauses (default 140) |
| `review_page.py` | `--shown-as PATH` | The folder's path on your computer, if the script sees it under another one |
| `set_aside.py` | `--raw-too` | Also set aside the RAWs of photos you kept as JPEG only |
| | `--raw-untouched` | Also set aside the RAWs of photos you never decided on |
| | `--go`, `--undo` | Move the files, or put them back |

### Review page shortcuts

| Key | Action |
|---|---|
| `←` `→` | Previous or next photo |
| `1` `2` `3` | Keep, keep with RAW, reject |
| `Z`, `+`, `-` | Zoom |
| `U` | Undo |
| `Esc` | Close the viewer |

## Safety

- Scanning and reviewing only read your photos.
- `set_aside.py` moves files only with `--go`, never overwrites, and by default skips photos you did not decide on.
- In a synced Drive folder, moving or deleting a file also changes it in Drive.
- Keep the card until your backup is verified. A RAW you did not copy is gone once the card is wiped.

## Privacy

The scripts and the page run on your computer and send nothing. If you ask Claude to suggest the best shots, it looks at the contact sheets, so reduced-size copies of the shortlisted photos are sent to Claude. Skip that step to keep every picture local.

The review folder holds previews of your photos. `.gitignore` excludes its usual files, but keep it outside this repository.

## Limits

- Flags are hints, not verdicts. Film grain, shallow depth of field and deliberately dark or bright shots can fool the blur check, and slight blur can slip through.
- Photos taken within 90 seconds of each other are grouped by layout and matching details. A retake from another angle or in another orientation may be missed.
- It scans JPEG photos and MOV, MP4 and M4V videos. RAWs are not scored: they follow the decision on their JPEG. The RAW can sit next to the JPEG or in a `raw` subfolder.
- Tested with Fujifilm files. Other common RAW extensions are recognised but untested.

## Files

| File | Purpose |
|---|---|
| `SKILL.md` | Instructions Claude follows |
| `scripts/screen_photos.py` | Scan, shortlist and contact sheets |
| `scripts/review_page.py` | Builds the review page |
| `scripts/review_template.html` | The page itself |
| `scripts/set_aside.py` | Moves rejects to `_to_delete` |

## Licence

[MIT](LICENSE)
