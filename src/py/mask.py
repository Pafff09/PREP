import os, sys, json
from pathlib import Path

import cv2
import tkinter as tk
import ttkbootstrap as ttk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.widgets import RectangleSelector

from src.py.queue_commands import QueueJobs
from src.py.widgets.color_wheel import ColorWheel
from src.py.widgets.video_player import VideoPlayer

class AddMask:
    def __init__(self, parent, terminal):

        self.parent = parent
        self.terminal = terminal

        # Adapt grid for CANVA and CONTROLS
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)

        # Create the controls frame on the left of canvas
        self.controls_frame = ttk.Frame(parent, padding=(64, 16))
        self.controls_frame.grid(row=0, column=1, sticky="ns")

        ### Mask Frame ###
        self._build_mask_frame()
        self._build_canva(parent)

        ### Color Wheel ###
        self.color_frame = ttk.Labelframe(self.controls_frame, text="Mask color", padding=8)
        self.color_frame.grid(row=0, column=0, sticky="ew")
        self.color_wheel = ColorWheel(self.color_frame, on_color_change=self.update_selector_color)

        # Queueing jobs 
        self.mask_queue = QueueJobs(self.parent, terminal)

        self.input_dir = ""
        self.output_dir = ""
        self.ffmpeg_exe = ""
        self.files = []
        self.index = 0
        self.frame_inx = 0
        self.frame = None
        self.path = None

        # Get OS
        self.user_operating_system = sys.platform

        if self.user_operating_system in ("linux", "linux2", "darwin"):
            self.mask_script = os.path.join("src", "sh", "mask.sh")
        elif self.user_operating_system == "win32":
            self.mask_script = os.path.join("src", "ps1", "mask.ps1")
        else:
            raise OSError(f"Unsupported operating system: {self.user_operating_system}")

        # Add masks // Initialise with 1 mask
        self.list_masks = {}
        self.default_color_mask = "#7a7a7a"
        self.active_mask_id = None
        self._add_mask()

    ''' Controls methods '''
    def _build_mask_frame(self):

        self.masks_frame = ttk.Labelframe(self.controls_frame, text="Masks", padding=8)
        self.masks_frame.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.mask_list = tk.Listbox(self.masks_frame, height=6, exportselection=False)
        self.mask_list.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.mask_list.bind("<<ListboxSelect>>", self._on_mask_list_select)

        ttk.Button(self.masks_frame, text="Add", command=self._add_mask
                    ).grid(row=2, column=0, sticky="ew", padx=(0, 4), pady=(6, 0))

        ttk.Button(self.masks_frame, text="Delete", command=self._delete_selected_mask
                    ).grid(row=2, column=1, sticky="ew", padx=(4, 0), pady=(6, 0))

    def _build_canva(self, parent):

        self.preview = ttk.Frame(parent)
        self.preview.grid(row=0, column=0, sticky="nsew")

        ### Create and set-up the figure ###
        self.fig = Figure(figsize=(7, 5))
        self.ax = self.fig.add_subplot(111)
        self.placeholder = self.ax.text(
            0.5, 0.5, "Load both input and output",
            ha="center", va="center",
            transform=self.ax.transAxes,
        )
        self.ax.set_axis_off()

        self.image_artist = self.ax.imshow([[0]], cmap="gray", vmin=0, vmax=255)
        self.image_artist.set_visible(False)

        # Add canvas
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.preview)
        self.canvas.get_tk_widget().pack(side="top", fill="both", expand=True)

        # Handle key presses & clicks
        self.canvas.mpl_connect("key_press_event", self.on_key_press)
        self.canvas.mpl_connect("button_press_event", self._on_canvas_click)

        self.player = VideoPlayer(self.preview, on_frame=self._display_video_frame)
        self.player.pack(side="bottom", fill="x", padx=12, pady=(10, 10))

    def load_folder(self, input_dir, output_dir, ffmpeg_exe):

        # Paths
        self.input_dir = input_dir
        self.output_dir = output_dir
        self.ffmpeg_exe = ffmpeg_exe

        # Get files
        self.files = sorted(
            (path.name for path in Path(input_dir).iterdir() if path.is_file()),
            key=str.casefold,
        )

        # Video and frame index
        self.index = 0
        self.frame_inx = 0

        if not self.files:
            self.ax.clear()
            self.ax.text(0.5, 0.5, "No files found", ha="center", va="center", transform=self.ax.transAxes)
            self.ax.set_axis_off()
            self.canvas.draw_idle()
            return

        return self.show_frame(self.index)

    def _display_video_frame(self, frame, frame_index):
        self.frame = frame
        self.frame_inx = frame_index
        self.redraw()

    ''' Canva methods '''

    def show_frame(self, index):

        self.index = index
        self.path = os.path.join(self.input_dir, self.files[index])

        self.player.load(self.path)
        if self.frame_inx:
            self.player.seek(self.frame_inx)

    def redraw(self):
        if self.frame is None:
            return

        self.placeholder.set_visible(False)

        display_frame = cv2.cvtColor(self.frame, cv2.COLOR_BGR2RGB)
        self.image_artist.set_data(display_frame)
        self.image_artist.set_visible(True)
        self.ax.set_title(f"{self.files[self.index]} — frame {self.frame_inx}")
        self.canvas.draw_idle()
        
    ''' Mask current video based on masks and color '''

    def mask_current_video(self):
        filename = os.path.splitext(self.files[self.index])[0]

        masks = []
        for mask in self.list_masks.values():
            values = mask["values"]
            if values["width"] <= 0 or values["height"] <= 0:
                continue

            hex_color = mask["color"] 
            ffmpeg_color = "0x" + hex_color.lstrip("#").upper()

            masks.append({
                "x": values["x"],
                "y": values["y"],
                "width": values["width"],
                "height": values["height"],
                "color": ffmpeg_color,
            })

        if not masks:
            return

        masks_json = json.dumps(masks)

        if self.user_operating_system == "win32":

            command = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                       "-File", self.mask_script, "-Ffmpeg", self.ffmpeg_exe, "-In", self.path,
                       "-OutputDir", self.output_dir, "-Name", filename, "-MasksJson", masks_json]
        else:
        
            command = ["bash", self.mask_script, self.ffmpeg_exe, self.path, 
                       self.output_dir, filename, masks_json]

        self.mask_queue.add(command, label=filename)

    ''' Add mask - multi-mask supported '''

    def _add_mask(self):

        mask_id = max(self.list_masks, default=-1) + 1

        if self.active_mask_id is not None:
            self.list_masks[self.active_mask_id]["selector"].set_active(False)

        if hasattr(self, "color_wheel"):
            r, g, b = self.color_wheel.color_rgb
            initial_color = f"#{r:02x}{g:02x}{b:02x}"
        else:
            initial_color = self.default_color_mask

        selector = RectangleSelector(
            self.ax,
            lambda start, end, mid=mask_id: self.on_select(start, end, mid),
            useblit=True,
            button=[1],
            minspanx=2,
            minspany=2,
            spancoords="pixels",
            interactive=True,
            props={
                "facecolor": initial_color,
                "edgecolor": initial_color,
                "alpha": 0.25,
                "fill": True,
            },
        )

        self.list_masks[mask_id] = {
            "selector": selector,
            "values": {"x": 0, "y": 0, "width": 0, "height": 0},
            "color": initial_color,
        }

        self.active_mask_id = mask_id
        self._refresh_mask_list(select_id=mask_id)

    def _refresh_mask_list(self, select_id=None):
        self.mask_list.delete(0, tk.END)

        for mask_id in self.list_masks:
            values = self.list_masks[mask_id]["values"]
            label = (
                f"Mask {mask_id + 1}: "
                f"x={values['x']}, y={values['y']}, "
                f"w={values['width']}, h={values['height']}"
            )
            self.mask_list.insert(tk.END, label)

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

        # Remove the selector's rectangle and handles from the axes
        for artist in selector.artists:
            artist.set_visible(False)

        del self.list_masks[mask_id]

        if self.active_mask_id == mask_id:
            self.active_mask_id = None

        next_id = next(iter(self.list_masks), None)
        if next_id is not None:
            self.active_mask_id = next_id
            self.list_masks[next_id]["selector"].set_active(True)

        self._refresh_mask_list(select_id=next_id)
        self.canvas.draw_idle()

    ''' Color the mask - Methods '''

    def update_selector_color(self, rgb):
        if self.active_mask_id is None:
            return

        color = f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"
        mask = self.list_masks[self.active_mask_id]

        # Store the color for this mask and update its rectangle.
        mask["color"] = color
        mask["selector"].set_props(
            facecolor=color,
            edgecolor=color,
        )

        self.canvas.draw_idle()
    
    ''' Handle events in the PLT methods '''

    def on_select(self, start, end, mask_id):

        if start.xdata is None or start.ydata is None:
            return
        if end.xdata is None or end.ydata is None:
            return

        self._refresh_mask_list(select_id=mask_id)

        self.list_masks[mask_id]["values"]["x"] = int(min(start.xdata, end.xdata))
        self.list_masks[mask_id]["values"]["y"] = int(min(start.ydata, end.ydata))
        self.list_masks[mask_id]["values"]["width"] = int(abs(end.xdata - start.xdata))
        self.list_masks[mask_id]["values"]["height"] = int(abs(end.ydata - start.ydata))

    def on_key_press(self, event):

        if event.key == "right":
            self.frame_inx += 1
            self.show_frame(self.index)
            
        elif event.key == "left":
            if self.frame_inx > 0:
                self.frame_inx -= 1
                self.show_frame(self.index)

        elif event.key == "enter":

            # If input, output or ffmpeg are missing - do not run 
            if not self.input_dir or not self.output_dir or not self.ffmpeg_exe:
                return

            # Else, run script
            self.mask_current_video()

            # Then move to next file, if it is not the last one in the directory
            if self.index < len(self.files) - 1:
                self.frame_inx = 0
                self.show_frame(self.index + 1)
            # If it is the last, clear ax
            else:
                self.frame = None
                self.ax.clear()
                self.ax.text(0.5, 0.5, f"No more files in {self.input_dir}\n Wait for the queued files to be processed", ha="center", va="center", transform=self.ax.transAxes)
                self.ax.set_axis_off()
                self.canvas.draw_idle()

    def _on_canvas_click(self, event):

        if event.button != 3 or self.active_mask_id is None:
            return

        mask = self.list_masks[self.active_mask_id]
        mask["selector"].extents = (0, 0, 0, 0)
        mask["values"] = {"x": 0, "y": 0, "width": 0, "height": 0}

        self._refresh_mask_list(select_id=self.active_mask_id)
        self.canvas.draw_idle()
