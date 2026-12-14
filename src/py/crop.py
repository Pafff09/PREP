import os, sys
from pathlib import Path

import cv2
import numpy as np
import tkinter as tk
import ttkbootstrap as ttk
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.patches import Rectangle

from src.py.queue_commands import QueueJobs
from src.py.widgets.video_player import VideoPlayer

class ContourCropper:
    def __init__(self, parent, terminal):
        
        self.parent = parent
        self.terminal = terminal

        # Queueing jobs 
        self.contrast_queue = QueueJobs(self.parent, terminal)

        self.input_dir = ""
        self.output_dir = ""
        self.ffmpeg_exe = ""
        self.crop_script = ""
        self.files = []
        self.contour_labels = {}

        self.user_operating_system = sys.platform

        # Drawing and crop parameters
        self.NON_SELECTED_COLOR = (0, 255, 255)
        self.SELECTED_COLOR = (0, 255, 0)
        self.LINE_WIDTH = 3
        self.BUFFER_AREA = 25 

        # Manual-box state
        self.manual_boxes = {}
        self.next_manual_id = -1
        self.drawing_manual_box = False
        self.manual_drag_start = None
        self.manual_preview = None
        self.manual_label = "M"
        self.manual_preview_color = "red"

        # Edge-detection settings
        self.CANNY_THRESHOLD_1 = 10
        self.CANNY_THRESHOLD_2 = 200

        # Instruction text settings
        self.CONTOUR_FONT = cv2.FONT_HERSHEY_SIMPLEX

        # Frame and contour state
        self.index = 0
        self.frame_inx = 0
        self.frame = None
        self.path = None
        self.gray_frame = None
        self.blurred_frame = None
        self.contour_label = "C"
        self.contours = []
        self.selected = set()
        self.selected_coordinates = {}
        self.contour_inputs = {}
        self.contour_textboxes = {}
        self.textbox_axes = {}

        # Adapt grid to fit sliders
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)

        self._build_canva(parent)
        self._build_crop_widgets(parent)

    def _build_canva(self, parent):

        self.preview = ttk.Frame(parent)
        self.preview.grid(row=0, column=0, sticky="nsew")

        self.fig = Figure(figsize=(8, 5))
        self.ax = self.fig.add_subplot(111)
        self.fig.subplots_adjust(left=0.02, right=0.98, top=0.95, bottom=0.05)
        self.ax.set_axis_off()
        self.placeholder = self.ax.text(
            0.5, 0.5, "Load both input and output",
            ha="center", va="center",
            transform=self.ax.transAxes,
        )

        self.canvas = FigureCanvasTkAgg(self.fig, master=self.preview)
        self.canvas.get_tk_widget().pack(side="top", fill="both", expand=True)

        self.player = VideoPlayer(self.preview, on_frame=self._display_video_frame)
        self.player.pack(side="bottom", fill="x", padx=12, pady=(10, 10))

        self.canvas.mpl_connect("button_press_event", self.on_mouse_click)
        self.canvas.mpl_connect("button_press_event", self.on_manual_box_press)
        self.canvas.mpl_connect("motion_notify_event", self.on_manual_box_motion)
        self.canvas.mpl_connect("button_release_event", self.on_manual_box_release)
        self.canvas.mpl_connect("key_press_event", self.on_key_press)

    def _build_crop_widgets(self, parent):

        ### Controls Frame ###
        self.controls_frame = ttk.Frame(parent, padding=(64, 16))
        self.controls_frame.grid(row=0, column=1, sticky="ns")

        ### Sliders ###
        self.slider_frame = ttk.Frame(self.controls_frame, padding=(8, 8, 8, 12))

        ttk.Label(self.slider_frame, text="Canny 1").grid(row=0, column=0, sticky="w")
        self.c1_var = tk.IntVar(value=self.CANNY_THRESHOLD_1)
        self.c1_slider = ttk.Scale(self.slider_frame,
                                    from_=0, to=255, orient="vertical", length=280, command=self.update_sliders)

        ttk.Label(self.slider_frame, text="Canny 2").grid(row=0, column=1, sticky="w")
        self.c2_var = tk.IntVar(value=self.CANNY_THRESHOLD_2)
        self.c2_slider = ttk.Scale(self.slider_frame,
                                    from_=0, to=255, orient="vertical", length=280, command=self.update_sliders)

        self.c1_slider.set(self.CANNY_THRESHOLD_1)
        self.c1_slider.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        
        self.c2_slider.set(self.CANNY_THRESHOLD_2)
        self.c2_slider.grid(row=1, column=1, sticky="ew", pady=(0, 12))

        ### Separator line ###
        ttk.Separator(self.slider_frame).grid(row=2, column=0, columnspan=2, sticky="ew", pady=6)

        ### Textboxes Frame ###
        self.textboxes_frame = ttk.Frame(self.controls_frame)

        ### Buffer ###
        self.buffer_frame = ttk.Frame(self.controls_frame, padding=(8, 8, 8, 12))

        ttk.Label(self.buffer_frame, text="Crop buffer (pixels)").grid(row=0, column=0, sticky="w")

        self.buffer_value_label = ttk.Label(self.buffer_frame, text=str(self.BUFFER_AREA), width=3, anchor="e")
        self.buffer_value_label.grid(row=0, column=1, sticky="e")

        self.buffer_slider = ttk.Scale(self.buffer_frame,
                                        from_=0, to=100, orient="horizontal", command=self.update_buffer,)
        self.buffer_slider.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        self.buffer_slider.set(self.BUFFER_AREA)
        self.buffer_frame.columnconfigure(0, weight=1)

        ### PACK/config CONTROL FRAMES ###
        self.slider_frame.grid(row=0, column=0, sticky="ew")
        self.buffer_frame.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        self.textboxes_frame.grid(row=2, column=0, sticky="new", pady=(12, 0))
        self.controls_frame.columnconfigure(0, weight=1)

    def load_folder(self, input_dir, output_dir, ffmpeg_exe):
        self.input_dir = input_dir
        self.output_dir = output_dir
        self.ffmpeg_exe = ffmpeg_exe

        if self.user_operating_system in ("linux", "linux2", "darwin"):
            self.crop_script = os.path.join("src", "sh", "crop.sh")
        elif self.user_operating_system == "win32":
            self.crop_script = os.path.join("src", "ps1", "crop.ps1")
        else:
            raise RuntimeError(f"Unsupported operating system: {self.user_operating_system}")

        self.files = sorted(
            (
                path.name
                for path in Path(input_dir).iterdir()
                if path.is_file()
            ),
            key=str.casefold,
        )

        if not self.files:
            raise ValueError(f"No files found in {input_dir!r}")

        self.index = 0
        self.frame_inx = 0
        self.show_frame(self.index)

    def _display_video_frame(self, frame, frame_index):

        self.frame = frame
        self.frame_inx = frame_index

        self.gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        self.blurred_frame = cv2.medianBlur(self.gray_frame, 5)
        self.contours = self.find_contours()

        self.redraw()

    def start_manual_box(self):
        self.drawing_manual_box = True
        self.manual_drag_start = None
        self.canvas.draw_idle()

    def add_manual_box(self, x0, y0, x1, y1):
        height, width = self.frame.shape[:2]

        left = max(0, min(width - 1, int(min(x0, x1))))
        top = max(0, min(height - 1, int(min(y0, y1))))
        right = max(0, min(width, int(max(x0, x1))))
        bottom = max(0, min(height, int(max(y0, y1))))

        if right <= left or bottom <= top:
            return

        manual_id = self.next_manual_id
        self.next_manual_id -= 1

        self.manual_boxes[manual_id] = (left, top, right, bottom)
        self.selected.add(manual_id)
        self.contour_inputs[manual_id] = ""

        self.add_name_entry(manual_id, f"{self.manual_label} {-manual_id}")
        self.redraw()

    def on_manual_box_press(self, event):
        if not self.drawing_manual_box or event.inaxes != self.ax:
            return
        if event.xdata is None or event.ydata is None or event.button != 1:
            return

        self.manual_drag_start = (event.xdata, event.ydata)
        self.manual_preview = Rectangle(
            self.manual_drag_start,
            0,
            0,
            fill=False,
            edgecolor=self.manual_preview_color,
            linewidth=2,
        )
        self.ax.add_patch(self.manual_preview)
        self.canvas.draw_idle()

    def on_manual_box_motion(self, event):
        if self.manual_drag_start is None or self.manual_preview is None:
            return
        if event.inaxes != self.ax or event.xdata is None or event.ydata is None:
            return

        x0, y0 = self.manual_drag_start
        self.manual_preview.set_xy((min(x0, event.xdata), min(y0, event.ydata)))
        self.manual_preview.set_width(abs(event.xdata - x0))
        self.manual_preview.set_height(abs(event.ydata - y0))
        self.canvas.draw_idle()

    def on_manual_box_release(self, event):
        if self.manual_drag_start is None:
            return

        start = self.manual_drag_start
        self.manual_drag_start = None

        if self.manual_preview is not None:
            self.manual_preview.remove()
            self.manual_preview = None

        if (event.inaxes == self.ax and event.xdata is not None and event.ydata is not None):
            self.add_manual_box(*start, event.xdata, event.ydata)
        else:
            self.redraw()

    ### Contours ###
    def find_contours(self):
        edges = cv2.Canny(
            self.blurred_frame,
            self.CANNY_THRESHOLD_1,
            self.CANNY_THRESHOLD_2,
            L2gradient=True,
        )
        contours, _ = cv2.findContours(
            edges,
            cv2.RETR_LIST,
            cv2.CHAIN_APPROX_SIMPLE,
        )
        return contours

    def add_name_entry(self, item_id, label_text):
        if item_id in self.contour_textboxes:
            return

        row = len(self.contour_textboxes)
        label = ttk.Label(self.textboxes_frame, text=label_text)
        label.grid(row=row, column=0, sticky="w", padx=(0, 6), pady=2)

        entry = ttk.Entry(self.textboxes_frame, width=18)
        entry.grid(row=row, column=1, sticky="ew", pady=2)
        entry.bind(
            "<KeyRelease>",
            lambda event, key=item_id: self.save_contour_text(key, event.widget.get()),
        )

        self.contour_labels[item_id] = label
        self.contour_textboxes[item_id] = entry
        self.textboxes_frame.columnconfigure(1, weight=1)

    def add_contour_textbox(self, contour_index):
        self.contour_inputs[contour_index] = ""
        self.add_name_entry(contour_index, f"{self.contour_label} {contour_index}")

    def save_contour_text(self, contour_index, text):
        self.contour_inputs[contour_index] = text

    def remove_contour_textbox(self, contour_index):
        entry = self.contour_textboxes.pop(contour_index, None)
        if entry is not None:
            entry.destroy()

        label = self.contour_labels.pop(contour_index, None)
        if label is not None:
            label.destroy()

        self.contour_inputs.pop(contour_index, None)
        self.layout_textboxes()

    def layout_textboxes(self):
        for row, item_id in enumerate(self.contour_textboxes):
            self.contour_labels[item_id].grid(row=row, column=0, sticky="w",
                                            padx=(0, 6), pady=2)
            self.contour_textboxes[item_id].grid(row=row, column=1, sticky="ew",
                                                pady=2)

    ### Buffer ###
    def update_buffer(self, value):

        self.BUFFER_AREA = int(float(value))
        self.buffer_value_label.configure(text=str(self.BUFFER_AREA))

        if self.frame is not None:
            self.redraw()

    ### General ###

    def show_frame(self, index):
        self.index = index
        self.path = os.path.join(self.input_dir, self.files[index])

        # Clear state for the new file before load() triggers the frame callback.
        for contour_index in list(self.contour_textboxes):
            self.remove_contour_textbox(contour_index)

        self.selected.clear()
        self.selected_coordinates.clear()
        self.manual_boxes.clear()
        self.contour_inputs.clear()
        self.drawing_manual_box = False
        self.manual_drag_start = None

        if self.manual_preview is not None:
            self.manual_preview.remove()
            self.manual_preview = None

        self.frame_inx = 0
        self.player.load(self.path)

    def get_crop_coordinates(self):
        height, width = self.frame.shape[:2]
        coordinates = {}

        for contour_index in self.selected:
            if contour_index in self.manual_boxes:
                continue

            x, y, box_width, box_height = cv2.boundingRect(
                self.contours[contour_index]
            )

            left = self.BUFFER_AREA // 2
            right = self.BUFFER_AREA - left
            top = self.BUFFER_AREA // 2
            bottom = self.BUFFER_AREA - top

            x0 = max(0, x - left)
            y0 = max(0, y - top)
            x1 = min(width, x + box_width + right)
            y1 = min(height, y + box_height + bottom)

            coordinates[contour_index] = (x0, y0, (x1 - x0), (y1 - y0))

        for manual_id in self.selected:
            if manual_id not in self.manual_boxes:
                continue

            x0, y0, x1, y1 = self.manual_boxes[manual_id]
            half_buffer = self.BUFFER_AREA // 2

            left = max(0, x0 - half_buffer)
            top = max(0, y0 - half_buffer)
            right = min(width, x1 + half_buffer)
            bottom = min(height, y1 + half_buffer)

            coordinates[manual_id] = (left, top, (right - left), (bottom - top))

        return coordinates

    def redraw(self):
        if self.frame is None:
            return

        display_frame = self.frame.copy()
        self.selected_coordinates = self.get_crop_coordinates()

        for contour_index, contour in enumerate(self.contours):
            color = (
                self.SELECTED_COLOR
                if contour_index in self.selected
                else self.NON_SELECTED_COLOR
            )
            cv2.drawContours(
                display_frame,
                [contour],
                -1,
                color,
                self.LINE_WIDTH,
            )

            if contour_index in self.selected:
                x, y, width, height = cv2.boundingRect(contour)
                x0 = max(0, x - self.BUFFER_AREA // 2)
                y0 = max(0, y - self.BUFFER_AREA // 2)
                x1 = min(
                    self.frame.shape[1],
                    x + width + self.BUFFER_AREA // 2,
                )
                y1 = min(
                    self.frame.shape[0],
                    y + height + self.BUFFER_AREA // 2,
                )

                cv2.rectangle(
                    display_frame,
                    (x0, y0),
                    (x1, y1),
                    self.SELECTED_COLOR,
                    2,
                )
                cv2.putText(
                    display_frame,
                    f"C {contour_index}",
                    (int(x0 + width / 2), int(y0 + height / 2)),
                    self.CONTOUR_FONT,
                    1,
                    self.SELECTED_COLOR,
                    self.LINE_WIDTH,
                )

        for manual_id, (x0, y0, x1, y1) in self.manual_boxes.items():
            cv2.rectangle(
                display_frame,
                (x0, y0),
                (x1, y1),
                self.SELECTED_COLOR,
                2,
            )
            cv2.putText(
                display_frame,
                f"{self.manual_label} {-manual_id}",
                (x0 + (x1 - x0) // 2, y0 + (y1 - y0) // 2),
                self.CONTOUR_FONT,
                1,
                self.SELECTED_COLOR,
                self.LINE_WIDTH,
            )

        self.ax.clear()
        self.ax.imshow(cv2.cvtColor(display_frame, cv2.COLOR_BGR2RGB))

        if self.drawing_manual_box:
            self.ax.set_title("Manual mode: drag to create a bounding box")

        self.ax.set_axis_off()
        self.canvas.draw_idle()

    def nearest_contour(self, x, y, candidates=None):
        if candidates is None:
            candidates = range(len(self.contours))

        candidates = [
            contour_id for contour_id in candidates
            if 0 <= contour_id < len(self.contours)
        ]
        if not candidates:
            return None

        point = np.array([x, y])
        distances = {
            contour_id: np.min(
                np.sum((self.contours[contour_id][:, 0, :] - point) ** 2, axis=1)
            )
            for contour_id in candidates
        }
        return min(distances, key=distances.get)

    def on_mouse_click(self, event):
        if self.drawing_manual_box and event.button == 1:
            return
        if event.inaxes != self.ax or event.xdata is None or event.ydata is None:
            return
        if event.button not in (1, 3):
            return

        px, py = event.xdata, event.ydata

        for manual_id, (x0, y0, x1, y1) in list(self.manual_boxes.items()):
            if x0 <= px <= x1 and y0 <= py <= y1:
                if event.button == 1:
                    self.selected.add(manual_id)
                else:
                    self.selected.discard(manual_id)
                    self.manual_boxes.pop(manual_id)
                    self.remove_contour_textbox(manual_id)
                self.redraw()
                return

        if event.button == 3:
            candidates = (
                item_id for item_id in self.selected
                if item_id not in self.manual_boxes
            )
        else:
            candidates = range(len(self.contours))

        contour_id = self.nearest_contour(px, py, candidates)
        
        if contour_id is None:
            return

        if event.button == 1 and contour_id not in self.selected:
            self.selected.add(contour_id)
            self.add_contour_textbox(contour_id)
        elif event.button == 3 and contour_id in self.selected:
            self.selected.remove(contour_id)
            self.remove_contour_textbox(contour_id)

        self.redraw()

    def update_sliders(self, _value=None):

        self.CANNY_THRESHOLD_1 = int(float(self.c1_slider.get()))
        self.CANNY_THRESHOLD_2 = int(float(self.c2_slider.get()))

        if self.blurred_frame is None:
            return

        self.contours = self.find_contours()

        for item_id in list(self.contour_textboxes):
            if item_id not in self.manual_boxes:
                self.remove_contour_textbox(item_id)

        self.selected = {
            item_id for item_id in self.selected
            if item_id in self.manual_boxes
        }

        self.redraw()

    def crop_current_frame(self):
        if not self.selected:
            return

        if self.user_operating_system in ("linux", "linux2", "darwin"):
            command = ["sh", self.crop_script, self.ffmpeg_exe, self.path, self.output_dir]
        elif self.user_operating_system == "win32":
            command = [
                "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                "-File", self.crop_script, self.ffmpeg_exe, self.path, self.output_dir,
            ]
        else:
            raise RuntimeError(f"Unsupported operating system: {self.user_operating_system}")

        for item_id in sorted(self.selected):
            coords = self.selected_coordinates.get(item_id)
            filename = self.contour_inputs.get(item_id, "").strip()

            if coords is None:
                continue
            if not filename:
                self.terminal.insert("end", f"Skipping item {item_id}: enter a filename first.\n")
                continue

            individual_command = command + [
                filename,
                str(coords[0]), str(coords[1]), str(coords[2]), str(coords[3]),
            ]
            self.contrast_queue.add(individual_command, label=filename)

    def on_key_press(self, event):

        if event.key == "right":
            self.frame_inx += 1
            self.show_frame(self.index)
            return

        if event.key == "left":
            if self.frame_inx > 0:
                self.frame_inx -= 1
                self.show_frame(self.index)
            return

        if event.key and event.key.lower() == "b":
            self.drawing_manual_box = not self.drawing_manual_box
            self.manual_drag_start = None

            if self.manual_preview is not None:
                self.manual_preview.remove()
                self.manual_preview = None

            self.redraw()
            return

        if event.key != "enter":
            return

        self.crop_current_frame()

        if self.index < len(self.files) - 1:
            self.index += 1
            self.frame_inx = 0
            self.show_frame(self.index)

        else:
            self.frame = None
            self.ax.clear()
            self.ax.text(0.5, 0.5, f"No more files in {self.input_dir}\n Wait for the queued files to be processed", ha="center", va="center", transform=self.ax.transAxes)
            self.ax.set_axis_off()
            self.canvas.draw_idle()