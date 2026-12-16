# Photo Review

![Photo Review · Project House](assets/project-house-hero.svg)


A local Windows gallery for reviewing files in `~/Downloads/Photos`. It supports browser previews where available, keyboard selection, date groups from EXIF capture metadata, and moving confirmed selections to the Windows Recycle Bin.

## Run

```powershell
python -m pip install -r requirements.txt
python photo-review.py
```

The app listens only on `127.0.0.1:8765` and opens the gallery in your browser. Press `Ctrl+C` in the terminal to stop it. Files without EXIF capture dates appear in the undated group.

## Keyboard

- Arrow keys: move through the gallery
- Space: select or deselect the current file
- Delete: open the confirmation for selected files

Deletion sends files to the Windows Recycle Bin after confirmation.

A date checkbox applies only to matches in the current search. Previous selections remain selected when the search changes. The confirmation shows every path, with hidden ones first. After a partial failure, review the reasons and use **Retry selected failures** to confirm only the checked files that failed.

The grid uses reduced, orientation-corrected image previews. **Open file** still streams the original. Audio and video support bounded byte-range requests for seeking.

Regression checks use synthetic files and a fake Recycle Bin: run `python -m unittest discover -s tests` and `node --test tests/grid.test.mjs`.
