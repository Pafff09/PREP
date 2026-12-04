import os, subprocess, sys, queue, threading, colorsys, math
from pathlib import Path

import cv2
import tkinter as tk
import ttkbootstrap as ttk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.widgets import RectangleSelector

from src.py.queue_commands import QueueJobs

class AddMask:
    def __init__(self, parent, terminal):

        self.parent = parent
        self.terminal = terminal

        # Adapt grid for CANVA and CONTROLS
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)

        self.controls_frame = ttk.Frame(parent, padding=(64, 16))
        self.controls_frame.grid(row=0, column=1, sticky="ns")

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

        self.user_operating_system = sys.platform

        if self.user_operating_system in ("linux", "linux2", "darwin"):
            self.mask_script = os.path.join("src", "sh", "mask.sh")
        elif self.user_operating_system == "win32":
            self.mask_script = os.path.join("src", "ps1", "mask.ps1")
        else:
            raise OSError(f"Unsupported operating system: {self.user_operating_system}")

        ### Create and set-up the figure ###
        self.fig = Figure(figsize=(7, 5))
        self.ax = self.fig.add_subplot(111)
        self.ax.set_axis_off()
        self.ax.text(0.5, 0.5, "Load both input and output",
                    ha="center", va="center", transform=self.ax.transAxes)

        self.canvas = FigureCanvasTkAgg(self.fig, master=parent)
        self.canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")

        self.selector = RectangleSelector(
            self.ax,
            self.on_select,
            useblit=True,
            button=[1],
            minspanx=2,
            minspany=2,
            spancoords="pixels",
            interactive=True,
            props={
                "facecolor": "#ff0000",
                "edgecolor": "#ff0000",
                "alpha": 0.25,
                "fill": True,
            }
        )

        self.canvas.mpl_connect("key_press_event", self.on_key_press)

        self.add_color_picker()

        self.x = 0
        self.y = 0
        self.width = 0
        self.height = 0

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

    def show_frame(self, index):

        self.index = index
        self.path = os.path.join(self.input_dir, self.files[index])

        capture = cv2.VideoCapture(self.path)
        capture.set(cv2.CAP_PROP_POS_FRAMES, self.frame_inx)
        success, frame = capture.read()
        capture.release()

        if not success or frame is None:
            self.ax.clear()
            self.ax.text(0.5, 0.5, f"Could not read a frame from:\n{self.files[index]}",
                        ha="center", va="center", transform=self.ax.transAxes)
            self.ax.set_axis_off()
            self.canvas.draw_idle()
            return

        self.frame = frame
        self.redraw()

    def redraw(self):
        self.ax.clear()

        if self.frame is not None:
            display_frame = cv2.cvtColor(self.frame, cv2.COLOR_BGR2RGB)
            self.ax.imshow(display_frame)

        self.ax.set_title(
            f"{self.files[self.index]} — frame {self.frame_inx}"
        )
        self.ax.set_axis_off()
        self.canvas.draw_idle()

    def mask_current_video(self):

        if self.width <= 0 or self.height <= 0:
            return

        # Filename
        filename = os.path.splitext(self.files[self.index])[0]

        parameters = [
            self.ffmpeg_exe,
            self.path,
            str(self.x),
            str(self.y),
            str(self.width),
            str(self.height),
            str(self.mask_color),
            self.output_dir,
            filename,
        ]

        if self.user_operating_system in ("linux", "linux2", "darwin"):
            command = ["sh", self.mask_script, *parameters]
        else:
            command = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", 
                       "-File", self.mask_script, *parameters,]

        # Append the new command and either start it, or queue it
        self.mask_queue.add(command, label=filename)

    ''' Select color for Mask '''
    
    def add_color_picker(self, size=300):

        ### Initial parameters ###
        self.color_rgb = (127, 127, 127)
        self._wheel_size = size
        self._wheel_radius = size // 2 - 2
        self._wheel_center = self._wheel_size / 2
        self._hue_radius = round(self._wheel_radius * 0.78)

        ### Title ###
        ttk.Label(self.controls_frame, text="Pick color of the Mask"
                  ).grid(row=0)

        ### Frame ###
        self.color_canvas = tk.Canvas(
            self.controls_frame,
            width=size,
            height=size,
            highlightthickness=0,
            cursor="crosshair",
        )
        self.color_canvas.grid(row=1, column=0)

        self._draw_color_wheel()
        self.color_marker = self.color_canvas.create_oval(
            0, 0, 0, 0, outline="black", width=2
        )

        ### Handle click and drag to select colors from the wheel ###
        self.color_canvas.bind("<Button-1>", self._pick_color_from_wheel)
        self.color_canvas.bind("<B1-Motion>", self._pick_color_from_wheel)

        ### RGB entries and preview swatch Frame ###
        controls = tk.Frame(self.controls_frame)
        controls.grid()

        self.color_vars = []
        self.color_entries = []

        ### Add the RGB entry values ###
        for pos, (channel, initial) in enumerate(zip(("R", "G", "B"), self.color_rgb)):
            tk.Label(controls, text=channel).grid(row=2, column=pos*2, padx=(5, 2))

            var = tk.StringVar(value=str(initial))
            entry = tk.Entry(controls, textvariable=var, width=4)
            entry.grid(row=2, column=pos*2+1, padx=(0, 5)) 
            entry.bind("<Return>", self._update_color_from_entries)
            entry.bind("<FocusOut>", self._update_color_from_entries)

            self.color_vars.append(var)
            self.color_entries.append(entry)

        ### Add the preview box for the picked color ###
        self.color_preview = tk.Canvas(
            controls, width=27, height=22, highlightthickness=1
        )
        self.color_preview.grid(row=2, column=6, padx=(5, 0))

        self._set_color_entries(self.color_rgb)
        self._update_color_preview()

    def _draw_color_wheel(self, step=2):

        for y in range(0, self._wheel_size, step):
            for x in range(0, self._wheel_size, step):
                dx = x + step / 2 - self._wheel_center
                dy = self._wheel_center - (y + step / 2)
                distance = math.hypot(dx, dy)

                if distance <= self._hue_radius:
                    hue = (math.atan2(dy, dx) / (2 * math.pi)) % 1.0
                    saturation = distance / self._hue_radius
                    r, g, b = colorsys.hsv_to_rgb(hue, saturation, 1.0)
                    color = f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"

                elif distance <= self._wheel_radius:
                    # Grayscale ring: black at the inner edge, white at the outer edge.
                    amount = (distance - self._hue_radius) / (
                        self._wheel_radius - self._hue_radius
                    )
                    gray = round(amount * 255)
                    color = f"#{gray:02x}{gray:02x}{gray:02x}"

                else:
                    continue

                self.color_canvas.create_rectangle(
                    x, y, x + step, y + step,
                    fill=color, outline=color
                )

    def _pick_color_from_wheel(self, event):

        dx = event.x - self._wheel_center
        dy = self._wheel_center - event.y
        distance = math.hypot(dx, dy)

        if distance > self._wheel_radius:
            return

        if distance > self._hue_radius:
            # Select a gray from black to white.
            amount = (distance - self._hue_radius) / (
                self._wheel_radius - self._hue_radius
            )
            gray = round(amount * 255)
            self.color_rgb = (gray, gray, gray)
        else:
            # Select a hue and saturation from the inner disk.
            hue = (math.atan2(dy, dx) / (2 * math.pi)) % 1.0
            saturation = distance / self._hue_radius
            r, g, b = colorsys.hsv_to_rgb(hue, saturation, 1.0)
            self.color_rgb = (round(r * 255), round(g * 255), round(b * 255))

        self._set_color_entries(self.color_rgb)
        self._update_color_preview()
        self._position_wheel_marker(event.x, event.y)
        self.update_selector_color()

    def _position_wheel_marker(self, x, y):

        marker_radius = 5
        self.color_canvas.coords(
            self.color_marker,
            x - marker_radius, y - marker_radius,
            x + marker_radius, y + marker_radius,
        )

    def _update_color_from_entries(self, event=None):

        try:
            rgb = tuple(int(var.get()) for var in self.color_vars)
        except ValueError:
            return

        if any(value < 0 or value > 255 for value in rgb):
            return

        # Position the marker for colors representable on the wheel.
        r, g, b = (value / 255 for value in rgb)

        if r == g == b:
            # Map black to the ring's inner edge and white to its outer edge.
            distance = self._hue_radius + r * (
                self._wheel_radius - self._hue_radius
            )
            x = self._wheel_center + distance
            y = self._wheel_center
            self._position_wheel_marker(x, y)

        else:
            hue, saturation, value = colorsys.rgb_to_hsv(r, g, b)

            if value == 1:
                angle = hue * 2 * math.pi
                distance = saturation * self._hue_radius
                x = self._wheel_center + math.cos(angle) * distance
                y = self._wheel_center - math.sin(angle) * distance
                self._position_wheel_marker(x, y)

        self.color_rgb = rgb
        self._update_color_preview()
        self.update_selector_color()

    def _set_color_entries(self, rgb):
        for var, value in zip(self.color_vars, rgb):
            var.set(str(value))

    def _update_color_preview(self):
        r, g, b = self.color_rgb
        color = f"#{r:02x}{g:02x}{b:02x}"
        self.color_preview.configure(background=color)
        self.mask_color = f"0x{r:02X}{g:02X}{b:02X}"

    def update_selector_color(self):

        # Get Hex color
        r, g, b = self.color_rgb
        color = f"#{r:02x}{g:02x}{b:02x}"

        # The selector may not have a visible rectangle yet.
        mask = getattr(self.selector, "_selection_artist", None)

        if mask is not None:
            mask.set_facecolor(color)
            mask.set_edgecolor(color)

        self.canvas.draw_idle()

    ''' Handle events in the PLT methods '''

    def on_select(self, start, end):

        if start.xdata is None or start.ydata is None:
            return
        if end.xdata is None or end.ydata is None:
            return

        self.x = int(min(start.xdata, end.xdata))
        self.y = int(min(start.ydata, end.ydata))
        self.width = int(abs(end.xdata - start.xdata))
        self.height = int(abs(end.ydata - start.ydata))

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