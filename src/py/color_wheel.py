import math, colorsys

import tkinter as tk
import ttkbootstrap as ttk
from PIL import Image, ImageTk

class ColorWheel:
    def __init__(self, parent, size=300, on_color_change=None):

        self.parent = parent
        self.on_color_change = on_color_change

        ### Initial parameters ###
        self.color_rgb = (127, 127, 127)
        self._wheel_size = size
        self._wheel_radius = size // 2 - 2
        self._wheel_center = self._wheel_size / 2
        self._hue_radius = round(self._wheel_radius * 0.78)

        self.add_color_picker(size=size)

    def add_color_picker(self, size):

        self.color_canvas = tk.Canvas(
            self.parent,
            width=size,
            height=size,
            highlightthickness=0,
            cursor="crosshair",
        )
        self.color_canvas.grid(row=0, column=0)

        self._draw_color_wheel()
        self.color_marker = self.color_canvas.create_oval(
            0, 0, 0, 0, outline="black", width=2
        )

        self.color_canvas.bind("<Button-1>", self._pick_color_from_wheel)
        self.color_canvas.bind("<B1-Motion>", self._pick_color_from_wheel)

        # Separate grayscale strip
        self.gray_canvas = tk.Canvas(
            self.parent,
            width=24,
            height=size,
            highlightthickness=0,
            cursor="hand2",
        )
        self.gray_canvas.grid(row=0, column=1, padx=(8, 0))

        self._draw_gray_strip()
        self.gray_marker = self.gray_canvas.create_line(
            0, 0, 24, 0, fill="red", width=2
        )
        self.gray_canvas.bind("<Button-1>", self._pick_gray)
        self.gray_canvas.bind("<B1-Motion>", self._pick_gray)

        ### RGB entries and preview swatch Frame ###
        controls = tk.Frame(self.parent)
        controls.grid()

        self.color_vars = []
        self.color_entries = []

        ### Add the RGB entry values ###
        for pos, (channel, initial) in enumerate(zip(("R", "G", "B"), self.color_rgb)):
            tk.Label(controls, text=channel).grid(row=1, column=pos*2, padx=(5, 2))

            var = tk.StringVar(value=str(initial))
            entry = tk.Entry(controls, textvariable=var, width=4)
            entry.grid(row=1, column=pos*2+1, padx=(0, 5)) 
            entry.bind("<Return>", self._update_color_from_entries)
            entry.bind("<FocusOut>", self._update_color_from_entries)

            self.color_vars.append(var)
            self.color_entries.append(entry)

        ### Add the preview box for the picked color ###
        self.color_preview = tk.Canvas(
            controls, width=27, height=22, highlightthickness=1
        )
        self.color_preview.grid(row=1, column=6, padx=(5, 0))

        self._set_color_entries(self.color_rgb)
        self._update_color_preview()

    '''
    Draw color gradient for the wheel
    '''
    def _draw_color_wheel(self):
        size = self._wheel_size
        center = self._wheel_center
        radius = self._hue_radius

        pixels = []

        for y in range(size):
            for x in range(size):
                dx = x + 0.5 - center
                dy = center - (y + 0.5)
                distance = math.hypot(dx, dy)

                if distance <= radius:
                    hue = (math.atan2(dy, dx) / (2 * math.pi)) % 1.0
                    saturation = distance / radius
                    r, g, b = colorsys.hsv_to_rgb(hue, saturation, 1.0)
                    pixels.append((
                        round(r * 255),
                        round(g * 255),
                        round(b * 255),
                        255,
                    ))
                else:
                    pixels.append((0, 0, 0, 0))

        image = Image.new("RGBA", (size, size))
        image.putdata(pixels)

        # Keep a reference so Tkinter doesn't discard the image.
        self._wheel_image = ImageTk.PhotoImage(image)
        self.color_canvas.create_image(
            0, 0, anchor="nw", image=self._wheel_image
        )

    def _draw_gray_strip(self):

        width = 24
        height = self._wheel_size

        pixels = []
        for y in range(height):
            gray = round(255 * (1 - y / (height - 1)))
            pixels.extend([(gray, gray, gray)] * width)

        image = Image.new("RGB", (width, height))
        image.putdata(pixels)

        self._gray_image = ImageTk.PhotoImage(image)
        self.gray_canvas.create_image(
            0, 0, anchor="nw", image=self._gray_image
        )


    def _pick_gray(self, event):

        y = max(0, min(event.y, self._wheel_size - 1))
        gray = round(255 * (1 - y / (self._wheel_size - 1)))

        self.color_rgb = (gray, gray, gray)
        self._set_color_entries(self.color_rgb)
        self._update_color_preview()
        self.gray_canvas.coords(self.gray_marker, 0, y, 24, y)
        self._notify_color_changed()

    def _pick_color_from_wheel(self, event):

        dx = event.x - self._wheel_center
        dy = self._wheel_center - event.y
        distance = math.hypot(dx, dy)

        if distance > self._hue_radius:
            return

        # Select a hue and saturation from the inner disk
        hue = (math.atan2(dy, dx) / (2 * math.pi)) % 1.0
        saturation = distance / self._hue_radius
        r, g, b = colorsys.hsv_to_rgb(hue, saturation, 1.0)
        self.color_rgb = (round(r * 255), round(g * 255), round(b * 255))

        self._set_color_entries(self.color_rgb)
        self._update_color_preview()
        self._position_wheel_marker(event.x, event.y)
        self._notify_color_changed()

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

        # Position the marker for colors representable on the wheel
        r, g, b = (value / 255 for value in rgb)

        ### If gray, update in the graybar ###
        if r == g == b:
            y = (1 - r) * (self._wheel_size - 1)
            self.gray_canvas.coords(self.gray_marker, 0, y, 24, y)

        ### Else, update in the color wheel ###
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
        self._notify_color_changed()

    def _set_color_entries(self, rgb):

        for var, value in zip(self.color_vars, rgb):
            var.set(str(value))

    def _update_color_preview(self):

        r, g, b = self.color_rgb
        color = f"#{r:02x}{g:02x}{b:02x}"
        self.color_preview.configure(background=color)

        # Color scheme for FFMPEG
        self.mask_color = f"0x{r:02X}{g:02X}{b:02X}"

    def _notify_color_changed(self):
        if self.on_color_change:
            self.on_color_change(self.color_rgb)