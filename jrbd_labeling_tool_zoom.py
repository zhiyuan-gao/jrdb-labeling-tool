import os
import argparse
import cv2
import json
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk


# -------------------------
# Paths (JRDB)
# -------------------------
home = os.path.expanduser("~")

# CHANGE THE SEQUENCE NAME HERE !!!
sequence_name = "svl-meeting-gates-2-2019-04-08_1"

gt_file = f"{sequence_name}.json"

# 🔧 Make sure this path is correct
image_dir = f"{sequence_name}"

output_dir = "bbox_labels"
os.makedirs(output_dir, exist_ok=True)

output_file = f"{output_dir}/bbox_labels_{sequence_name}.json"
labels_file = "labels.txt"

MAX_LABELS = 10
LABEL_DROPDOWN_WIDTH = 48


def parse_args():
    parser = argparse.ArgumentParser(description="JRDB bbox labeling tool with zoom view.")
    parser.add_argument(
        "--review-first-frame",
        action="store_true",
        help="Start at frame 1, box 1 instead of resuming from the last labeled box."
    )
    parser.add_argument(
        "--start-frame",
        type=int,
        help="Start at this 1-based frame number instead of resuming."
    )
    parser.add_argument(
        "--start-box",
        type=int,
        default=1,
        help="Start at this 1-based box number when --start-frame is used."
    )
    return parser.parse_args()


args = parse_args()


# -------------------------
# Load Labels (READ ONLY)
# -------------------------
labels = []

if os.path.exists(labels_file):
    with open(labels_file, "r") as f:
        for line in f:
            label = line.strip().replace('"','').replace(',','')
            if label:
                labels.append(label)

dropdown_labels = ["None"] + labels


# -------------------------
# Load JRDB bounding boxes
# -------------------------
frame_boxes = {}

with open(gt_file, "r") as f:
    data = json.load(f)

frames = data["labels"]

for frame_name, objects in frames.items():

    frame_id = int(os.path.splitext(frame_name)[0])
    frame_boxes.setdefault(frame_id, [])

    for obj in objects:

        label_id = obj.get("label_id", "unknown:0")

        if ":" in label_id:
            _, obj_id = label_id.split(":")
            obj_id = int(obj_id)
        else:
            obj_id = -1

        box = obj["box"]

        if isinstance(box, list):
            x, y, w, h = box
        else:
            x = box["x"]
            y = box["y"]
            w = box["w"]
            h = box["h"]

        frame_boxes[frame_id].append({
            "id": obj_id,
            "bbox": [int(x), int(y), int(w), int(h)],
            "labels": [None] * MAX_LABELS
        })


# -------------------------
# Load images
# -------------------------
image_paths = sorted(
    [os.path.join(image_dir, f)
     for f in os.listdir(image_dir)
     if f.endswith(".jpg")]
)


# -------------------------
# Load existing results
# -------------------------
if os.path.exists(output_file):

    with open(output_file, "r") as f:
        existing = json.load(f)

    for frame_id, boxes in existing.items():

        frame_id = int(frame_id)

        if frame_id not in frame_boxes:
            continue

        for existing_box in boxes:
            for box in frame_boxes[frame_id]:
                if box["id"] == existing_box["id"]:
                    box["labels"] = existing_box.get("labels", [None]*MAX_LABELS)


# -------------------------
# Combination Storage
# -------------------------
label_combinations = []
combo_display_map = {}


LABEL_TYPE_ORDER = {
    "people": 0,
    "pedestrians": 1,
    "cars": 2,
    "vehicles": 3,
    "light": 4,
    "other": 5,
}

LABEL_POSITION_ORDER = {
    "_in_front_of_us": 0,
    "_on_the_left": 1,
    "_on_the_right": 2,
}

LABEL_COLOR_ORDER = {
    "_in_bright_": 0,
    "_in_dark_": 1,
    "_in_black_": 2,
    "_in_white_": 3,
}

LABEL_GENDER_ORDER = {
    "_which_are_men": 0,
    "_which_are_women": 1,
}

LABEL_ACTION_ORDER = {
    "_which_are_sitting": 0,
    "_which_are_standing": 1,
    "_which_are_walking": 2,
    "_on_bicycle": 3,
    "_on_scooter": 4,
    "_moving_in_same_direction": 5,
    "_moving_in_counter_direction": 6,
    "_which_are_moving": 7,
    "_which_are_parked": 8,
    "_which_are_turning": 9,
}


def label_sort_key(label):
    if label in LABEL_TYPE_ORDER:
        return (0, LABEL_TYPE_ORDER[label], label)

    for marker, order in LABEL_POSITION_ORDER.items():
        if marker in label:
            return (1, order, label)

    for marker, order in LABEL_COLOR_ORDER.items():
        if marker in label:
            return (2, order, label)

    for marker, order in LABEL_GENDER_ORDER.items():
        if marker in label:
            return (3, order, label)

    for marker, order in LABEL_ACTION_ORDER.items():
        if marker in label:
            return (4, order, label)

    return (9, 0, label)


def normalize_combo(combo):
    normalized = []
    seen = set()

    for label in combo:
        if label in (None, "None") or label in seen:
            continue
        normalized.append(label)
        seen.add(label)

    return tuple(sorted(normalized, key=label_sort_key))


def add_combo(combo, combinations):
    combo = normalize_combo(combo)
    if not combo:
        return
    if combo not in combinations:
        combinations.append(combo)


def collect_label_combinations():
    combinations = []

    for frame in frame_boxes.values():
        for box in frame:
            add_combo(box["labels"], combinations)

    return combinations


def rebuild_combo_map():
    global label_combinations, combo_display_map
    label_combinations = collect_label_combinations()
    combo_display_map = {}

    for combo in label_combinations:
        display = " | ".join(combo)
        combo_display_map[display] = combo


rebuild_combo_map()


# -------------------------
# Resume
# -------------------------
def find_last_labeled():

    last_frame = 0
    last_box = 0

    for f_idx, img_path in enumerate(image_paths):

        frame_id = int(os.path.splitext(os.path.basename(img_path))[0])
        boxes = frame_boxes.get(frame_id, [])

        for b_idx, box in enumerate(boxes):
            if any(l is not None for l in box["labels"]):
                last_frame = f_idx
                last_box = b_idx + 1

    frame_id = int(os.path.splitext(os.path.basename(image_paths[last_frame]))[0])

    if last_box >= len(frame_boxes.get(frame_id, [])):
        last_frame += 1
        last_box = 0

    return last_frame, last_box


def get_start_position():
    if args.review_first_frame:
        return 0, 0

    if args.start_frame is not None:
        frame_index = max(0, min(args.start_frame - 1, len(image_paths) - 1))
        frame_id = int(os.path.splitext(os.path.basename(image_paths[frame_index]))[0])
        boxes = frame_boxes.get(frame_id, [])
        box_index = max(0, min(args.start_box - 1, max(len(boxes) - 1, 0)))
        return frame_index, box_index

    return find_last_labeled()


current_frame, current_box = get_start_position()


# -------------------------
# GUI
# -------------------------
root = tk.Tk()
root.title("BBox Label Tool - Zoom")
root.geometry("1300x1100")


canvas = tk.Canvas(root)
scrollbar = tk.Scrollbar(root, orient="vertical", command=canvas.yview)

scrollable_frame = tk.Frame(canvas)

scrollable_frame.bind(
    "<Configure>",
    lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
)

canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
canvas.configure(yscrollcommand=scrollbar.set)

canvas.pack(side="left", fill="both", expand=True)
scrollbar.pack(side="right", fill="y")


label_vars = [tk.StringVar(value="None") for _ in range(MAX_LABELS)]


# Info + Progress
info_label = tk.Label(scrollable_frame, text="", font=("Arial", 14))
info_label.pack(pady=5)

progress = ttk.Progressbar(scrollable_frame, orient="horizontal", length=500, mode="determinate")
progress.pack(pady=5)


image_label_boxes = tk.Label(scrollable_frame)
image_label_boxes.pack(pady=5)


zoom_title = tk.Label(scrollable_frame, text="Current Box Zoom", font=("Arial", 14, "bold"))
zoom_title.pack(pady=(10, 2))

image_label_zoom = tk.Label(scrollable_frame)
image_label_zoom.pack(pady=5)


# Dropdowns
label_frame = tk.Frame(scrollable_frame)
label_frame.pack(pady=5)

dropdowns = []

for i in range(MAX_LABELS):
    sub = tk.Frame(label_frame)
    sub.grid(row=i % 5, column=i // 5, padx=20, pady=5)
    tk.Label(sub, text=f"Label {i+1}").pack(anchor="w")

    cb = ttk.Combobox(sub, textvariable=label_vars[i], values=dropdown_labels, width=LABEL_DROPDOWN_WIDTH)
    cb.pack(anchor="w")
    dropdowns.append(cb)


# Combo selector
combo_frame = tk.Frame(scrollable_frame)
combo_frame.pack(pady=5)

combo_var = tk.StringVar()

combo_dropdown = ttk.Combobox(
    combo_frame,
    textvariable=combo_var,
    values=list(combo_display_map.keys()),
    width=100
)
combo_dropdown.pack(side="left", padx=5)


def refresh_combos():
    rebuild_combo_map()
    combo_dropdown["values"] = list(combo_display_map.keys())


def apply_combo():
    combo = combo_var.get()
    if combo not in combo_display_map:
        return

    values = combo_display_map[combo]

    for i in range(MAX_LABELS):
        label_vars[i].set(values[i] if i < len(values) else "None")


tk.Button(combo_frame, text="Apply Combination", command=apply_combo).pack(side="left", padx=5)

refresh_combos()


# Navigation
def get_frame_id():
    return int(os.path.splitext(os.path.basename(image_paths[current_frame]))[0])


def prev_box():
    global current_box
    current_box = max(0, current_box - 1)
    load_frame()


def next_box():
    global current_box

    frame_id = get_frame_id()
    boxes = frame_boxes[frame_id]

    selected = [None if v.get() == "None" else v.get() for v in label_vars]

    boxes[current_box]["labels"] = selected

    save_results()
    refresh_combos()

    current_box += 1

    if current_box >= len(boxes):
        next_frame()
    else:
        load_frame()


control_frame = tk.Frame(scrollable_frame)
control_frame.pack(pady=10)

tk.Button(control_frame, text="Previous Box", command=prev_box, width=15).pack(side="left", padx=5)
tk.Button(control_frame, text="Next Box", command=next_box, width=15).pack(side="left", padx=5)


# Display
image_label_raw = tk.Label(scrollable_frame)
image_label_raw.pack(pady=10)

MAX_WIDTH = 1100
MAX_HEIGHT = 650
ZOOM_MAX_WIDTH = 900
ZOOM_MAX_HEIGHT = 450
ZOOM_PADDING_RATIO = 0.5
ZOOM_MIN_PADDING = 20


def build_zoom_crop(img, box):
    h, w = img.shape[:2]
    x, y, bw, bh = box["bbox"]

    x = max(0, int(x))
    y = max(0, int(y))
    bw = max(1, int(bw))
    bh = max(1, int(bh))

    pad_x = max(ZOOM_MIN_PADDING, int(bw * ZOOM_PADDING_RATIO))
    pad_y = max(ZOOM_MIN_PADDING, int(bh * ZOOM_PADDING_RATIO))

    x1 = max(0, x - pad_x)
    y1 = max(0, y - pad_y)
    x2 = min(w, x + bw + pad_x)
    y2 = min(h, y + bh + pad_y)

    crop = img[y1:y2, x1:x2].copy()
    if crop.size == 0:
        return img

    rect_x1 = max(0, x - x1)
    rect_y1 = max(0, y - y1)
    rect_x2 = min(crop.shape[1] - 1, rect_x1 + bw)
    rect_y2 = min(crop.shape[0] - 1, rect_y1 + bh)

    cv2.rectangle(crop, (rect_x1, rect_y1), (rect_x2, rect_y2), (0, 0, 255), 2)
    cv2.putText(
        crop,
        f"ID {box['id']}",
        (rect_x1, max(18, rect_y1 - 6)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (0, 0, 255),
        2
    )

    crop_h, crop_w = crop.shape[:2]
    zoom_scale = min(ZOOM_MAX_WIDTH / crop_w, ZOOM_MAX_HEIGHT / crop_h)

    zoom_w = max(1, int(crop_w * zoom_scale))
    zoom_h = max(1, int(crop_h * zoom_scale))
    interpolation = cv2.INTER_CUBIC if zoom_scale > 1 else cv2.INTER_AREA
    return cv2.resize(crop, (zoom_w, zoom_h), interpolation=interpolation)


def load_frame():

    global tk_img_boxes, tk_img_raw, tk_img_zoom

    frame_id = get_frame_id()
    img = cv2.imread(image_paths[current_frame])

    boxes = frame_boxes.get(frame_id, [])

    if not boxes:
        next_frame()
        return

    for i in range(MAX_LABELS):
        label_vars[i].set(boxes[current_box]["labels"][i] or "None")

    h, w = img.shape[:2]
    scale = min(MAX_WIDTH / w, MAX_HEIGHT / h, 1.0)

    img_resized = cv2.resize(img, (int(w * scale), int(h * scale)))
    img_boxes = img_resized.copy()

    info_label.config(
        text=f"Frame {current_frame+1}/{len(image_paths)} "
             f"| Box {current_box+1}/{len(boxes)} "
             f"| ID {boxes[current_box]['id']}"
    )

    progress["maximum"] = len(image_paths)
    progress["value"] = current_frame + 1

    for i, box in enumerate(boxes):

        x, y, bw, bh = box["bbox"]

        x = int(x * scale)
        y = int(y * scale)
        bw = int(bw * scale)
        bh = int(bh * scale)

        color = (0, 0, 255) if i == current_box else (0, 255, 0)

        cv2.rectangle(img_boxes, (x, y), (x + bw, y + bh), color, 2)

        cv2.putText(
            img_boxes,
            f"ID {box['id']}",
            (x, y - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            color,
            2
        )

    tk_img_boxes = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(img_boxes, cv2.COLOR_BGR2RGB)))
    image_label_boxes.config(image=tk_img_boxes)

    img_zoom = build_zoom_crop(img, boxes[current_box])
    tk_img_zoom = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(img_zoom, cv2.COLOR_BGR2RGB)))
    image_label_zoom.config(image=tk_img_zoom)

    tk_img_raw = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(img_resized, cv2.COLOR_BGR2RGB)))
    image_label_raw.config(image=tk_img_raw)


def next_frame():
    global current_frame, current_box
    save_results()
    current_frame += 1
    current_box = 0

    if current_frame >= len(image_paths):
        print("Done")
        root.quit()
        return

    load_frame()


def save_results():
    with open(output_file, "w") as f:
        json.dump(frame_boxes, f, indent=2)


print(f"Starting at Frame {current_frame+1}, Box {current_box+1}")

load_frame()
root.mainloop()
