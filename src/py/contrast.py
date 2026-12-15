# Default python modules
import ntpath, os, sys
from pathlib import Path

# External dependencies not installed by default
import cv2
import numpy as np
import ttkbootstrap as ttk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

# Internal scripts
from src.py.queue_commands import QueueJobs
from src.py.widgets.video_player import VideoPlayer

class Contrast:
    def __init__(self, parent, terminal):

        self.app = parent
        self.parent = parent.tool_frame
        self.terminal = terminal

        self.contrast_queue = QueueJobs(parent, terminal)

        self.input_dir = ""
        self.output_dir = ""
        self.ffmpeg_exe = ""
        self.files = []
        self.index = 0
        self.frame = None
        self.path = None
        self.frame_inx = 0

        self.player = parent.player
        self.ax = parent.ax
        self.canvas = parent.figure_canvas

        # Get users OS and adapt shell scripts accordingly
        self.user_operating_system = sys.platform
        if self.user_operating_system in ("linux", "linux2", "darwin"):
            self.contrast_script = os.path.join("src", "sh", "contrast.sh")
        elif self.user_operating_system == "win32":
            self.contrast_script = os.path.join("src", "ps1", "contrast.ps1")
        else:
            raise OSError(
                f"Unsupported operating system: {self.user_operating_system}"
            )

        # Sliders
        self._build_sliders(self.parent)

    ### Check methods ###

    def load_folder(self, input_dir, output_dir, ffmpeg_exe):
        self.input_dir = input_dir
        self.output_dir = output_dir
        self.ffmpeg_exe = ffmpeg_exe
        self.files = sorted(
            (path.name for path in Path(input_dir).iterdir() if path.is_file()),
            key=str.casefold,
        )
        self.index = 0
        self.frame_inx = 0

        if not self.files:
            self.show_message("No files found")
            return

        self.show_frame(0, redraw=False)

    ### EQ methods ###

    def ffmpeg_eq_filter(self):
        gray = cv2.cvtColor(self.frame, cv2.COLOR_BGR2GRAY)
        current_mean = float(np.mean(gray))
        current_std = float(np.std(gray))

        ff_contrast = self.CONTRAST / current_std if current_std > 0 else 1.0
        ff_brightness = (
            self.BRIGHTNESS
            - ff_contrast * current_mean
            - 127.5 * (1.0 - ff_contrast)
        ) / 255.0

        ff_brightness = float(np.clip(ff_brightness, -1.0, 1.0))
        ff_contrast = float(np.clip(ff_contrast, -1000.0, 1000.0))

        return ff_brightness, ff_contrast

    ### Sliders methods ###

    def _build_sliders(self, parent):
    
        self.brightness_var = ttk.DoubleVar(value=0)
        self.contrast_var = ttk.DoubleVar(value=0)

        self.BRIGHTNESS = 0.0
        self.CONTRAST = 0.0

        controls = ttk.Frame(parent, padding=(8, 0))
        controls.pack(fill="both", expand=True)

        ttk.Label(controls, text="Brightness").grid(row=0, column=0, padx=6)
        self.brightness_scale = ttk.Scale(controls, from_=0, to=255,
                                            orient="vertical", variable=self.brightness_var,
            command=self.update_sliders,
            length=220,
        )
        self.brightness_scale.grid(row=1, column=0, padx=6)

        ttk.Label(controls, text="Contrast").grid(row=0, column=1, padx=6)
        self.contrast_scale = ttk.Scale(
            controls,
            from_=0,
            to=255,
            orient="vertical",
            variable=self.contrast_var,
            command=self.update_sliders,
            length=220,
        )
        self.contrast_scale.grid(row=1, column=1, padx=6)

    def update_sliders(self, _value=None):
        self.BRIGHTNESS = float(self.brightness_var.get())
        self.CONTRAST = float(self.contrast_var.get())
        self.redraw()

    ### Timeline methods ###
    def _display_video_frame(self, frame, frame_index):
        self.frame = frame
        self.frame_inx = frame_index
        self.redraw()

    ### Draw on CANVAS methods ###
    def show_frame(self, index, redraw=True):

        if not self.files:
            self.show_message("No files found")
            return

        if index < 0 or index >= len(self.files):
            return

        self.index = index
        self.frame_inx = 0
        self.path = os.path.join(self.input_dir, self.files[index])

        try:
            self.player.load(self.path)
        except OSError as exc:
            self.show_message(str(exc))
            return

        # Set the initial slider-related values from the first frame.
        if self.frame is not None:
            gray = cv2.cvtColor(self.frame, cv2.COLOR_BGR2GRAY)
            self.BRIGHTNESS = float(np.mean(gray))
            self.CONTRAST = float(np.std(gray))

            if not redraw:
                self.brightness_var.set(self.BRIGHTNESS)
                self.contrast_var.set(self.CONTRAST)

            self.redraw()

        self.redraw()

    def show_message(self, text):
        self.frame = None
        self.ax.clear()
        self.ax.text(
            0.5,
            0.5,
            text,
            ha="center",
            va="center",
            transform=self.ax.transAxes,
        )
        self.ax.set_axis_off()
        self.canvas.draw_idle()    

    def redraw(self):
        if self.frame is None:
            return

        gray = cv2.cvtColor(self.frame, cv2.COLOR_BGR2GRAY)
        current_mean = float(np.mean(gray))
        current_std = float(np.std(gray))

        alpha = self.CONTRAST / current_std if current_std > 0 else 1.0
        beta = self.BRIGHTNESS - alpha * current_mean

        display_frame = np.clip(
            self.frame.astype(np.float32) * alpha + beta,
            0,
            255,
        ).astype(np.uint8)

        display_frame = cv2.cvtColor(display_frame, cv2.COLOR_BGR2RGB)

        self.ax.clear()
        self.ax.imshow(display_frame)
        self.ax.set_title(
            f"{self.path}\nFrame {self.frame_inx}"
        )
        self.ax.set_axis_off()
        self.canvas.draw_idle()

    ### Run scripts ###

    def run_script(self):
        name = ntpath.basename(self.path)
        name = os.path.splitext(name)[0]

        eq_values = self.ffmpeg_eq_filter()
        parameters = [self.ffmpeg_exe, self.path, name, self.output_dir,
                      str(eq_values[0]), str(eq_values[1])]

        filename = os.path.splitext(self.files[self.index])[0]

        if self.user_operating_system in ("linux", "linux2", "darwin"):
            command = ["sh", self.contrast_script, *parameters]
        else:
            command = [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                self.contrast_script,
                *parameters,
            ]

        # Append the new command and either start it, or queue it
        self.contrast_queue.add(command, label=filename)

    ### Handle events in canvas methods ###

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

        if event.key != "enter":
            return

        self.run_script()

        if self.index < len(self.files) - 1:
            self.frame_inx = 0
            self.show_frame(self.index + 1)

        else:
            self.frame = None
            self.ax.clear()
            self.ax.text(0.5, 0.5, f"No more files in {self.input_dir}\n Wait for the queued files to be processed", ha="center", va="center", transform=self.ax.transAxes)
            self.ax.set_axis_off()
            self.canvas.draw_idle()