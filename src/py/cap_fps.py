import os
import sys
import subprocess
import threading
import queue
from pathlib import Path

import cv2
import numpy as np
import tkinter as tk
import ttkbootstrap as ttk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from src.py.widgets.video_player import VideoPlayer


class CapFPS:
    def __init__(self, parent, terminal):

        self.parent = parent
        self.terminal = terminal

        self.result_queue = queue.Queue()
        self.script_running = False
        self.command_process = None

        self.target_frames = tk.StringVar(value="25")

        self.input_dir = ""
        self.output_dir = ""
        self.ffmpeg_exe = ""
        self.files = []
        self.index = 0
        self.frame = None
        self.path = None
        self.frame_inx = 0

        self.check_user_os()
        self._build_canvas(parent)
        self._build_controls(parent)

    def check_user_os(self):
        platform = sys.platform

        if platform.startswith(("linux", "darwin")):
            self.user_operating_system = platform
            self.cap_script = os.path.join("src", "sh", "cap_fps.sh")
        elif platform == "win32":
            self.user_operating_system = platform
            self.cap_script = os.path.join("src", "ps1", "cap_fps.ps1")
        else:
            raise OSError(f"Unsupported operating system: {platform}")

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
            self.files = []
            self.show_message(f"Could not read input folder:\n{exc}")
            return

        self.index = 0
        self.frame_inx = 0

        if not self.files:
            self.show_message("No files found")
            return

        self.show_frame(0)

    def _build_canvas(self, parent):

        self.preview = ttk.Frame(parent)
        self.preview.pack(side="left", fill="both", expand=True)

        self.fig = Figure(figsize=(8, 5))
        self.ax = self.fig.add_subplot(111)
        self.ax.set_axis_off()
        self.ax.text(0.5, 0.5, "Load input and output folders",
                     ha="center", va="center", transform=self.ax.transAxes)

        self.canvas = FigureCanvasTkAgg(self.fig, master=self.preview)
        self.canvas.get_tk_widget().pack(side="top", fill="both", expand=True)
        self.canvas.mpl_connect("key_press_event", self.on_key_press)

        self.player = VideoPlayer(self.preview, on_frame=self._display_video_frame)
        self.player.pack(side="bottom", fill="x", padx=12, pady=(10, 10))

    def _build_controls(self, parent):

        self.controls = ttk.Frame(parent, padding=(8, 0))
        self.controls.pack(side="right", fill="y")

        self.controls_frame = ttk.Frame(self.controls, padding=(8, 0))
        self.controls_frame.grid(row=0, column=0)

        ttk.Label(self.controls_frame, text="FPS:").grid(
            row=0, column=0, sticky="w", padx=(0, 10), pady=6)

        ttk.Entry(self.controls_frame, textvariable=self.target_frames, width=12).grid(
            row=0, column=1, sticky="w", pady=6)

        self.run_frame = ttk.Frame(self.controls, padding=8)
        self.run_frame.grid(row=1, column=0, sticky="ns")

        self.status = ttk.Label(self.run_frame, text="Ready")
        self.status.grid(row=0, column=1, sticky="w", padx=10)

        self.run_button = ttk.Button(
            self.run_frame,
            text="Run",
            bootstyle="success",
            command=self.start_script,
        )
        self.run_button.grid(row=0, column=0, sticky="w")

    def _display_video_frame(self, frame, frame_index):
        self.frame = frame
        self.frame_inx = frame_index
        self.redraw()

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
        except (OSError, cv2.error) as exc:
            self.show_message(f"Could not load file:\n{exc}")
            return

        if redraw:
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

        self.ax.clear()
        self.ax.imshow(self.frame)
        self.ax.set_title(f"{self.path}\nFrame {self.frame_inx}")
        self.ax.set_axis_off()
        self.canvas.draw_idle()

    def start_script(self):
        if self.script_running:
            return

        if not self.input_dir or not self.output_dir or not self.ffmpeg_exe:
            self.show_message("Set the input folder, output folder, and FFmpeg path first.")
            return

        try:
            fps = int(self.target_frames.get())
            if fps <= 0:
                raise ValueError
        except ValueError:
            self.show_message("FPS must be a positive whole number.")
            return

        if not os.path.isfile(self.cap_script):
            self.show_message(f"Script not found:\n{self.cap_script}")
            return

        if self.user_operating_system == "win32":
            command = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                       "-File", self.cap_script, "-Ffmpeg", self.ffmpeg_exe,
                       "-InputDir", self.input_dir, "-OutputDir", self.output_dir,
                       "-NewVideoFps", str(fps)]
        else:
            if not self.path:
                self.show_message("Load a video before running the script.")
                return

            command = ["bash", self.cap_script, self.ffmpeg_exe,
                       self.path, self.output_dir, str(fps)]

        self.script_running = True
        self.active_status = self.status
        self.status.configure(text="Running…", bootstyle="default")
        self.run_button.configure(state="disabled")

        self.terminal.configure(state="normal")
        self.terminal.delete("1.0", "end")
        self.terminal.configure(state="disabled")

        threading.Thread(
            target=self._run_command,
            args=(command,),
            daemon=True,
        ).start()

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

            if process.stdout is not None:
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
                event_type, value = self.result_queue.get_nowait()

                if event_type == "output":
                    self.terminal.configure(state="normal")
                    self.terminal.insert("end", value)
                    self.terminal.see("end")
                    self.terminal.configure(state="disabled")

                elif event_type == "done":
                    self.script_running = False
                    self.command_process = None
                    self.run_button.configure(state="normal")

                    if value == 0:
                        self.active_status.configure(
                            text="Completed",
                            bootstyle="success",
                        )
                    else:
                        self.active_status.configure(
                            text="Failed",
                            bootstyle="danger",
                        )
                    return

        except queue.Empty:
            self.parent.after(100, self.check_script_result)

    def on_key_press(self, event):
        if event.key != "enter":
            return

        self.start_script()

        if self.index < len(self.files) - 1:
            self.show_frame(self.index + 1)
        else:
            self.show_message(
                f"No more files in {self.input_dir}\n"
                "Wait for the queued files to be processed."
            )
