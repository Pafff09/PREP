import os, sys, subprocess, threading, queue
from pathlib import Path

import cv2
import tkinter as tk
import ttkbootstrap as ttk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from src.py.widgets.color_wheel import ColorWheel
from src.py.widgets.video_player import VideoPlayer

class LetterBox:
    def __init__(self, parent, terminal):

        self.parent = parent
        self.terminal = terminal

        ### Adapt grid for CANVA and CONTROLS ###
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)

        ### Leterbox Controls ###
        self.letterbox_width = tk.StringVar(value="672")
        self.letterbox_height = tk.StringVar(value="672")
        self._build_controls(parent)

        ### Initial parameters ###
        self.input_dir = ""
        self.output_dir = ""
        self.ffmpeg_exe = ""
        self.files = []
        self.index = 0
        self.frame_inx = 0
        self.frame = None
        self.path = None

        # For threading
        self.result_queue = queue.Queue()
        self.script_running = False

        # Get OS
        self.user_operating_system = sys.platform

        if self.user_operating_system in ("linux", "linux2", "darwin"):
            self.letterbox_script = os.path.join("src", "sh", "letter_box.sh")
        elif self.user_operating_system == "win32":
            self.letterbox_script = os.path.join("src", "ps1", "letter_box.ps1")
        else:
            raise OSError(f"Unsupported operating system: {self.user_operating_system}")

        self._build_canvas(parent)

        # Handle key presses
        self.canvas.mpl_connect("key_press_event", self.on_key_press)

    ''' Build methods '''

    def _build_canvas(self, parent):

        self.preview = ttk.Frame(parent)
        self.preview.grid(row=0, column=0, sticky="nsew")

        ### Create and set-up the figure ###
        self.fig = Figure(figsize=(7, 5))
        self.ax = self.fig.add_subplot(111)
        self.ax.set_axis_off()
        self.ax.text(0.5, 0.5, "Load both input and output",
                    ha="center", va="center", transform=self.ax.transAxes)

        # Add canvas
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.preview)
        self.canvas.get_tk_widget().pack(side="top", fill="both", expand=True)

        self.player = VideoPlayer(self.preview, on_frame=self._display_video_frame)
        self.player.pack(side="bottom", fill="x", padx=12, pady=(10, 10))

    def _build_controls(self, parent):

        ### Create the controls frame on the left of canvas ###
        self.controls_frame = ttk.Frame(parent, padding=(64, 16))
        self.controls_frame.grid(row=0, column=1, sticky="ns")

        ### Color wheel ###
        self.color_frame = ttk.Labelframe(self.controls_frame, text="Letterbox color", padding=8)
        self.color_frame.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.color_wheel = ColorWheel(self.color_frame, on_color_change=self.update_selector_color)

        self.bar_color = (127, 127, 127)
        self.ffmpeg_color = f"0x{self.bar_color[0]:02X}{self.bar_color[1]:02X}{self.bar_color[2]:02X}"

        ### Width & Height ###
        self.dimensions_frame = ttk.Labelframe(self.controls_frame, text="Dimensions" ,padding=8)
        self.dimensions_frame.grid(row=1, column=0, sticky="ns")

        ttk.Label(self.dimensions_frame, text="Width:"
                    ).grid(row=0, column=0, sticky="w", padx=(0, 10), pady=6)
        width_entry = ttk.Entry(self.dimensions_frame, textvariable=self.letterbox_width, width=12)
        width_entry.grid(row=0, column=1, sticky="w", pady=6)

        ttk.Label(self.dimensions_frame, text="Height:"
                    ).grid(row=1, column=0, sticky="w", padx=(0, 10), pady=6)
        height_entry = ttk.Entry(self.dimensions_frame, textvariable=self.letterbox_height, width=12)
        height_entry.grid(row=1, column=1, sticky="w", pady=6)

        ### Bind <Return> or <FocusOut> to update the color of the bars ###
        width_entry.bind("<Return>", self.update_letterbox_dimensions)
        width_entry.bind("<FocusOut>", self.update_letterbox_dimensions)
        height_entry.bind("<Return>", self.update_letterbox_dimensions)
        height_entry.bind("<FocusOut>", self.update_letterbox_dimensions)

        ### RUN ###
        self.run_frame = ttk.Frame(self.controls_frame, padding=8)
        self.run_frame.grid(row=2, column=0, sticky="ns")
        # Script status #
        self.status = ttk.Label(self.run_frame, text="Ready")
        self.status.grid(row=0, column=1, sticky="w", padx=10)

        # Run button #
        self.run_button = ttk.Button(self.run_frame, text="Run Letterbox",
                                 bootstyle="success", command=self.start_script)
        self.run_button.grid(row=0, column=0, sticky="w")

    def _display_video_frame(self, frame, frame_index):
        self.frame = frame
        self.frame_inx = frame_index
        self.redraw()

    ''' Load methods '''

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

        # If files are not found, update canva to reflect it
        if not self.files:
            self.ax.clear()
            self.ax.text(0.5, 0.5, "No files found", ha="center", va="center", transform=self.ax.transAxes)
            self.ax.set_axis_off()
            self.canvas.draw_idle()
            return

        return self.show_frame(self.index)

    ''' Canva methods '''

    def show_frame(self, index):

        self.index = index
        self.path = os.path.join(self.input_dir, self.files[index])

        capture = cv2.VideoCapture(self.path)
        capture.set(cv2.CAP_PROP_POS_FRAMES, self.frame_inx)
        success, frame = capture.read()
        capture.release()

        # If file cannot be read, make canva reflect it
        if not success or frame is None:
            self.ax.clear()
            self.ax.text(0.5, 0.5, f"Could not read a frame from:\n{self.files[index]}",
                        ha="center", va="center", transform=self.ax.transAxes)
            self.ax.set_axis_off()
            self.canvas.draw_idle()
            return

        try:
            self.player.load(self.path)
        except (OSError, cv2.error) as exc:
            self.show_message(f"Could not load file:\n{exc}")
            return

        self.frame = frame
        self.redraw()

    def _calculate_letterbox(self, frame):

        new_width = int(self.letterbox_width.get().strip())
        new_height = int(self.letterbox_height.get().strip())

        height, width = frame.shape[:2]

        scale = min(new_width / width, new_height / height)
        resized_width = round(width * scale)
        resized_height = round(height * scale)

        resized = cv2.resize(frame, (resized_width, resized_height), interpolation=cv2.INTER_AREA)

        # Split leftover padding across both sides (or top/bottom).
        pad_left = (new_width - resized_width) // 2
        pad_right = new_width - resized_width - pad_left
        pad_top = (new_height - resized_height) // 2
        pad_bottom = new_height - resized_height - pad_top

        return cv2.copyMakeBorder(
            resized, pad_top, pad_bottom, pad_left, pad_right,
            cv2.BORDER_CONSTANT, value=self.bar_color)

    def redraw(self):

        self.ax.clear()

        if self.frame is not None:
            display_frame = self._calculate_letterbox(self.frame)
            self.ax.imshow(display_frame)

            self.ax.set_title(
                f"{self.files[self.index]}"
            )
            self.ax.set_axis_off()
            self.canvas.draw_idle()

    def update_selector_color(self, rgb):

        if self.files == []:
            return

        r, g, b = round(rgb[0]), round(rgb[1]), round(rgb[2])

        self.bar_color = (r, g, b)
        self.ffmpeg_color = f"0x{r:02X}{g:02X}{b:02X}"
        self.redraw()

    def update_letterbox_dimensions(self, event=None):

        self.redraw()

    ''' Run the letterbox script '''

    def start_script(self):

        width = str(self.letterbox_width.get().strip())
        height = str(self.letterbox_height.get().strip())

        if self.user_operating_system == "win32":

            command = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                        "-File", self.letterbox_script, "-Ffmpeg", self.ffmpeg_exe,
                        "-InputDir", self.input_dir, "-OutputDir", self.output_dir,
                        "-Width", width, "-Height", height, "-Color", self.ffmpeg_color]
        else:
        
            command = ["bash", self.letterbox_script,
                       self.ffmpeg_exe, self.path, self.output_dir,
                       width, height, self.ffmpeg_color]

        # Change label in GUI for "Running"
        self.script_running = True
        self.active_status = self.status
        self.status.configure(text="Running…", bootstyle="default")

        self.terminal.configure(state="normal")
        self.terminal.delete("1.0", "end")
        self.terminal.configure(state="disabled")

        self.run_button.configure(state="disable")

        # Thread to background process
        threading.Thread(
            target=self._run_command,
            args=(command,),
            daemon=True,
        ).start()

        # Check if process has not failed
        self.parent.after(100, self.check_script_result)

    def _run_command(self, command):
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            self.command_process = process

            for line in process.stdout:
                self.result_queue.put(("output", line))

            return_code = process.wait()
            self.result_queue.put(("done", return_code))

        except Exception as error:
            self.result_queue.put(("output", f"Error: {error}\n"))
            self.result_queue.put(("done", None))

    def check_script_result(self):
        try:
            while True:
                event = self.result_queue.get_nowait()

                if event[0] == "output":
                    self.terminal.configure(state="normal")
                    self.terminal.insert("end", event[1])
                    self.terminal.see("end")
                    self.terminal.configure(state="disabled")

                elif event[0] == "done":
                    return_code = event[1]
                    self.script_running = False

                    self.run_button.configure(state="normal")

                    if return_code == 0:
                        self.active_status.configure(text="Completed", bootstyle="success")
                    else:
                        self.active_status.configure(text="Failed", bootstyle="danger")

                    return

        except queue.Empty:
            pass

        self.parent.after(100, self.check_script_result)
    ''' Handle events in the PLT methods '''

    def on_key_press(self, event):

        if event.key == "right":
            if self.index < len(self.files)-1:
                self.index += 1
                self.show_frame(self.index)
            
        elif event.key == "left":
            if self.index > 0:
                self.index -= 1
                self.show_frame(self.index)