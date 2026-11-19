import os
import shutil
import subprocess
import tempfile
import tkinter as tk
from collections import deque
from tkinter import filedialog, messagebox, ttk

try:
    from PIL import Image, ImageFilter, ImageTk
except ImportError:
    Image = ImageFilter = ImageTk = None

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    BaseTk, DRAG_DROP_AVAILABLE = TkinterDnD.Tk, True
except ImportError:
    BaseTk, DRAG_DROP_AVAILABLE = tk.Tk, False


APP_TITLE = 'Go!GrabFrame'
VIDEO_EXTENSIONS = {'.mp4', '.mov', '.mkv', '.avi', '.webm', '.m4v'}
THEMES = {
    'light': {
        'bg': '#f7f3ea', 'panel': '#fffaf2', 'text': '#252733',
        'muted': '#6a6b78', 'cyan': '#65c7cf', 'pink': '#e9a2bd',
        'mint': '#8bc9ad', 'lav': '#aaa0d9', 'yellow': '#ddc768',
        'input': '#fffdf8', 'select': '#dff1ef'
    },
    'dark': {
        'bg': '#171a20', 'panel': '#1e222b', 'text': '#ece9df',
        'muted': '#9da5b3', 'cyan': '#65c7cf', 'pink': '#e9a2bd',
        'mint': '#8bc9ad', 'lav': '#aaa0d9', 'yellow': '#ddc768',
        'input': '#13161c', 'select': '#2a3a3e'
    }
}


def find_ffmpeg():
    path = shutil.which('ffmpeg')
    if path:
        return path
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ffmpeg.exe')
    return path if os.path.exists(path) else None


def spopts():
    if os.name != 'nt':
        return {}
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    return {
        'creationflags': subprocess.CREATE_NO_WINDOW,
        'startupinfo': startup
    }


def run_ffmpeg(args):
    executable = find_ffmpeg()
    if not executable:
        raise RuntimeError(
            'FFmpeg was not found. Install FFmpeg or place ffmpeg.exe '
            'beside Go!GrabFrame.'
        )
    result = subprocess.run(
        [executable] + args,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        **spopts()
    )
    if result.returncode:
        raise RuntimeError(
            'FFmpeg failed:\n\n' +
            '\n'.join(result.stderr.strip().splitlines()[-12:])
        )
    return result


def apply_ai_padding(source_path, output_path, percent, style):
    """Save an AI-safe copy while preserving the original canvas dimensions."""
    if percent <= 0:
        if os.path.abspath(source_path) != os.path.abspath(output_path):
            shutil.copy2(source_path, output_path)
        return output_path

    if Image is None:
        raise RuntimeError('Pillow is required for AI Padding. Run: pip install Pillow')

    with Image.open(source_path) as opened:
        image = opened.convert('RGB')
        width, height = image.size

        scale = max(0.01, 1.0 - (percent / 100.0))
        inner_width = max(1, round(width * scale))
        inner_height = max(1, round(height * scale))
        inner = image.resize((inner_width, inner_height), Image.Resampling.LANCZOS)

        if style == 'White':
            canvas = Image.new('RGB', (width, height), 'white')
        elif style == 'Blurred':
            # A softly enlarged copy supplies contextual pixels behind the reduced image.
            background = image.resize((width, height), Image.Resampling.LANCZOS)
            radius = max(8, round(min(width, height) * 0.025))
            canvas = background.filter(ImageFilter.GaussianBlur(radius=radius))
        else:
            canvas = Image.new('RGB', (width, height), 'black')

        x = (width - inner_width) // 2
        y = (height - inner_height) // 2
        canvas.paste(inner, (x, y))
        canvas.save(output_path, 'PNG')
    return output_path


def extract_first_frame(video, padding_percent=0.0, padding_style='Black'):
    output = os.path.splitext(video)[0] + '_first.png'
    if padding_percent <= 0:
        run_ffmpeg(['-y', '-i', video, '-map', '0:v:0', '-frames:v', '1', output])
        return output

    tempdir = tempfile.mkdtemp(prefix='gograbframe_first_')
    temporary = os.path.join(tempdir, 'first.png')
    try:
        run_ffmpeg(['-y', '-i', video, '-map', '0:v:0', '-frames:v', '1', temporary])
        return apply_ai_padding(temporary, output, padding_percent, padding_style)
    finally:
        shutil.rmtree(tempdir, ignore_errors=True)


def decode_end(video):
    directory = tempfile.mkdtemp(prefix='gograbframe_')
    pattern = os.path.join(directory, 'frame_%09d.png')
    try:
        run_ffmpeg([
            '-y', '-sseof', '-2', '-i', video, '-map', '0:v:0',
            '-fps_mode', 'passthrough', pattern
        ])
        frames = sorted(
            os.path.join(directory, name)
            for name in os.listdir(directory)
            if name.startswith('frame_') and name.endswith('.png')
        )
        if not frames:
            raise RuntimeError('No frames were returned from the end of the video.')
        return directory, frames
    except Exception:
        shutil.rmtree(directory, ignore_errors=True)
        raise


def get_final_frames(video, count=4):
    directory, frames = decode_end(video)
    return directory, list(deque(frames, maxlen=count))


def extract_last_frame(video, padding_percent=0.0, padding_style='Black'):
    directory = None
    try:
        directory, frames = get_final_frames(video, 1)
        output = os.path.splitext(video)[0] + '_last.png'
        return apply_ai_padding(
            frames[-1], output, padding_percent, padding_style
        )
    finally:
        if directory:
            shutil.rmtree(directory, ignore_errors=True)


class App(BaseTk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry('900x700')
        self.minsize(740, 650)

        self.files = []
        self.first = tk.BooleanVar(value=True)
        self.last = tk.BooleanVar(value=True)
        self.dark = tk.BooleanVar(value=True)

        self.padding_choice = tk.StringVar(value='Off')
        self.padding_style = tk.StringVar(value='Black')
        self.custom_padding = tk.StringVar(value='5.0')

        self.status = tk.StringVar(value='READY // DROP OR ADD A VIDEO')
        self.widgets = []
        self.lines = []
        self.preview_windows = []

        self.build()
        self.apply_theme()
        self.update_padding_controls()

    def add_line(self, parent, color_key):
        line = tk.Frame(parent, height=1)
        line.pack(fill='x', pady=(4, 10))
        self.lines.append((line, color_key))
        return line

    def section_label(self, parent, text, color):
        row = tk.Frame(parent)
        row.pack(fill='x', pady=(10, 0))
        self.widgets.append((row, 'panel'))
        label = tk.Label(row, text=text, font=('Consolas', 9, 'bold'), anchor='w')
        label.pack(side='left')
        self.widgets.append((label, 'text'))
        self.add_line(parent, color)

    def build(self):
        root = tk.Frame(self, padx=24, pady=20)
        root.pack(fill='both', expand=True)
        self.widgets.append((root, 'bg'))

        head = tk.Frame(root)
        head.pack(fill='x')
        self.widgets.append((head, 'bg'))

        title = tk.Label(head, text='Go!GrabFrame', font=('Segoe UI', 25, 'bold'))
        title.pack(side='left')
        self.widgets.append((title, 'text'))

        tag = tk.Label(
            head,
            text='  VIDEO FRAME UTILITY // AI CONTINUATION',
            font=('Consolas', 9)
        )
        tag.pack(side='left', anchor='s', pady=(0, 5))
        self.widgets.append((tag, 'muted'))

        self.toggle = tk.Button(
            head, text='DARK // ON', command=self.toggle_theme,
            font=('Consolas', 9, 'bold'), bd=1, padx=10, pady=4
        )
        self.toggle.pack(side='right')

        self.section_label(root, 'SOURCE // VIDEO', 'cyan')
        panel = tk.Frame(root, padx=12, pady=10, highlightthickness=1)
        panel.pack(fill='both', expand=True)
        self.widgets.append((panel, 'panel'))

        drop = tk.Label(
            panel,
            text='DROP VIDEO HERE  >>  MP4 / MOV / MKV / AVI / WEBM / M4V',
            font=('Consolas', 10, 'bold')
        )
        drop.pack(anchor='w', pady=(0, 8))
        self.widgets.append((drop, 'text'))

        self.listbox = tk.Listbox(
            panel, height=8, font=('Consolas', 9), bd=0,
            highlightthickness=1, selectmode=tk.EXTENDED
        )
        self.listbox.pack(fill='both', expand=True)
        if DRAG_DROP_AVAILABLE:
            self.listbox.drop_target_register(DND_FILES)
            self.listbox.dnd_bind(
                '<<Drop>>',
                lambda event: self.add_files(self.tk.splitlist(event.data))
            )

        add = tk.Button(
            panel, text='[ + ADD VIDEOS ]', command=self.choose,
            font=('Consolas', 9, 'bold'), bd=1
        )
        add.pack(anchor='e', pady=(8, 0))
        self.widgets.append((add, 'button'))

        self.section_label(root, 'OUTPUT // FRAME', 'pink')
        opts = tk.Frame(root)
        opts.pack(fill='x')
        self.widgets.append((opts, 'bg'))

        first = tk.Checkbutton(
            opts, text='FIRST FRAME', variable=self.first, font=('Consolas', 9)
        )
        first.pack(side='left')
        self.widgets.append((first, 'check'))

        last = tk.Checkbutton(
            opts, text='LAST FRAME', variable=self.last, font=('Consolas', 9)
        )
        last.pack(side='left', padx=15)
        self.widgets.append((last, 'check'))

        for text, command, color in [
            ('[ EXTRACT ]', self.extract, 'mint'),
            ('[ LAST 4 >> ]', self.preview, 'lav'),
            ('[ CLEAR ]', self.clear, 'yellow')
        ]:
            button = tk.Button(
                opts, text=text, command=command, font=('Consolas', 9, 'bold'),
                bd=1, padx=10, pady=4
            )
            button.pack(side='right', padx=(6, 0))
            self.widgets.append((button, color))

        self.section_label(root, 'AI PADDING // SAFE FRAME', 'lav')
        padding_panel = tk.Frame(root, padx=12, pady=10, highlightthickness=1)
        padding_panel.pack(fill='x')
        self.widgets.append((padding_panel, 'panel'))

        padding_row = tk.Frame(padding_panel)
        padding_row.pack(fill='x')
        self.widgets.append((padding_row, 'panel'))

        padding_label = tk.Label(
            padding_row, text='AI PADDING', width=15, anchor='w',
            font=('Consolas', 9, 'bold')
        )
        padding_label.pack(side='left')
        self.widgets.append((padding_label, 'text'))

        for value in ('Off', '2.5%', '5%', '7.5%', 'Custom%'):
            radio = tk.Radiobutton(
                padding_row, text=value, value=value, variable=self.padding_choice,
                command=self.update_padding_controls, font=('Consolas', 9)
            )
            radio.pack(side='left', padx=(0, 8))
            self.widgets.append((radio, 'check'))

        self.custom_entry = tk.Entry(
            padding_row, textvariable=self.custom_padding, width=6,
            justify='center', font=('Consolas', 9), state='disabled'
        )
        self.custom_entry.pack(side='left', padx=(2, 2))
        self.widgets.append((self.custom_entry, 'entry'))

        percent_label = tk.Label(padding_row, text='%', font=('Consolas', 9))
        percent_label.pack(side='left')
        self.widgets.append((percent_label, 'text'))

        style_row = tk.Frame(padding_panel)
        style_row.pack(fill='x', pady=(9, 0))
        self.widgets.append((style_row, 'panel'))

        style_label = tk.Label(
            style_row, text='PADDING STYLE', width=15, anchor='w',
            font=('Consolas', 9, 'bold')
        )
        style_label.pack(side='left')
        self.widgets.append((style_label, 'text'))

        self.style_radios = []
        for value in ('Black', 'White', 'Blurred'):
            radio = tk.Radiobutton(
                style_row, text=value, value=value, variable=self.padding_style,
                font=('Consolas', 9)
            )
            radio.pack(side='left', padx=(0, 12))
            self.widgets.append((radio, 'check'))
            self.style_radios.append(radio)

        note = tk.Label(
            padding_panel,
            text='Keeps the original canvas size and scales the extracted frame inward.',
            font=('Consolas', 8), anchor='w'
        )
        note.pack(fill='x', pady=(8, 0))
        self.widgets.append((note, 'muted_panel'))

        self.section_label(root, 'STATUS // SYSTEM', 'mint')
        status = tk.Label(
            root, textvariable=self.status, font=('Consolas', 9), anchor='w'
        )
        status.pack(fill='x')
        self.widgets.append((status, 'muted'))

    def apply_theme(self):
        theme = THEMES['dark' if self.dark.get() else 'light']
        self.configure(bg=theme['bg'])
        for widget, role in self.widgets:
            try:
                if role in ('bg', 'panel'):
                    widget.configure(bg=theme[role])
                elif role == 'text':
                    background = theme['panel'] if isinstance(widget, tk.Label) else theme['bg']
                    widget.configure(bg=background, fg=theme['text'])
                elif role == 'muted':
                    widget.configure(bg=theme['bg'], fg=theme['muted'])
                elif role == 'muted_panel':
                    widget.configure(bg=theme['panel'], fg=theme['muted'])
                elif role == 'button':
                    widget.configure(
                        bg=theme['panel'], fg=theme['text'],
                        activebackground=theme['select'], activeforeground=theme['text'],
                        highlightbackground=theme['cyan']
                    )
                elif role == 'check':
                    widget.configure(
                        bg=theme['panel'] if widget.master.cget('bg') == theme['panel'] else theme['bg'],
                        fg=theme['text'], selectcolor=theme['input'],
                        activebackground=theme['panel'] if widget.master.cget('bg') == theme['panel'] else theme['bg'],
                        activeforeground=theme['text']
                    )
                elif role == 'entry':
                    widget.configure(
                        bg=theme['input'], fg=theme['text'], insertbackground=theme['text'],
                        disabledbackground=theme['panel'], disabledforeground=theme['muted']
                    )
                else:
                    widget.configure(
                        bg=theme['panel'], fg=theme[role],
                        activebackground=theme['select'], activeforeground=theme['text']
                    )
            except tk.TclError:
                pass

        for widget, key in self.lines:
            widget.configure(bg=theme[key])

        self.listbox.configure(
            bg=theme['input'], fg=theme['text'],
            selectbackground=theme['select'], selectforeground=theme['text'],
            highlightbackground=theme['cyan'], highlightcolor=theme['cyan']
        )
        self.toggle.configure(
            text='DARK // ON' if self.dark.get() else 'DARK // OFF',
            bg=theme['panel'], fg=theme['text'],
            activebackground=theme['select'], activeforeground=theme['text']
        )
        for preview in list(self.preview_windows):
            if preview.winfo_exists():
                self.theme_preview(preview, theme)

    def update_padding_controls(self):
        custom_enabled = self.padding_choice.get() == 'Custom%'
        self.custom_entry.configure(state='normal' if custom_enabled else 'disabled')
        style_state = 'normal' if self.padding_choice.get() != 'Off' else 'disabled'
        for radio in self.style_radios:
            radio.configure(state=style_state)

    def get_padding_settings(self):
        choice = self.padding_choice.get()
        if choice == 'Off':
            return 0.0, self.padding_style.get()
        if choice == 'Custom%':
            try:
                percent = float(self.custom_padding.get().strip())
            except ValueError:
                raise ValueError('Custom AI Padding must be a number.')
            if percent <= 0 or percent >= 50:
                raise ValueError('Custom AI Padding must be greater than 0 and less than 50.')
            return percent, self.padding_style.get()
        return float(choice.rstrip('%')), self.padding_style.get()

    def toggle_theme(self):
        self.dark.set(not self.dark.get())
        self.apply_theme()

    def choose(self):
        self.add_files(filedialog.askopenfilenames(filetypes=[
            ('Video files', '*.mp4 *.mov *.mkv *.avi *.webm *.m4v'),
            ('All files', '*.*')
        ]))

    def add_files(self, paths):
        for path in paths:
            path = os.path.abspath(path)
            if (
                os.path.isfile(path)
                and os.path.splitext(path)[1].lower() in VIDEO_EXTENSIONS
                and path not in self.files
            ):
                self.files.append(path)
                self.listbox.insert(tk.END, path)
        self.status.set(f'READY // {len(self.files)} VIDEO(S) LOADED')

    def clear(self):
        self.files.clear()
        self.listbox.delete(0, tk.END)
        self.status.set('READY // DROP OR ADD A VIDEO')

    def selected(self):
        if not self.files:
            return None
        selection = self.listbox.curselection()
        return self.files[selection[0]] if selection else self.files[0]

    def extract(self):
        if not self.files:
            return messagebox.showinfo(APP_TITLE, 'Add at least one video first.')
        if not self.first.get() and not self.last.get():
            return messagebox.showinfo(
                APP_TITLE, 'Select FIRST FRAME and/or LAST FRAME.'
            )
        try:
            padding_percent, padding_style = self.get_padding_settings()
            self.config(cursor='watch')
            for index, video in enumerate(self.files, 1):
                self.status.set(
                    f'PROCESSING // {index}/{len(self.files)} // '
                    f'{os.path.basename(video)}'
                )
                self.update_idletasks()
                if self.first.get():
                    extract_first_frame(video, padding_percent, padding_style)
                if self.last.get():
                    extract_last_frame(video, padding_percent, padding_style)
            suffix = (
                ' // NO PADDING' if padding_percent == 0
                else f' // {padding_percent:g}% {padding_style.upper()}'
            )
            self.status.set(
                f'COMPLETE // {len(self.files)} VIDEO(S) PROCESSED{suffix}'
            )
            messagebox.showinfo(
                APP_TITLE, 'Done. Frames were saved beside the source video.'
            )
        except Exception as error:
            self.status.set('ERROR // EXTRACTION')
            messagebox.showerror(APP_TITLE, str(error))
        finally:
            self.config(cursor='')

    def preview(self):
        video = self.selected()
        if not video:
            return messagebox.showinfo(APP_TITLE, 'Add a video first.')
        if Image is None:
            return messagebox.showerror(
                APP_TITLE, 'Pillow is required. Run: pip install Pillow'
            )
        try:
            self.status.set('READING // FINAL FOUR FRAMES')
            self.update_idletasks()
            directory, frames = get_final_frames(video, 4)
            self.show_preview(video, directory, frames)
            self.status.set('READY // FINAL FOUR FRAMES')
        except Exception as error:
            self.status.set('ERROR // PREVIEW')
            messagebox.showerror(APP_TITLE, str(error))

    def show_preview(self, video, tempdir, frames):
        preview = tk.Toplevel(self)
        preview.title('Go!GrabFrame // FRAME SELECT')
        preview.geometry('1120x470')
        preview.minsize(760, 380)
        preview.photos = []
        preview.selected = None
        preview.tempdir = tempdir
        self.preview_windows.append(preview)

        outer = tk.Frame(preview, padx=18, pady=16, name='outer')
        outer.pack(fill='both', expand=True)
        heading = tk.Label(
            outer, text='CONTINUATION // SELECT FRAME',
            font=('Consolas', 14, 'bold'), name='head'
        )
        heading.pack(anchor='w')
        subtitle = tk.Label(
            outer, text=os.path.basename(video), font=('Consolas', 9), name='sub'
        )
        subtitle.pack(anchor='w', pady=(2, 8))
        line = tk.Frame(outer, height=1, name='line')
        line.pack(fill='x', pady=(0, 12))
        row = tk.Frame(outer, name='row')
        row.pack(fill='both', expand=True)

        info = tk.StringVar(value='SELECT // click the cleanest continuation frame')
        buttons = []

        def choose_frame(path, label, button):
            preview.selected = path
            for item in buttons:
                item.configure(highlightthickness=1)
            button.configure(highlightthickness=3)
            info.set('SELECTED // ' + label)
            save.configure(state='normal')

        count = len(frames)
        for index, path in enumerate(frames):
            label = 'FRAME // END' if index == count - 1 else f'FRAME // -{count-index-1:02d}'
            cell = tk.Frame(row, name=f'cell{index}')
            cell.pack(side='left', fill='both', expand=True, padx=5)
            frame_label = tk.Label(
                cell, text=label, font=('Consolas', 9, 'bold'),
                name=f'label{index}'
            )
            frame_label.pack(anchor='w')
            with Image.open(path) as opened:
                image = opened.copy()
            image.thumbnail((250, 245))
            photo = ImageTk.PhotoImage(image)
            preview.photos.append(photo)
            button = tk.Button(
                cell, image=photo, bd=0, highlightthickness=1,
                name=f'img{index}'
            )
            button.configure(
                command=lambda p=path, l=label, b=button: choose_frame(p, l, b)
            )
            button.pack(pady=7)
            buttons.append(button)

        bottom = tk.Frame(outer, name='bottom')
        bottom.pack(fill='x', pady=(10, 0))
        info_label = tk.Label(
            bottom, textvariable=info, font=('Consolas', 9), name='info'
        )
        info_label.pack(side='left')

        def save_selected():
            if not preview.selected:
                return
            try:
                padding_percent, padding_style = self.get_padding_settings()
                output = os.path.splitext(video)[0] + '_CONTINUE.png'
                apply_ai_padding(
                    preview.selected, output, padding_percent, padding_style
                )
                info.set('SAVED // ' + os.path.basename(output))
                self.status.set('SAVED // ' + os.path.basename(output))
            except Exception as error:
                messagebox.showerror(APP_TITLE, str(error))

        save = tk.Button(
            bottom, text='[ SAVE >> CONTINUE ]', command=save_selected,
            state='disabled', font=('Consolas', 9, 'bold'), name='save'
        )
        save.pack(side='right')

        def close():
            shutil.rmtree(tempdir, ignore_errors=True)
            if preview in self.preview_windows:
                self.preview_windows.remove(preview)
            preview.destroy()

        preview.protocol('WM_DELETE_WINDOW', close)
        self.theme_preview(
            preview, THEMES['dark' if self.dark.get() else 'light']
        )

    def theme_preview(self, preview, theme):
        try:
            preview.configure(bg=theme['bg'])
            outer = preview.nametowidget('outer')
            outer.configure(bg=theme['bg'])
            preview.nametowidget('outer.head').configure(
                bg=theme['bg'], fg=theme['text']
            )
            preview.nametowidget('outer.sub').configure(
                bg=theme['bg'], fg=theme['muted']
            )
            preview.nametowidget('outer.line').configure(bg=theme['pink'])
            row = preview.nametowidget('outer.row')
            row.configure(bg=theme['bg'])
            colors = ['cyan', 'pink', 'lav', 'mint']
            for index in range(4):
                try:
                    cell = preview.nametowidget(f'outer.row.cell{index}')
                    cell.configure(bg=theme['panel'])
                    preview.nametowidget(
                        f'outer.row.cell{index}.label{index}'
                    ).configure(bg=theme['panel'], fg=theme[colors[index]])
                    preview.nametowidget(
                        f'outer.row.cell{index}.img{index}'
                    ).configure(
                        bg=theme['panel'], activebackground=theme['panel'],
                        highlightbackground=theme[colors[index]],
                        highlightcolor=theme[colors[index]]
                    )
                except tk.TclError:
                    pass
            bottom = preview.nametowidget('outer.bottom')
            bottom.configure(bg=theme['bg'])
            preview.nametowidget('outer.bottom.info').configure(
                bg=theme['bg'], fg=theme['muted']
            )
            preview.nametowidget('outer.bottom.save').configure(
                bg=theme['panel'], fg=theme['text'],
                activebackground=theme['select'], activeforeground=theme['text']
            )
        except tk.TclError:
            pass


if __name__ == '__main__':
    App().mainloop()
