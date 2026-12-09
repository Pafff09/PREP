import tkinter as tk
import ttkbootstrap as ttk
import cv2


class VideoPlayer(ttk.Frame):

    def __init__(self, parent, on_frame):
        super().__init__(parent, padding=(12, 8))

        self.on_frame = on_frame
        self.capture = None
        self.frame_count = 0
        self.fps = 25.0
        self.frame_index = 0
        self.is_playing = False
        self._after_id = None
        self._updating_slider = False

        self.position_var = tk.DoubleVar(value=0)

        ### Build Layout ###
        self._build_buttons()
        self._build_timeline()

        ### Bind space to Play/Pause ###
        self.bind_all("<space>", self.decide_play_pause)

    def _build_buttons(self):

        ### Play & Pause ###
        self.play_pause_button = ttk.Button(self, icon="play-fill",
                                      command=self.decide_play_pause,
                                      bootstyle="info-outline")
        self.play_pause_button.pack(side="left", padx=(0, 6))

        ### Return to start ###
        self.stop_button = ttk.Button(self, icon="skip-start-fill",
                                      command=self.stop,
                                      bootstyle="info-outline")
        self.stop_button.pack(side="left", padx=(0, 12))

    def _build_timeline(self):

        ### Counter ###
        self.counter = ttk.Label(
            self,
            text="00:00 / 00:00",
            bootstyle="inverse-dark",
            width=16,
            anchor="center",
        )
        self.counter.pack(side="right", padx=(12, 0))

        ### Timeline ###
        self.position_scale = ttk.Scale(
            self,
            from_=0,
            to=0,
            variable=self.position_var,
            command=self._slider_changed,
            bootstyle="default",
        )
        self.position_scale.pack(side="left", fill="x", expand=True)

    def load(self, video_path):
        
        self.pause()

        if self.capture is not None:
            self.capture.release()
            self.capture = None

        self.capture = cv2.VideoCapture(video_path)
        if not self.capture.isOpened():
            self.frame_count = 0
            self._update_counter()
            raise OSError(f"Could not open video: {video_path}")

        self.frame_count = max(
            1, int(self.capture.get(cv2.CAP_PROP_FRAME_COUNT))
        )
        fps = self.capture.get(cv2.CAP_PROP_FPS)
        self.fps = fps if fps > 0 else 25.0

        self.position_scale.configure(from_=0, to=self.frame_count - 1)
        self.frame_index = 0
        self._show_frame(0)

    def seek(self, frame_index):
        
        if self.capture is None:
            return

        frame_index = max(0, min(int(frame_index), self.frame_count - 1))
        self._show_frame(frame_index)

    ''' Decide if video should be played of paused, based on playing status '''
    def decide_play_pause(self, _event=None):
        if self.is_playing:
            self.pause()
        else:
            self.play()

    def play(self):

        if self.capture is None or self.is_playing:
            return
        
        self.play_pause_button.config(icon="pause-fill")

        self.is_playing = True
        self._play_next_frame()

    def pause(self):

        self.is_playing = False
        self.play_pause_button.config(icon="play-fill")

        if self._after_id is not None:
            self.after_cancel(self._after_id)
            self._after_id = None

    def stop(self):
        self.pause()

        if self.capture is not None:
            self._show_frame(0)

    def close(self):

        self.pause()

        if self.capture is not None:
            self.capture.release()
            self.capture = None

        try:
            self.unbind_all("<space>")
        except tk.TclError:
            pass

    def _slider_changed(self, value):
        if self._updating_slider or self.capture is None:
            return

        self.seek(int(round(float(value))))

    def _show_frame(self, frame_index):
        self.capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        success, frame = self.capture.read()

        if not success or frame is None:
            self.pause()
            return

        self.frame_index = frame_index

        self._updating_slider = True
        self.position_var.set(frame_index)
        self._updating_slider = False

        self._update_counter()
        self.on_frame(frame, frame_index)

    def _play_next_frame(self):

        if not self.is_playing:
            return

        next_index = self.frame_index + 1
        if next_index >= self.frame_count:
            self.pause()
            return

        self._show_frame(next_index)

        delay_ms = max(1, round(1000 / self.fps))
        self._after_id = self.after(delay_ms, self._play_next_frame)

    '''
    Format number of frames in the video to the time according to FPS
        # frames / FPS <=> # seconds // 60 <=> # minutes // 60 <=> # hours
    '''
    def _format_time(self, frame_index):
        seconds = int(frame_index / self.fps)
        minutes, seconds = divmod(seconds, 60)
        return f"{minutes:02}:{seconds:02}"

    def _update_counter(self):
        current = self._format_time(self.frame_index)
        end = self._format_time(max(0, self.frame_count - 1))
        self.counter.configure(text=f"{current} / {end}")
