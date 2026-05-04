import os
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
sequence_name = "tressider-2019-03-16_0"

gt_file = f"{sequence_name}.json"

# 🔧 Make sure this path is correct
image_dir = f"{sequence_name}"

output_dir = "bbox_labels"
os.makedirs(output_dir, exist_ok=True)

output_file = f"{output_dir}/bbox_labels_{sequence_name}.json"
labels_file = "labels.txt"

MAX_LABELS = 10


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
label_combinations = set()
combo_display_map = {}


def add_combo(combo):
    combo = frozenset(l for l in combo if l is not None)
    if not combo:
        return
    label_combinations.add(combo)


def rebuild_combo_map():
    global combo_display_map
    combo_display_map = {}

    for combo in label_combinations:
        sorted_combo = tuple(sorted(combo))
        display = " | ".join(sorted_combo)
        combo_display_map[display] = sorted_combo


def collect_label_combinations():
    for frame in frame_boxes.values():
        for box in frame:
            add_combo(box["labels"])
    rebuild_combo_map()


collect_label_combinations()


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


current_frame, current_box = find_last_labeled()


# -------------------------
# GUI
# -------------------------
root = tk.Tk()
root.title("BBox Label Tool")
root.geometry("1200x1000")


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


# Dropdowns
label_frame = tk.Frame(scrollable_frame)
label_frame.pack(pady=5)

dropdowns = []

for i in range(MAX_LABELS):
    sub = tk.Frame(label_frame)
    sub.grid(row=i % 5, column=i // 5, padx=20, pady=5)
    tk.Label(sub, text=f"Label {i+1}").pack(anchor="w")

    cb = ttk.Combobox(sub, textvariable=label_vars[i], values=dropdown_labels, width=20)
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
    combo_dropdown["values"] = sorted(combo_display_map.keys())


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

    add_combo(selected)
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


def load_frame():

    global tk_img_boxes, tk_img_raw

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


print(f"Resuming at Frame {current_frame+1}, Box {current_box+1}")

load_frame()
root.mainloop()
