# Libraries
import subprocess, queue, json, sys, os
from pathlib import Path

# External libraries
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from tkinter import filedialog, messagebox
from matplotlib.figure import Figure
import ttkbootstrap as ttk
import tkinter as tk
import cv2

# Python scripts
from src.py.cap_fps import CapFPS
from src.py.crop import ContourCropper
from src.py.contrast import Contrast
from src.py.mask import AddMask
from src.py.letter_box import LetterBox

# Personal widgets
from src.py.widgets.video_player import VideoPlayer

### General paths ###
PAHT_STORAGE = os.path.join("storage", "paths.json")
PATH_REQUIREMENTS = "requirements.txt"

### Python Scripts ###
CONTRAST_SCRIPT = os.path.join("src", "py", "contrast.py")
CROP_SCRIPT = os.path.join("src", "py", "crop.py")
MASK_SCRIPT = os.path.join("src", "py", "mask.py")
SETUP_SCRIPT = os.path.join("src", "py", "setup.py")

# Get user's operating system
user_operating_system = sys.platform

### Bash/Zsh scripts for Linux and Mac ###
if user_operating_system in ["linux", "linux2", "darwin"]:
    CAP_FPS_SCRIPT = os.path.join("src", "sh", "cap_fps.sh")
    TEST_SETTINGS_SCRIPT = os.path.join("src", "sh", "test_settings.sh")
### Powershell scripts for Windows ###
elif user_operating_system == "win32":
    CAP_FPS_SCRIPT = os.path.join("src", "ps1", "cap_fps.ps1")
    TEST_SETTINGS_SCRIPT = os.path.join("src", "ps1", "test_settings.ps1")

class App(ttk.Window):
    def __init__(self):
        super().__init__(themename="darkly", iconphoto="assets/logo.png")

        # Theme parameters
        self.background_color = "#CECECE"

        # Window parameters
        self.title("PREP")
        self.geometry("1600x900")
        self.minsize(720, 520)

         # Read JSON file
        with open(PAHT_STORAGE, "r") as file:
            self.storage = json.load(file)

        # Page metadata
        self.page_metadata = {"Home":{"icon" : "house-door-fill", "func" : None},
                                "Cap FPS":{"icon" : "camera-video-fill", "func" : CapFPS},
                                "Contrast":{"icon" : "brightness-high-fill", "func" : Contrast},
                                "Crop":{"icon" : "crop", "func" : ContourCropper},
                                "Mask":{"icon" : "bounding-box", "func" : AddMask},
                                "Letter Box":{"icon" : "mailbox2", "func" : LetterBox}}

        # Home page
        self.ffmpeg_exe_path = tk.StringVar()
        
        # General parameters for repetitive pages
        self.pages = {}
        self.nav_buttons = {}
        self.built_pages = {}
        self.canva = None
        self.current_page = None
        self.selected_tool = None

        # Build the layout and initialise the program in the "Home" page
        self._build_layout()
        self.show_page("Home")

    ''' STANDARD WIDGETS PER PAGE '''

    def __create_frame(self, row=0):

        page = ttk.Frame(self.page_area, padding=24)
        page.grid(row=row, column=0, sticky="nsew")
        page.grid_columnconfigure(1, weight=1)
        page.grid_rowconfigure(2, weight=1)

        ### Config page to accept canvas ###
        page.grid_columnconfigure(2, weight=0)
        page.grid_rowconfigure(2, weight=1)

        return page

    def __update_title(self, page_name):

        self.main_label.config(text=page_name)

    def __add_input(self, page, row=0, which=None):

        ### Variable ###
        self.input_path = tk.StringVar()

        ### Left Label ###
        ttk.Label(page, text="Input folder:").grid(row=row, column=0, sticky="w", padx=(0, 10), pady=6)

        ### Entry box ###
        ttk.Entry(page, textvariable=self.input_path).grid(row=row, column=1, sticky="ew", pady=6)

        ### Chose folder Button ###
        ttk.Button(page, icon="folder", bootstyle="secondary",
                    command=lambda: self.choose_input_directory(),
                    ).grid(row=row, column=2, padx=(8, 0), pady=6)

    def __add_filelist(self, page, row=1):

        page.grid_columnconfigure(0, weight=1)
        page.grid_columnconfigure(1, weight=2)
        page.grid_rowconfigure(row, weight=1)

        lists_frame = ttk.Frame(page)
        lists_frame.grid(row=row, column=0, sticky="nsew", padx=(0, 12))
        lists_frame.grid_columnconfigure(0, weight=1)
        lists_frame.grid_rowconfigure(0, weight=1)
        lists_frame.grid_rowconfigure(2, weight=1)

        ### Input ###
        input_frame, input_list = self._new_file_list(lists_frame)
        input_frame.grid(row=0, column=0, sticky="nsew")
        input_list.heading("filename", text="Input files")
        self.file_list = input_list

        ### Transfer button - to implement ###
        transfer_button = ttk.Button(
            lists_frame,
            text="Switch",
            icon="arrow-up",
            bootstyle="primary",
            command=lambda: self.transfer_selected_file(),
        )
        transfer_button.grid(row=1, column=0, pady=8)

        ### Output ###
        output_frame, output_list = self._new_file_list(lists_frame)
        output_frame.grid(row=2, column=0, sticky="nsew")
        output_list.heading("filename", text="Output files")
        self.output_file_list = output_list

    def __add_output(self, page, row=3):

        ### Variable ###
        self.output_path = tk.StringVar()

        ttk.Label(page, text="Output directory:"
                  ).grid(row=row, column=0, sticky="w", padx=(0, 10), pady=6)
        
        ttk.Entry(page, textvariable=self.output_path
                  ).grid(row=row, column=1, sticky="ew", pady=6)
        
        ttk.Button(page, icon="folder", bootstyle="secondary",
                   command=lambda: self.choose_output_directory()
                   ).grid(row=row, column=2, padx=(8, 0), pady=6)

    def __add_video_editor(self, page, row=1):

        editor_frame = ttk.Frame(page)
        editor_frame.grid(row=row, column=1, columnspan=2, sticky="nsew")

        editor_frame.grid_rowconfigure(0, weight=1)
        editor_frame.grid_columnconfigure(0, weight=1)
        editor_frame.grid_columnconfigure(1, weight=0)

        self.preview_frame = ttk.Frame(editor_frame)
        self.preview_frame.grid(row=0, column=0, sticky="nsew")

        self.tool_frame = ttk.Frame(editor_frame, padding=(12, 0))
        self.tool_frame.grid(row=0, column=1, sticky="ns")

        self.fig = Figure(figsize=(7, 5))
        self.ax = self.fig.add_subplot(111)
        self.ax.set_axis_off()
        self.fig.set_facecolor(self.background_color)

        self.image_artist = self.ax.imshow([[0]], cmap="gray", vmin=0, vmax=255)
        self.image_artist.set_visible(False)

        self.figure_canvas = FigureCanvasTkAgg(self.fig, master=self.preview_frame)
        self.figure_canvas.get_tk_widget().pack(side="top", fill="both", expand=True)

        self.player = VideoPlayer(self.preview_frame, on_frame=self._display_video_frame)
        self.player.pack(side="bottom", fill="x", padx=12, pady=(10, 10))

    ''' BUILD/DRAW/CLEAR PAGES '''

    def _clear_frame(self, parent):
        for widget in parent.winfo_children():
            if widget is not self.terminal_frame:
                widget.destroy()

    def _build_layout(self):

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Top bar
        top_bar = ttk.Frame(self, padding=12)
        top_bar.grid(row=0, column=0, sticky="ew")
        top_bar.grid_columnconfigure(0, weight=1)

        self.main_label = ttk.Label(
            top_bar,
            text="Preprocess Recordings of Ethological Protocols",
            font=("TkDefaultFont", 12, "bold"))
        self.main_label.grid(row=0, column=0, sticky="w", padx=4)

        button_bar = ttk.Frame(top_bar)
        button_bar.grid(row=0, column=1, sticky="e")

        # Main page area
        self.page_area = ttk.Frame(self)
        self.page_area.grid(row=1, column=0, sticky="nsew")
        self.page_area.grid_columnconfigure(0, weight=1)
        self.page_area.grid_rowconfigure(0, weight=1)

        # Build the terminal
        self.terminal_frame, self.terminal = self._new_terminal(self.page_area)
        self.terminal_frame.grid(row=1, column=0, columnspan=3, sticky="nsew", pady=(12, 16))

        # Build
        self._build_home_page()
        self._build_canva_page()

        for name, values in self.page_metadata.items():

            # Button
            button = ttk.Button(
                button_bar,
                text=name,
                icon=values["icon"],
                bootstyle="secondary outline",
                command=lambda page=name: self.show_page(page),
            )
            button.pack(side="left", padx=4)
            self.nav_buttons[name] = button
            
    def _build_home_page(self):

        # Create/Config the Frame for the page
        page = ttk.Frame(self.page_area, padding=24)
        page.grid(row=0, column=0, sticky="nsew")
        page.grid_columnconfigure(1, weight=1)

        ttk.Label(page, text="Setting up PREP", font=("TkDefaultFont", 16, "bold"), wraplength=700
                  ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 18))

        ### ffmpeg path ###
        self.ffmpeg_exe_label = ttk.Label(page, text="FFMPEG path::")
        self.ffmpeg_exe_label.grid(row=1, column=0, sticky="w", padx=(0, 10), pady=6)
        ttk.Entry(page, textvariable=self.ffmpeg_exe_path
                    ).grid(row=1, column=1, sticky="ew", pady=6)
        ttk.Button(page, icon="folder", bootstyle="secondary",
                    command=lambda: self.chose_ffmpeg_path()
                    ).grid(row=1, column=2, padx=(8, 0), pady=6)

        # Check for existing ffmpeg path in storage and if it still functional
        if self.storage["path_ffmpeg"] != "":
            self.ffmpeg_exe_path.set(self.storage["path_ffmpeg"])
            if self.test_ffmpeg_path(self.storage["path_ffmpeg"]) == 0:
                self.ffmpeg_exe_label.config(icon="check", bootstyle="success")
            else:
                self.ffmpeg_exe_label.config(icon="file-earmark-excel", bootstyle="danger")

        ### set up ###
        self.command_install_dependencies = ttk.StringVar(value="pip install -r requirements.txt")
        self.dependencies_label =  ttk.Label(page, text="Install dependencies")
        self.dependencies_label.grid(row=2, column=0, columnspan=2, padx=(0, 0), pady=6, sticky="w")
        ttk.Entry(page, textvariable=self.command_install_dependencies,
                ).grid(row=2, column=1, sticky="ew", pady=6)
        ttk.Button(page, icon="download", bootstyle="secondary",
                    command=self.ensure_requirements,
                    ).grid(row=2, column=2, padx=(8, 0), pady=6)

         # Checking if libraries are installed in the current python version
        if self.test_requirements() == 1:
            self.dependencies_label.config(icon="exclamation-triangle", bootstyle="warning")
        else:
            self.dependencies_label.config(icon="check", bootstyle="success")

        ### user configs (os, env) ###
        ttk.Label(page, text="User's configs", font=("TkDefaultFont", 14, "bold"),
                  ).grid(row=3, column=0, sticky="w", pady=(30, 0))
        ttk.Label(page, text=f"Detected user's OS            || {user_operating_system}"
                  ).grid(row=4, column=0, columnspan=3, sticky="w", pady=(0, 10))
        ttk.Label(page, text=f"Detected user's virtualenv || {sys.prefix}"
                ).grid(row=5, column=0, columnspan=3, sticky="w", pady=(0, 10))
        
        self.pages["Home"] = page

    def _build_canva_page(self):

        page = self.__create_frame()
        self.__add_input(page)
        self.__add_filelist(page)
        self.__add_output(page)
        self.__add_video_editor(page)

        self.pages["Canva"] = page

    def _load_tool(self, page_name):
        self.selected_tool = self.page_metadata[page_name]["func"](self, self.terminal)

    def show_page(self, page_name):

        # If we go from Home to any other page, draw the canva layout
        if self.current_page == "Home" and page_name != "Home":
            self.__update_title(page_name)
            self.pages["Canva"].tkraise()
            self._clear_frame(self.tool_frame)
            self._load_tool(page_name)

        # If we go to "Home" page, draw the HOME layout 
        elif page_name == "Home":
            self.__update_title("Preprocess Recording of Ethological Protocols")
            self.pages["Home"].tkraise()

        # Else, update the canva and tool
        else:
            self.__update_title(page_name)
            self._clear_frame(self.tool_frame)
            self._load_tool(page_name)

        # Modify buttons
        for name, button in self.nav_buttons.items():
            style = "primary" if name == page_name else "secondary outline"
            button.configure(bootstyle=style)

        self.current_page = page_name

    ''' Video Player methods '''

    def _display_video_frame(self, frame, frame_index):
        if self.selected_tool and hasattr(self.selected_tool, "_display_video_frame"):
            self.selected_tool._display_video_frame(frame, frame_index)
            return

        self.image_artist.set_data(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        self.image_artist.set_visible(True)
        self.placeholder.set_visible(False)
        self.ax.set_title(f"Frame {frame_index}")
        self.ax.set_axis_off()
        self.figure_canvas.draw_idle()

    ''' TREEVIEWER/TERMINAL METHODS '''

    def _new_terminal(self, parent):

        frame = ttk.LabelFrame(parent, text="Terminal")

        terminal = tk.Text(
            frame, height=10, wrap="word",
            bg="#0c0c0c", fg="#d4d4d4", insertbackground="#d4d4d4", selectbackground="#264f78", selectforeground="#ffffff",
            font=("Consolas", 5), relief="flat", borderwidth=0, padx=10, pady=8, state="normal")

        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=terminal.yview)
        terminal.insert("end", f"{os.getcwd()} >")
        terminal.configure(yscrollcommand=scrollbar.set, state="disabled")

        terminal.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        return frame, terminal

    def _new_file_list(self, parent):

        # Create a frame
        frame = ttk.Frame(parent)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(0, weight=1)

        # Tree viewer to visualise selected files
        tree = ttk.Treeview(
            frame,
            columns=("filename",),
            show="headings",
            height=10,
        )
        tree.heading("filename", text="Add a folder")
        tree.column("filename", anchor="w")
        tree.grid(row=0, column=0, sticky="nsew")

        # Add scrollbar
        scrollbar = ttk.Scrollbar(
            frame,
            orient="vertical",
            command=tree.yview,
        )
        scrollbar.grid(row=0, column=1, sticky="ns")
        tree.configure(yscrollcommand=scrollbar.set)

        return frame, tree

    def _populate_file_list(self, tree, folder, which=None):

        # Format the label of the size of the file
        def format_size(size_bytes):
            size = float(size_bytes)
            for unit in ("B", "KB", "MB", "GB", "TB"):
                if size < 1024 or unit == "TB":
                    return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
                size /= 1024

        # Delete previous tree
        tree.delete(*tree.get_children())

        # If no folder is passed, clean the tree
        if folder == None:
            return

        # Estalish baseline columns, headings and col widths
        columns = ["name", "extension", "size"]
        headings = {
            "name": "File name",
            "extension": "Extension",
            "size": "Size",
        }
        widths = {"name": 280, "extension": 90, "size": 90}

        ### Specific columns for each page ###
        # If called in FPS cap
        if which == "fps":
            columns.append("fps")
            headings["fps"] = "FPS"
            widths["fps"] = 90

        # Configs the treeviewer
        tree.configure(columns=columns, show="headings")

        for column in columns:
            tree.heading(column, text=headings[column], anchor="w")
            tree.column(column, width=widths[column], anchor="w")

        try:
            files = sorted(
                (path for path in Path(folder).iterdir() if path.is_file()),
                key=lambda path: path.name.casefold(),
            )
        except OSError as error:
            messagebox.showerror("Folder error", str(error), parent=self)
            return 0

        for index, path in enumerate(files):
            extension = path.suffix.lower() or "—"
            size = format_size(path.stat().st_size)
            vals = [path.name, extension, size]

            ### Get specific page values ###
            if which == "fps":
                cap = cv2.VideoCapture(str(path))
                fps = cap.get(cv2.CAP_PROP_FPS)
                vals.append(round(fps, 2) if cap.isOpened() and fps > 0 else None)
                cap.release()

            # Add to tree
            tree.insert("", "end", values=vals, tags=("even" if index % 2 == 0 else "odd"))

        return len(files)

    ''' Make the previous output file the new input for faster pipelines '''
    def transfer_selected_file(self):

        # Switch paths
        output = self.output_path.get().strip()
        if output == "":
            return
        
        self.input_path.set(output)

        # Clean output path
        self.output_path.set("")

        # Update file lists
        count = self._populate_file_list(self.file_list, output)
        count = self._populate_file_list(self.output_file_list, None)

    ''' SETUP METHODS '''

    def test_ffmpeg_path(self, path):

        bin_path = os.path.abspath(os.path.dirname(path))

        ### Test if ffmpeg path provided is functional ###
        # Linux and Mac #
        if user_operating_system in ["linux", "linux2", "darwin"]:
            command = ["sh", TEST_SETTINGS_SCRIPT, *[bin_path]]
        # Windows #
        elif user_operating_system in ["win32"]:
            command = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", TEST_SETTINGS_SCRIPT, *[bin_path]]

        # Run the command
        response = subprocess.run(command, capture_output=True, text=True, check=False)

        # If there is an error, return 1
        if "ffmpeg version" not in response.stdout:
            messagebox.showerror(
                "Invalid .exe",
                f"{path} does not act as ffmpeg.exe",
                parent=self,
                )
            return 1
        # Else return 0
        else:
            return 0

    def test_requirements(self):

        response = str(subprocess.run(["python", "-m", "pip", "list"], capture_output=True, check=False).stdout)

        with open(PATH_REQUIREMENTS, "r") as file:
            for line in file.readlines():

                # Omit version from check
                if "=" in line:
                    line = line[:line.index("=")]

                # If at least once libraries from the requirements is not installed: warning
                if line[:-1] not in response:
                    print(f"{line[:-1]} not installed")
                    return 1

        return 0

    def chose_ffmpeg_path(self):
        # Ask for the name of the ffmpeg file
        path_exe = filedialog.askopenfilename(title="Select ffmpeg.exe")

        # If nothing is selected, do not run the rest
        if not path_exe:
            return

        # Test ffmpeg path provided
        if self.test_ffmpeg_path(path_exe) == 1:
            return
        
        # Set is as the entry value
        self.ffmpeg_exe_path.set(path_exe)

        # Change label to reflect it works
        self.ffmpeg_exe_label.config(icon="check", bootstyle="success")

        # Save to the JSON file for re-use
        with open(PAHT_STORAGE, 'w') as file:
            self.storage["path_ffmpeg"] = path_exe
            json.dump(self.storage, file, indent=2)

    def ensure_requirements(self):
        response = subprocess.run(["python", SETUP_SCRIPT], capture_output=True, check=False)

        if response.returncode != 0:
            messagebox.showerror("Error" ,"Failed to install requirements", parent=self)
            return
        else:
            messagebox.showinfo("Success", "Requirements have been installed", parent=self)
            self.test_requirements()
            return 

    ''' INPUT DIRECTORY  '''

    def choose_input_directory(self):

        folder = filedialog.askdirectory(
            title=f"Select {self.current_page} input folder"
        )

        if not folder:
            return

        self.input_path.set(folder)

        count = self._populate_file_list(self.file_list, folder)

        self.load_external_python_scripts(self.current_page)

    ''' OUTPUT DIRECTORY '''

    def choose_output_directory(self):

        folder = filedialog.askdirectory(
            title=f"Select {self.current_page} output directory",
            mustexist=False,
        )

        if not folder:
            return

        self.output_path.set(folder)

        self._populate_file_list(self.output_file_list, folder)

        self.load_external_python_scripts(self.current_page)

    ''' LOAD THE EXTERNAL TOOLS '''

    def load_external_python_scripts(self, page_name):

        input_dir = self.input_path.get().strip()
        output_dir = self.output_path.get().strip()
        
        if not input_dir or not Path(input_dir).is_dir() or not output_dir or self.storage["path_ffmpeg"] == "":
            return

        self.selected_tool.load_folder(
            input_dir,
            output_dir,
            self.storage["path_ffmpeg"],
        )

if __name__ == "__main__":
    app = App()
    app.mainloop()