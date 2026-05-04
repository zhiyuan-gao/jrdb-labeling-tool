# JRDB Zoom Labeling Tool

This repository contains the Python labeling scripts only. Dataset folders, source JSON files, images, and labeling output files are intentionally not included.

## Files

- `jrbd_labeling_tool.py`: the original labeling script.
- `jrbd_labeling_tool_zoom.py`: the enhanced script with a zoomed crop of the current bounding box.
- `labels.txt`: label options used by the dropdowns.

## Environment

Create a conda environment:

```bash
conda create -n pack_7 python=3.10 opencv pillow tk
conda activate pack_7
```

## Data Layout

Put each sequence JSON file and its image folder in the same directory as the script:

```text
project/
  jrbd_labeling_tool_zoom.py
  labels.txt
  svl-meeting-gates-2-2019-04-08_1.json
  svl-meeting-gates-2-2019-04-08_1/
    000000.jpg
    000001.jpg
```

The script uses `sequence_name` near the top of `jrbd_labeling_tool_zoom.py`:

```python
sequence_name = "svl-meeting-gates-2-2019-04-08_1"
```

Change that value to switch sequences.

## Run

```bash
cd /path/to/project
conda activate pack_7
python jrbd_labeling_tool_zoom.py
```

By default, the script resumes from the next unlabeled box based on the saved output file.

To recheck the first frame:

```bash
python jrbd_labeling_tool_zoom.py --review-first-frame
```

To start at a specific frame and box, use 1-based numbers:

```bash
python jrbd_labeling_tool_zoom.py --start-frame 10 --start-box 1
```

## Output

Labels are saved under `bbox_labels/` with one file per sequence:

```text
bbox_labels/bbox_labels_<sequence_name>.json
```

The zoom script saves after each `Next Box` click, so corrections are written immediately.

## Apply Combination

`Apply Combination` is built from the current sequence's saved labels. If a saved label combination is corrected and no other box uses it, it disappears from the dropdown after `Next Box`.

Combination labels are displayed in a fixed order:

```text
object type -> position -> color/clothes -> gender -> action
```

Example:

```text
people | people_on_the_left | people_in_dark_clothes | people_which_are_men | people_which_are_standing
```

## Notes

- If a box should be skipped or cannot be identified, use an explicit label such as `other` instead of leaving every label as `None`.
- If you accidentally save a wrong label and it appears in `Apply Combination`, correct the box that contains it and click `Next Box`.
- The repository `.gitignore` excludes datasets, images, source JSON files, and labeling outputs.

