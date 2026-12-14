import json
import os
import sys
from pathlib import Path

import cv2
import tkinter as tk
import ttkbootstrap as ttk
from matplotlib.widgets import RectangleSelector

from src.py.queue_commands import QueueJobs
from src.py.widgets.color_wheel import ColorWheel

class AddMask:
    def __init__(self, app, terminal):

        self.app = app
        self.terminal = terminal

        self.player = app.player
        self.ax = app.ax
        self.canvas = app.figure_canvas

        self.input_dir = ""
        self.output_dir = ""
        self.ffmpeg_exe = ""
        self.files = []
        self.index = 0
        self.frame_inx = 0
        self.frame = None
        self.path = None

        self.user_operating_system = sys.platform

        if self.user_operating_system in ("linux", "linux2", "darwin"):
            self.mask_script = os.path.join("src", "sh", "mask.sh")
        elif self.user_operating_system == "win32":
            self.mask_script = os.path.join("src", "ps1", "mask.ps1")
        else:
            raise OSError(
                f"Unsupported operating system: {self.user_operating_system}"
            )

        self.mask_queue = QueueJobs(self.app, self.terminal)

        # Controls belong to the tool-specific panel, not the shared preview.
        self.controls_frame = ttk.Frame(self.app.tool_frame, padding=8)
        self.controls_frame.pack(fill="both", expand=True)

        self.list_masks = {}
        self.default_color_mask = "#7a7a7a"
        self.active_mask_id = None

        self._build_mask_frame()

        self.color_frame = ttk.Labelframe(
            self.controls_frame, text="Mask color", padding=8
        )
        self.color_frame.pack(fill="x", pady=(0, 10))
        self.color_wheel = ColorWheel(
            self.color_frame, on_color_change=self.update_selector_color
        )

        # Set up the shared axes for this tool.
        self.ax.clear()
        self.ax.set_axis_off()
        self.placeholder = self.ax.text(
            0.5,
            0.5,
            "Load both input and output",
            ha="center",
            va="center",
            transform=self.ax.transAxes,
        )
        self.image_artist = self.ax.imshow([[0]], cmap="gray", vmin=0, vmax=255)
        self.image_artist.set_visible(False)
        self.canvas.draw_idle()

        self._key_cid = self.canvas.mpl_connect(
            "key_press_event", self.on_key_press
        )
        self._click_cid = self.canvas.mpl_connect(
            "button_press_event", self._on_canvas_click
        )

        self._add_mask()

    def _build_mask_frame(self):
        self.masks_frame = ttk.Labelframe(self.controls_frame, text="Masks", padding=8)
        self.masks_frame.pack(fill="x", pady=(0, 10))

        self.mask_list = tk.Listbox(self.masks_frame, height=6, exportselection=False)
        self.mask_list.pack(fill="x")
        self.mask_list.bind("<<ListboxSelect>>", self._on_mask_list_select)

        buttons = ttk.Frame(self.masks_frame)
        buttons.pack(fill="x", pady=(6, 0))

        ttk.Button(buttons, text="Add", command=self._add_mask
                   ).pack(side="left", fill="x", expand=True, padx=(0, 4))

        ttk.Button(buttons, text="Delete", command=self._delete_selected_mask
                   ).pack(side="left", fill="x", expand=True, padx=(4, 0))

    def load_folder(self, input_dir, output_dir, ffmpeg_exe):

        self.input_dir = input_dir
        self.output_dir = output_dir
        self.ffmpeg_exe = ffmpeg_exe

        try:
            self.files = sorted(
                (
                    path.name
                    for path in Path(input_dir).iterdir()
                    if path.is_file()
                ),
                key=str.casefold,
            )
        except OSError as exc:
            self._show_message(f"Could not read input folder:\n{exc}")
            return

        self.index = 0
        self.frame_inx = 0

        if not self.files:
            self._show_message("No files found")
            return

        self.show_frame(self.index)

    def _display_video_frame(self, frame, frame_index):
        self.frame = frame
        self.frame_inx = frame_index
        self.redraw()

    def show_frame(self, index):

        if not 0 <= index < len(self.files):
            return

        self.index = index
        self.path = os.path.join(self.input_dir, self.files[index])
        self.player.load(self.path)

        if self.frame_inx:
            self.player.seek(self.frame_inx)

    def redraw(self):
        if self.frame is None or not self.files:
            return

        self.placeholder.set_visible(False)
        display_frame = cv2.cvtColor(self.frame, cv2.COLOR_BGR2RGB)
        height, width = display_frame.shape[:2]

        self.image_artist.set_data(display_frame)
        self.image_artist.set_extent((0, width, height, 0))
        self.image_artist.set_visible(True)

        self.ax.set_xlim(0, width)
        self.ax.set_ylim(height, 0)
        self.ax.set_title(f"{self.files[self.index]} — frame {self.frame_inx}")
        self.canvas.draw_idle()

    def _show_message(self, message):
        self.frame = None
        self.ax.clear()
        self.ax.text(
            0.5,
            0.5,
            message,
            ha="center",
            va="center",
            transform=self.ax.transAxes,
        )
        self.ax.set_axis_off()
        self.canvas.draw_idle()

    def mask_current_video(self):

        if not self.files or not self.path:
            return

        filename = os.path.splitext(self.files[self.index])[0]
        masks = []

        for mask in self.list_masks.values():
            values = mask["values"]
            if values["width"] <= 0 or values["height"] <= 0:
                continue

            masks.append({"x": values["x"], "y": values["y"],
                          "width": values["width"], "height": values["height"],
                          "color": "0x" + mask["color"].lstrip("#").upper()})

        if not masks:
            return

        masks_json = json.dumps(masks)

        if self.user_operating_system == "win32":
            command = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                       "-File", self.mask_script, "-Ffmpeg", self.ffmpeg_exe,
                       "-In", self.path, "-OutputDir", self.output_dir,
                       "-Name", filename, "-MasksJson", masks_json]
            print(command)
        else:
            command = ["bash", self.mask_script, self.ffmpeg_exe,
                       self.path, self.output_dir, filename, masks_json]

        self.mask_queue.add(command, label=filename)

    def _add_mask(self):
        mask_id = max(self.list_masks, default=-1) + 1

        if self.active_mask_id in self.list_masks:
            self.list_masks[self.active_mask_id]["selector"].set_active(False)

        if hasattr(self, "color_wheel"):
            r, g, b = self.color_wheel.color_rgb
            initial_color = f"#{r:02x}{g:02x}{b:02x}"
        else:
            initial_color = self.default_color_mask

        selector = RectangleSelector(
            self.ax,
            lambda start, end, mid=mask_id: self.on_select(start, end, mid),
            useblit=True, button=[1], minspanx=2, minspany=2, spancoords="pixels",
            interactive=True,
            props={
                "facecolor": initial_color,
                "edgecolor": initial_color,
                "alpha": 0.25,
                "fill": True})

        self.list_masks[mask_id] = {
            "selector": selector,
            "values": {"x": 0, "y": 0, "width": 0, "height": 0},
            "color": initial_color}

        self.active_mask_id = mask_id
        self._refresh_mask_list(select_id=mask_id)

    def _refresh_mask_list(self, select_id=None):
        self.mask_list.delete(0, tk.END)

        for mask_id, mask in self.list_masks.items():
            values = mask["values"]
            self.mask_list.insert(
                tk.END,
                f"Mask {mask_id + 1}: "
                f"x={values['x']}, y={values['y']}, "
                f"w={values['width']}, h={values['height']}",
            )

        if select_id in self.list_masks:
            index = list(self.list_masks).index(select_id)
            self.mask_list.selection_set(index)
            self.mask_list.activate(index)

    def _on_mask_list_select(self, event=None):
        selected = self.mask_list.curselection()
        if not selected:
            return

        mask_id = list(self.list_masks)[selected[0]]

        if self.active_mask_id in self.list_masks:
            self.list_masks[self.active_mask_id]["selector"].set_active(False)

        self.active_mask_id = mask_id
        self.list_masks[mask_id]["selector"].set_active(True)
        self.canvas.draw_idle()

    def _delete_selected_mask(self):
        selected = self.mask_list.curselection()
        if not selected:
            return

        mask_id = list(self.list_masks)[selected[0]]
        selector = self.list_masks[mask_id]["selector"]
        selector.set_active(False)
        selector.disconnect_events()

        for artist in selector.artists:
            artist.set_visible(False)

        del self.list_masks[mask_id]

        self.active_mask_id = next(iter(self.list_masks), None)
        if self.active_mask_id is not None:
            self.list_masks[self.active_mask_id]["selector"].set_active(True)

        self._refresh_mask_list(select_id=self.active_mask_id)
        self.canvas.draw_idle()

    def update_selector_color(self, rgb):
        if self.active_mask_id not in self.list_masks:
            return

        color = f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"
        mask = self.list_masks[self.active_mask_id]
        mask["color"] = color
        mask["selector"].set_props(facecolor=color, edgecolor=color)
        self.canvas.draw_idle()

    def on_select(self, start, end, mask_id):
        if start.xdata is None or start.ydata is None:
            return
        if end.xdata is None or end.ydata is None:
            return
        if mask_id not in self.list_masks:
            return

        self.list_masks[mask_id]["values"] = {
            "x": int(min(start.xdata, end.xdata)),
            "y": int(min(start.ydata, end.ydata)),
            "width": int(abs(end.xdata - start.xdata)),
            "height": int(abs(end.ydata - start.ydata)),
        }
        self._refresh_mask_list(select_id=mask_id)

    def on_key_press(self, event):
        if event.key == "right":
            self.frame_inx += 1
            self.show_frame(self.index)

        elif event.key == "left":
            if self.frame_inx > 0:
                self.frame_inx -= 1
                self.show_frame(self.index)

        elif event.key == "enter":
            if not (self.input_dir and self.output_dir and self.ffmpeg_exe and self.files):
                return

            self.mask_current_video()

            if self.index < len(self.files) - 1:
                self.frame_inx = 0
                self.show_frame(self.index + 1)
            else:
                self._show_message(
                    f"No more files in {self.input_dir}\n"
                    "Wait for the queued files to be processed"
                )

    def _on_canvas_click(self, event):
        if event.button != 3 or self.active_mask_id not in self.list_masks:
            return

        mask = self.list_masks[self.active_mask_id]
        mask["selector"].extents = (0, 0, 0, 0)
        mask["values"] = {"x": 0, "y": 0, "width": 0, "height": 0}
        self._refresh_mask_list(select_id=self.active_mask_id)
        self.canvas.draw_idle()
