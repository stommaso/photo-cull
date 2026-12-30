---
name: photo-cull
description: Screen camera photos and videos for blurry, badly exposed and near-duplicate shots, suggest the best of each group, and build a page where the user keeps or rejects each one. Use when the user wants to check, cull or clean up pictures on an SD card, in a Google Drive folder or in any photo folder, or free up space before a backup.
---

# Photo cull

Shortlist weak and repeated shots, ideally before they are copied, so the user reviews tens or hundreds of pictures instead of thousands. The script only narrows the field. It cannot judge a photo, and film grain, shallow depth of field and deliberate soft or bright looks fool it, so never treat a flag as a reason to delete.

## Safety rules
- Screening and reviewing never change a photo. They only add the review folder. The one permitted change to photos is step 9, moving confirmed rejects into `_to_delete` beside the source, and only after the user says yes to the plan. Never delete or rename originals.
- All output goes to the review folder, `_photo-review`, inside the folder being reviewed. For a card's `DCIM` it sits beside it, at the top of the card. It travels with the photos, so the user can continue on another computer.
- Nothing is deleted on a first pass. Deletion needs the user's explicit yes to a named list of files, after the keepers are backed up and verified. Prefer that the user deletes them.

## Steps
1. Ask where the photos are if the user has not said: an SD card (`/Volumes/<card>/DCIM`), a Drive folder synced to the computer, or any other folder. Write access is needed for the review folder; if there is only read access, ask for write access or use `--out` with a folder on the computer. RAWs may sit beside the JPEGs or in a `raw` subfolder.
2. Run the script where the photos are (needs Python with OpenCV, numpy, Pillow):
   `python3 scripts/screen_photos.py <source> --budget 140`
   If `<source>/_photo-review` (or the one beside `DCIM`) already exists, tell the user and continue that review instead of starting over. Before the first run in a synced or shared folder, mention that the review folder syncs too, and that anyone who can open the folder sees its previews and comments. For one event out of a whole card, add `--name 2026-04` so each review gets its own subfolder, and pass the same `--name` to `review_page.py`.
   If it prints `RERUN`, run the same command again; it resumes. Options: `--limit 200` for a trial, `--from` and `--to` (YYYY-MM-DD, file dates) for one event.
   If it says that folders look empty, list them with the computer's own file tool (`device_list_dir`) or ask the user to open them in Finder, then run it again: a cloud folder can look empty until then, and its RAWs would be missed. Use `--empty-ok` only when they really are empty.
   If it says that files are online only, tell the user how many and how big they are, and ask before using `--online download`. `--online skip` leaves them out.
3. It writes `review.csv` (file, matching RAW, group number, score, reason, action, comment, sheet) and `sheets/sheet_NNN.jpg`, with groups kept together and three stills per video.
4. Tell the user that you will see the pictures, then look at every sheet. Open an original when a face is too small to judge. Judge focus on the subject (eyes first), shake, expressions, closed eyes, hidden or cut-off faces, and accidental shots.
5. In `review.csv`, write a short plain `comment` for each photo you judged ("The glass is out of focus", "Looks fine, background blurred on purpose", "DSCF1424 is a clearer take"). Set `action`:
   - in a group, `suggest-keep` for the best and `suggest-reject` for the ones it replaces. If two shots show different moments worth having, mark both `suggest-keep`, because the group button rejects everything else. Leave a shot `undecided` when it shows a different moment, expression or framing, or when you are unsure.
   - for a single photo or a video, `suggest-reject` only for a clear fault.
   Do not pick by the sharpness score alone. Say what you see and never guess who people are. Rerunning the script keeps these notes. A group shows the suggestion button only when every shot in it has a comment, so comment on all of them.
6. Build the page where the user decides:
   `python3 scripts/review_page.py --source <source>` (with the same `--name`, if any)
   Rerun while it prints `RERUN`. Only when the review folder is elsewhere (`--out`): pass that folder first, and add `--shown-as <source path on the user's computer>` if the script sees the photos under a different path.
7. The user opens `review.html`. It starts on **To check**, the flagged and similar shots, with one short reason under each. **Review N left** opens the first undecided photo in full view, where they press **Keep**, **Keep with RAW** or **Reject** (keys 1, 2, 3) and move on to the next. Click or pinch zooms, and the zoom stays in place between similar shots so focus can be compared. In the overview the same choices appear when pointing at a photo, and a group has **Keep best, reject N**, which keeps every `suggest-keep` and rejects all the others, `undecided` ones included.
   When **To check** is done, the button becomes **Look at the other N**: the photos that were not flagged. Tell the user those exist, because they were never asked about them and their RAWs are left out unless chosen. **Hide decided** and the search field (number, range or words from a comment) work everywhere. **Keep the N left** beside a date keeps the rest of that day as JPEG only.
   **Save decisions** moves no photo. In Chrome and Edge it asks once for a folder: tell the user to pick the one that holds `review.html`. It writes `decisions.csv`, and `decisions.js`, which the page reads when it opens. So on another computer (the card moved over, or the Drive folder synced there) opening the same `review.html` continues from the last save. One computer at a time: the last save wins. It does not run from the Drive website. Other browsers download `decisions.csv`; the user moves it there and uses **Load saved decisions**, under **View**, to bring it back.
   The originals stay where they are: the page holds only small previews (about 0.1 MB each).
8. Read the saved `decisions.csv` from the review folder (or Downloads), newest first. Paths are relative to the source, and `decided` says whether the user chose or left the default. State the counts and GB not copied, and check that they match what the user expects.
9. If the user wants the rejects set aside, show the plan first:
   `python3 scripts/set_aside.py <decisions.csv> --source <source> [--raw-too]`
   This needs write access to the source. `--raw-too` also sets aside the RAWs of photos kept as JPEG only. `--raw-untouched` does the same for photos the user never decided on: give their number and size separately and get a clear yes, because those were never looked at. After the user's yes, run it with `--go`. It moves files to `_to_delete` beside the source, uses no extra space, skips photos the user did not decide on, and `--undo --go` puts them back. The user deletes that folder. In a synced Drive folder the move also happens in Drive, and deleting there removes the backup copy, so say so first.
10. If the source is not the backup itself, copy by choice: `raw` copies the JPEG and RAF, `jpeg` the JPEG only, `reject` neither. Photos with no row are copied in full. Before leaving out RAWs of photos marked `decided` = no, ask as in step 9. Videos are copied unless the user says otherwise. Never copy `_photo-review` along as photos. Wiping the card also erases a review stored on it. Do not wipe the card until the backup is verified, and remind the user that a RAF they did not copy is gone once the card is wiped.

## Limits to tell the user
- Single shots are flagged only if they are among the softest of their day, so slight blur can slip through. A full manual look is still the only complete check.
- Bursts and repeat takes of one scene within 90 seconds are always listed, sharp or not, so the best frame can be chosen. Grouping compares layout and matching details, so it can still miss a retake from another angle, in another orientation or with a very blurred background.
- Videos are flagged only when very short or almost black. RAWs are not scored; a RAW follows the decision on its JPEG.
