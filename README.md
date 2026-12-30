# photo-cull

> Review camera photos and videos before you back them up: find blurry shots and near-duplicates, then keep or reject each one in a local web page.

It's a Claude skill that works on an SD card, a synced Google Drive folder or any other folder. The scripts also run on their own, without Claude.

## What it does

1. **Scans** the photos and videos and shortlists the ones worth a look.
2. **Suggests** the best shot of each group, with a short comment. This step needs Claude.
3. **Builds `review.html`**, where you compare, zoom and decide.
4. **Saves your choices** beside the page, in a `_photo-review` folder that travels with the photos.
5. **Sets rejects aside** in a `_to_delete` folder, after showing you the plan. It never deletes anything.

RAW files are left out by default: choose **Keep with RAW** for the photos you may want to edit.

## Examples

The pictures below are illustrations made for this page, not real photos.

**Overview.** Similar shots sit together, with one short reason under each photo. Here the scan found that `1201` is blurry and `1202` too soft compared with `1200`, and Claude added the comments and picked the best.

![Overview with groups of similar photos, a suggested best shot and the photos already rejected](docs/overview.jpg)

**Full view.** One press per photo, then on to the next. The zoom stays in place between similar shots, so you can compare the same detail.

![Full view of one photo with Keep, Keep with RAW and Reject buttons and the similar shots beside it](docs/full-view.jpg)

**What you can ask Claude**

- "Review the photos on my SD card before I back them up."
- "Check only the photos from 2 to 5 April, and suggest the best of each group."
- "Clean up the duplicates in this Drive folder. Don't look at the pictures, just group them."
- "I saved my decisions. Show me what would be set aside."

**What you get.** `decisions.csv` has one line per photo:

```csv
"file","raw_pair","choice","decided"
"DSCF1200.JPG","DSCF1200.RAF","jpeg","yes"
"DSCF1201.JPG","DSCF1201.RAF","reject","yes"
"DSCF1205.JPG","DSCF1205.RAF","raw","yes"
```

`jpeg` keeps the photo without its RAW, `raw` keeps both and `reject` keeps neither. `decided` is `no` for photos you left alone.

## Requirements

- Python 3 with the packages in `requirements.txt`
- A web browser. Chrome or Edge can save your choices straight into the review folder. Other browsers download `decisions.csv`.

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
REVIEW=/Volumes/CARD/_photo-review   # for any other folder: <folder>/_photo-review

# 1. Scan. Run it again while it prints RERUN.
python3 scripts/screen_photos.py "$SOURCE"

# 2. Build the page. Run it again while it prints RERUN.
python3 scripts/review_page.py --source "$SOURCE"

# 3. Open review.html, decide, press Save and pick the folder that holds review.html.
open "$REVIEW/review.html"

# 4. See what would be set aside. Add --go to move the files, or --undo --go to put them back.
python3 scripts/set_aside.py "$REVIEW/decisions.csv" --source "$SOURCE" --raw-too
```

### Continue on another computer

Everything about a review is in `_photo-review`: the page, the previews, the comments and your saved choices. Photos are linked relative to it. Plug the card into another computer, or open the synced folder there, and open `review.html`: it loads your last save.

- Save before you switch. The last save wins, so use one computer at a time.
- The Drive website can't run the page. The folder has to be synced to the computer.
- Anyone you share the folder with can see the previews and comments.
- Formatting the card also erases the review.

### Options

| Script | Option | Effect |
|---|---|---|
| `screen_photos.py` | `--from`, `--to` | Only files dated in this range (`YYYY-MM-DD`) |
| | `--limit N` | Only the first N files, for a trial |
| | `--online skip` or `download` | What to do with cloud files that are not on this computer. By default it stops and tells you |
| | `--empty-ok` | Go on although some folders look empty. By default it stops, because a cloud folder can look empty until it is opened |
| | `--budget N` | Seconds per run before it pauses (default 140) |
| | `--name NAME` | Keep several reviews apart, for example one per month of a card. Use the same name in `review_page.py` |
| | `--out PATH` | Put the review folder somewhere else, for example when the card is read-only. Pass that path first to `review_page.py` |
| `review_page.py` | `--shown-as PATH` | With `--out` only: the photo folder's path on your computer, if the script sees it under another one |
| `set_aside.py` | `--raw-too` | Also set aside the RAWs of photos you kept as JPEG only |
| | `--raw-untouched` | Also set aside the RAWs of photos you never decided on |
| | `--go`, `--undo` | Move the files, or put them back |

### Review page shortcuts

They work in full view, and in the overview on the selected photo (zoom is only in full view).

| Key | Action |
|---|---|
| `←` `→` | Previous or next photo |
| `1` `2` `3` | Keep, keep with RAW, reject |
| `Z`, `+`, `-` | Zoom |
| `U` | Undo |
| `Esc` | Close full view |

## Safety

- Scanning and reviewing never change your photos. They only add the `_photo-review` folder.
- `set_aside.py` moves files only with `--go`, never overwrites, and by default skips photos you did not decide on.
- In a synced Drive folder, moving or deleting a file also changes it in Drive.
- Keep the card until your backup is verified. A RAW you did not copy is gone once the card is wiped.

## Privacy

The scripts and the page run on your computer and send nothing. If you ask Claude to suggest the best shots, it looks at the contact sheets, so reduced-size copies of the shortlisted photos are sent to Claude. Skip that step to keep every picture local.

The review folder holds previews of your photos, and it syncs or travels with the folder it is in.

## Limits

- Flags are hints, not verdicts. Film grain, shallow depth of field and deliberately dark or bright shots can fool the blur check, and slight blur can slip through.
- Photos taken within 90 seconds of each other are grouped by layout and matching details. A retake from another angle or in another orientation may be missed.
- It scans JPEG photos and MOV, MP4 and M4V videos. RAWs are not scored: they follow the decision on their JPEG. The RAW can sit next to the JPEG or in a `raw` subfolder.
- Tested with Fujifilm files. Other common RAW extensions are recognised but untested.

## Files

| File | Purpose |
|---|---|
| `SKILL.md` | Instructions Claude follows |
| `CLAUDE.md` | Notes for changing the code with Claude Code |
| `scripts/screen_photos.py` | Scan, shortlist and contact sheets |
| `scripts/review_page.py` | Builds the review page |
| `scripts/review_template.html` | The page itself |
| `scripts/set_aside.py` | Moves rejects to `_to_delete` |
| `docs/` | Screenshots for this README |

## Credits

The review page design was guided by [Impeccable](https://impeccable.style/).

## Licence

[MIT](LICENSE)
