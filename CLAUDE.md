# photo-cull

A Claude skill, also usable as plain Python scripts, that screens camera photos and videos and builds a local page where the user keeps or rejects each one. This file is for working on the code. `SKILL.md` is for using the skill.

## Pipeline

`screen_photos.py` (scan, group, shortlist) → `review_page.py` (fills `review_template.html`) → the user decides in `review.html` → `set_aside.py` (moves rejects).

All state lives in `_photo-review/`, inside the photo folder or beside a card's `DCIM`.

## Rules that must not break

- Never delete, rename or edit an original. Only `set_aside.py` moves files, only with `--go`, and `--undo` must put them back.
- Paths in the CSV files and links in the page stay relative, so a review can continue on another computer.
- The page works offline from `file://`: one HTML file, plain JavaScript, no dependencies, no network requests.
- Scripts stay resumable: stop at `--budget`, print `RERUN`, and continue from the saved CSV files. Rerunning keeps existing comments.
- Saved choices must still load after a change to the page or to `decisions.csv` and `decisions.js`.
- A flag is a hint, never a reason to reject. Photos the user did not decide on are left alone by default.

## Working here

- Python 3 with only the packages in `requirements.txt`. Keep the code compact and the wording on the page plain and short.
- There are no automated tests. Try changes on a folder of **copies**, with a few similar shots, a RAW, a `raw/` subfolder and a video:

  ```sh
  python3 scripts/screen_photos.py /tmp/test-photos
  python3 scripts/review_page.py --source /tmp/test-photos
  open /tmp/test-photos/_photo-review/review.html
  ```

  Then check Save, reload, undo and the keyboard shortcuts, and run `set_aside.py` without `--go`.
- For visual changes to the page, use the [Impeccable](https://impeccable.style/) design skill if it is installed (`critique`, then `polish`). Its suggestions don't override the rules above: no dependencies, no network requests.
- When behaviour or options change, update `SKILL.md` and `README.md` too. When the page looks different, update the screenshots in `docs/`.
- This repository is public. Never commit real photos, previews, review output or personal paths. Screenshots use drawn illustrations only.
