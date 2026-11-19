import os
import shutil
import subprocess
import tempfile
import tkinter as tk
from collections import deque
from tkinter import filedialog, messagebox, ttk

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = None
    ImageTk = None

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    BaseTk = TkinterDnD.Tk
    DRAG_DROP_AVAILABLE = True
except ImportError:
    BaseTk = tk.Tk
    DRAG_DROP_AVAILABLE = False


APP_TITLE = "GoGrabFrame"

VIDEO_EXTENSIONS = {
    ".mp4",
    ".mov",
    ".mkv",
    ".avi",
    ".webm",
    ".m4v",
}


# ============================================================
# FFmpeg
# ============================================================

def find_ffmpeg():

    ffmpeg = shutil.which("ffmpeg")

    if ffmpeg:
        return ffmpeg

    script_dir = os.path.dirname(
        os.path.abspath(__file__)
    )

    local_ffmpeg = os.path.join(
        script_dir,
        "ffmpeg.exe"
    )

    if os.path.exists(local_ffmpeg):
        return local_ffmpeg

    return None


def windows_subprocess_options():

    options = {}

    if os.name == "nt":

        options["creationflags"] = (
            subprocess.CREATE_NO_WINDOW
        )

        startupinfo = subprocess.STARTUPINFO()

        startupinfo.dwFlags |= (
            subprocess.STARTF_USESHOWWINDOW
        )

        options["startupinfo"] = startupinfo

    return options


def run_ffmpeg(arguments):

    ffmpeg = find_ffmpeg()

    if not ffmpeg:

        raise RuntimeError(
            "FFMPEG // NOT FOUND\n\n"
            "Go!GrabFrame requires FFmpeg to process video.\n\n"
            "MIN // Install FFmpeg and make sure ffmpeg.exe "
            "is available in your Windows PATH.\n\n"
            "FULL // The portable build includes FFmpeg."
        )

    result = subprocess.run(
        [ffmpeg] + arguments,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        **windows_subprocess_options()
    )

    if result.returncode != 0:

        lines = result.stderr.strip().splitlines()

        useful = "\n".join(
            lines[-15:]
        )

        raise RuntimeError(
            "FFMPEG // PROCESS ERROR\n\n"
            + useful
        )

    return result


# ============================================================
# Frame extraction
# ============================================================

def extract_first_frame(video_path):

    base, _ = os.path.splitext(
        video_path
    )

    output = base + "_first.png"

    run_ffmpeg([
        "-y",
        "-i", video_path,
        "-map", "0:v:0",
        "-frames:v", "1",
        output,
    ])

    return output


def decode_end_of_video(video_path):
    """
    Decode roughly the final two seconds of video.

    FFmpeg writes actual decoded frames into a temporary folder.
    Python then determines the final frames from that sequence.
    """

    temp_dir = tempfile.mkdtemp(
        prefix="gograbframe_"
    )

    pattern = os.path.join(
        temp_dir,
        "frame_%09d.png"
    )

    try:

        run_ffmpeg([
            "-y",

            # Seek relative to end of file
            "-sseof", "-2",

            "-i", video_path,

            # Explicitly select first video stream
            "-map", "0:v:0",

            # Do not intentionally change frame rate
            "-fps_mode", "passthrough",

            pattern,
        ])

        frames = []

        for name in os.listdir(temp_dir):

            if (
                name.startswith("frame_")
                and name.lower().endswith(".png")
            ):
                frames.append(
                    os.path.join(
                        temp_dir,
                        name
                    )
                )

        # Numerical filename order reflects FFmpeg's
        # decoded output order.
        frames.sort()

        if len(frames) == 0:

            raise RuntimeError(
                "FFmpeg did not return any "
                "frames from the end of the video."
            )

        return temp_dir, frames

    except Exception:

        shutil.rmtree(
            temp_dir,
            ignore_errors=True
        )

        raise


def get_final_frames(video_path, count=4):

    temp_dir, frames = (
        decode_end_of_video(
            video_path
        )
    )

    # Keep only the final N decoded frames.
    final_frames = deque(
        frames,
        maxlen=count
    )

    return (
        temp_dir,
        list(final_frames)
    )


def extract_last_frame(video_path):

    temp_dir = None

    try:

        temp_dir, frames = (
            get_final_frames(
                video_path,
                count=1
            )
        )

        exact_last_frame = frames[-1]

        base, _ = os.path.splitext(
            video_path
        )

        output = base + "_last.png"

        shutil.copy2(
            exact_last_frame,
            output
        )

        return output

    finally:

        if temp_dir:

            shutil.rmtree(
                temp_dir,
                ignore_errors=True
            )


# ============================================================
# Application
# ============================================================

class GoGrabFrame(BaseTk):

    def __init__(self):

        super().__init__()

        self.title(APP_TITLE)

        self.geometry(
            "800x520"
        )

        self.minsize(
            650,
            430
        )

        self.video_files = []

        self.extract_first = (
            tk.BooleanVar(
                value=True
            )
        )

        self.extract_last = (
            tk.BooleanVar(
                value=True
            )
        )

        self.status_text = (
            tk.StringVar(
                value=(
                    "Drop video files here "
                    "or click Add Videos."
                )
            )
        )

        self.build_ui()


    # ========================================================
    # UI
    # ========================================================

    def build_ui(self):

        style = ttk.Style(self)

        style.configure(
            "AppTitle.TLabel",
            font=(
                "Segoe UI",
                20,
                "bold"
            )
        )

        main = ttk.Frame(
            self,
            padding=24
        )

        main.pack(
            fill="both",
            expand=True
        )

        # ----------------------------------------------------
        # Heading
        # ----------------------------------------------------

        ttk.Label(
            main,
            text="GoGrabFrame",
            style="AppTitle.TLabel"
        ).pack(
            anchor="w"
        )

        ttk.Label(
            main,
            text=(
                "Grab the beginning, ending, "
                "or perfect continuation frame "
                "from an AI-generated video."
            )
        ).pack(
            anchor="w",
            pady=(2, 18)
        )

        # ----------------------------------------------------
        # Drop area
        # ----------------------------------------------------

        drop_frame = ttk.Frame(
            main,
            padding=14,
            relief="ridge"
        )

        drop_frame.pack(
            fill="both",
            expand=True
        )

        ttk.Label(
            drop_frame,
            text="Drag & Drop Videos Here",
            font=(
                "Segoe UI",
                14,
                "bold"
            )
        ).pack(
            pady=(6, 8)
        )

        ttk.Button(
            drop_frame,
            text="Add Videos...",
            command=self.choose_videos
        ).pack(
            pady=(0, 10)
        )

        self.file_list = tk.Listbox(
            drop_frame,
            selectmode=tk.EXTENDED,
            height=10,
            font=(
                "Segoe UI",
                9
            )
        )

        self.file_list.pack(
            fill="both",
            expand=True
        )

        # ----------------------------------------------------
        # Drag and drop
        # ----------------------------------------------------

        if DRAG_DROP_AVAILABLE:

            self.file_list.drop_target_register(
                DND_FILES
            )

            self.file_list.dnd_bind(
                "<<Drop>>",
                self.drop_files
            )

        # ----------------------------------------------------
        # Bottom controls
        # ----------------------------------------------------

        controls = ttk.Frame(
            main
        )

        controls.pack(
            fill="x",
            pady=(14, 0)
        )

        ttk.Checkbutton(
            controls,
            text="First frame",
            variable=self.extract_first
        ).pack(
            side="left"
        )

        ttk.Checkbutton(
            controls,
            text="Last frame",
            variable=self.extract_last
        ).pack(
            side="left",
            padx=(15, 0)
        )

        ttk.Button(
            controls,
            text="Clear",
            command=self.clear_files
        ).pack(
            side="right"
        )

        ttk.Button(
            controls,
            text="Extract Frames",
            command=self.extract_frames
        ).pack(
            side="right",
            padx=8
        )

        ttk.Button(
            controls,
            text="Preview Last 4",
            command=self.preview_last_four
        ).pack(
            side="right",
            padx=8
        )

        ttk.Label(
            main,
            textvariable=self.status_text
        ).pack(
            anchor="w",
            pady=(12, 0)
        )


    # ========================================================
    # Files
    # ========================================================

    def choose_videos(self):

        files = filedialog.askopenfilenames(
            title="Choose video files",
            filetypes=[
                (
                    "Video Files",
                    "*.mp4 *.mov *.mkv "
                    "*.avi *.webm *.m4v"
                ),
                (
                    "All Files",
                    "*.*"
                ),
            ],
        )

        self.add_files(
            files
        )


    def drop_files(
        self,
        event
    ):

        files = self.tk.splitlist(
            event.data
        )

        self.add_files(
            files
        )


    def add_files(
        self,
        files
    ):

        added = 0

        for path in files:

            path = os.path.abspath(
                path
            )

            extension = (
                os.path.splitext(
                    path
                )[1].lower()
            )

            if (
                os.path.isfile(path)
                and extension in VIDEO_EXTENSIONS
                and path not in self.video_files
            ):

                self.video_files.append(
                    path
                )

                self.file_list.insert(
                    tk.END,
                    path
                )

                added += 1

        if added:

            self.status_text.set(
                f"{len(self.video_files)} "
                "video(s) ready."
            )


    def clear_files(self):

        self.video_files.clear()

        self.file_list.delete(
            0,
            tk.END
        )

        self.status_text.set(
            "Drop video files here "
            "or click Add Videos."
        )


    def get_selected_video(self):

        if not self.video_files:
            return None

        selection = (
            self.file_list.curselection()
        )

        if selection:

            return self.video_files[
                selection[0]
            ]

        return self.video_files[0]


    # ========================================================
    # Extract first/last
    # ========================================================

    def extract_frames(self):

        if not self.video_files:

            messagebox.showinfo(
                APP_TITLE,
                "Add at least one video first."
            )

            return

        if (
            not self.extract_first.get()
            and
            not self.extract_last.get()
        ):

            messagebox.showinfo(
                APP_TITLE,
                (
                    "Select First frame "
                    "and/or Last frame."
                )
            )

            return

        success = 0
        errors = []

        self.config(
            cursor="watch"
        )

        try:

            total = len(
                self.video_files
            )

            for index, video in enumerate(
                self.video_files,
                start=1
            ):

                filename = (
                    os.path.basename(
                        video
                    )
                )

                self.status_text.set(
                    f"Processing "
                    f"{index}/{total}: "
                    f"{filename}"
                )

                self.update_idletasks()

                try:

                    if self.extract_first.get():

                        extract_first_frame(
                            video
                        )

                    if self.extract_last.get():

                        extract_last_frame(
                            video
                        )

                    success += 1

                except Exception as error:

                    errors.append(
                        f"{filename}\n\n"
                        f"{error}"
                    )

        finally:

            self.config(
                cursor=""
            )

        if errors:

            self.status_text.set(
                f"Finished with "
                f"{len(errors)} error(s)."
            )

            messagebox.showerror(
                APP_TITLE,
                "\n\n".join(
                    errors[:3]
                )
            )

        else:

            self.status_text.set(
                f"Done. Processed "
                f"{success} video(s)."
            )

            messagebox.showinfo(
                APP_TITLE,
                (
                    "Done!\n\n"
                    "Frames were saved "
                    "beside the source video."
                )
            )


    # ========================================================
    # Last Four
    # ========================================================

    def preview_last_four(self):

        video = (
            self.get_selected_video()
        )

        if not video:

            messagebox.showinfo(
                APP_TITLE,
                "Add a video first."
            )

            return

        if (
            Image is None
            or
            ImageTk is None
        ):

            messagebox.showerror(
                APP_TITLE,
                (
                    "Pillow is required "
                    "for previews.\n\n"
                    "Run:\n"
                    "pip install Pillow"
                )
            )

            return

        self.status_text.set(
            "Reading final four "
            "video frames..."
        )

        self.update_idletasks()

        try:

            temp_dir, frames = (
                get_final_frames(
                    video,
                    count=4
                )
            )

            self.show_preview_window(
                video,
                temp_dir,
                frames
            )

            self.status_text.set(
                "Final four frames ready."
            )

        except Exception as error:

            self.status_text.set(
                "Preview failed."
            )

            messagebox.showerror(
                APP_TITLE,
                str(error)
            )


    # ========================================================
    # Preview Window
    # ========================================================

    def show_preview_window(
        self,
        video,
        temp_dir,
        frames
    ):

        preview = tk.Toplevel(
            self
        )

        preview.title(
            "GoGrabFrame - "
            "Choose Continuation Frame"
        )

        preview.geometry(
            "1120x460"
        )

        preview.minsize(
            750,
            370
        )

        preview.selected_frame = None

        # Prevent Tkinter from garbage
        # collecting our images.
        preview.photos = []

        # ----------------------------------------------------
        # Heading
        # ----------------------------------------------------

        ttk.Label(
            preview,
            text=(
                "Choose the best "
                "continuation frame"
            ),
            font=(
                "Segoe UI",
                16,
                "bold"
            )
        ).pack(
            pady=(16, 4)
        )

        ttk.Label(
            preview,
            text=os.path.basename(
                video
            )
        ).pack(
            pady=(0, 12)
        )

        # ----------------------------------------------------
        # Frame row
        # ----------------------------------------------------

        frame_row = ttk.Frame(
            preview,
            padding=8
        )

        frame_row.pack(
            fill="both",
            expand=True
        )

        labels = []

        frame_count = len(
            frames
        )

        for index in range(
            frame_count
        ):

            distance_from_end = (
                frame_count
                - index
                - 1
            )

            if distance_from_end == 0:

                labels.append(
                    "LAST"
                )

            else:

                labels.append(
                    f"LAST -{distance_from_end}"
                )

        frame_buttons = []

        info_text = tk.StringVar(
            value=(
                "Click the frame you want "
                "to use for the next AI clip."
            )
        )

        # ----------------------------------------------------
        # Selection
        # ----------------------------------------------------

        def choose_frame(
            path,
            label,
            button
        ):

            preview.selected_frame = (
                path
            )

            for existing_button in (
                frame_buttons
            ):

                existing_button.configure(
                    relief="flat",
                    bd=3
                )

            button.configure(
                relief="sunken",
                bd=3
            )

            info_text.set(
                f"Selected: {label}"
            )

            save_button.state(
                ["!disabled"]
            )

        # ----------------------------------------------------
        # Create thumbnails
        # ----------------------------------------------------

        for index, frame_path in enumerate(
            frames
        ):

            cell = ttk.Frame(
                frame_row
            )

            cell.pack(
                side="left",
                fill="both",
                expand=True,
                padx=6
            )

            ttk.Label(
                cell,
                text=labels[index],
                font=(
                    "Segoe UI",
                    10,
                    "bold"
                )
            ).pack()

            image = Image.open(
                frame_path
            )

            image.thumbnail(
                (250, 240)
            )

            photo = ImageTk.PhotoImage(
                image.copy()
            )

            preview.photos.append(
                photo
            )

            button = tk.Button(
                cell,
                image=photo,
                relief="flat",
                bd=3
            )

            button.configure(
                command=lambda
                p=frame_path,
                l=labels[index],
                b=button:
                choose_frame(
                    p,
                    l,
                    b
                )
            )

            button.pack(
                pady=6
            )

            frame_buttons.append(
                button
            )

        # ----------------------------------------------------
        # Bottom area
        # ----------------------------------------------------

        bottom = ttk.Frame(
            preview,
            padding=14
        )

        bottom.pack(
            fill="x"
        )

        ttk.Label(
            bottom,
            textvariable=info_text
        ).pack(
            side="left"
        )

        # ----------------------------------------------------
        # Save continuation
        # ----------------------------------------------------

        def save_continue():

            if not preview.selected_frame:
                return

            base, _ = (
                os.path.splitext(
                    video
                )
            )

            output = (
                base
                + "_CONTINUE.png"
            )

            shutil.copy2(
                preview.selected_frame,
                output
            )

            info_text.set(
                "Saved: "
                + os.path.basename(
                    output
                )
            )

            self.status_text.set(
                "Continuation frame saved: "
                + os.path.basename(
                    output
                )
            )

        save_button = ttk.Button(
            bottom,
            text="Save as CONTINUE.png",
            command=save_continue
        )

        save_button.pack(
            side="right"
        )

        save_button.state(
            ["disabled"]
        )

        # ----------------------------------------------------
        # Cleanup temp frames
        # ----------------------------------------------------

        def close_preview():

            shutil.rmtree(
                temp_dir,
                ignore_errors=True
            )

            preview.destroy()

        preview.protocol(
            "WM_DELETE_WINDOW",
            close_preview
        )


# ============================================================
# Start
# ============================================================

if __name__ == "__main__":

    app = GoGrabFrame()

    app.mainloop()