import os
import tkinter as tk
import ttkbootstrap as ttk

class Terminal():

    def __init__(self, parent, interactive=False):

        ### Frames ###
        self.parent = parent

        ### Colors ###
        self.background_color = "#0c0c0c"
        self.foreground_color = "#d4d4d4"
        self.insert_color = "#d4d4d4"
        self.select_background = "#264f78"
        self.select_foreground = "#ffffff"

        ### Font ###
        self.text_font = "Consolas"
        self.text_size = 5

        ### Interactive ###
        self.state = "normal" if interactive else "disabled"

        ### Default text ###
        self.default_text = f"{os.getcwd()} > "

        ### Build ###
        self.terminal_frame, self.terminal = self.build()
        self.terminal_frame.grid(row=0, column=0, sticky="nsew")

    def build(self):
    
            frame = ttk.LabelFrame(self.parent, text="Terminal")
    
            terminal = tk.Text(
                 frame,
                 height=10,
                 wrap="word",
                 bg=self.background_color,
                 fg=self.foreground_color,
                 insertbackground=self.insert_color,
                 selectbackground=self.select_background,
                 selectforeground=self.select_foreground,
                 font=(self.text_font, self.text_size),
                 relief="flat",
                 borderwidth=0,
                 padx=10,
                 pady=8,
                 state="normal")
    
            scrollbar = ttk.Scrollbar(frame, orient="vertical", command=terminal.yview)
            terminal.insert("end", self.default_text)
            terminal.configure(yscrollcommand=scrollbar.set, state=self.state)
    
            terminal.grid(row=0, column=0, sticky="nsew")
            scrollbar.grid(row=0, column=1, sticky="ns")
    
            frame.grid_rowconfigure(0, weight=1)
            frame.grid_columnconfigure(0, weight=1)

            frame.grid(row=0, column=0, sticky="nsew")
    
            return frame, terminal