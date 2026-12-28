# Go!GrabFrame

**VIDEO FRAME UTILITY // AI CONTINUATION TOOL**

Go!GrabFrame is a small Windows utility for pulling useful still frames from video, especially short AI-generated clips that you want to continue into another generation.

<img width="902" height="732" alt="image" src="https://raw.githubusercontent.com/djskydotcom/fatuitio-apps/refs/heads/main/GoGrabFrame.jpg" />


The basic workflow is simple:

`AI VIDEO >> LAST FRAMES >> SELECT >> CONTINUE`

Drop in a video, inspect the final four frames, choose the cleanest continuation point, and save it as a PNG for use as the starting/reference image for the next clip.

---

## FEATURES // CORE

- Drag-and-drop video loading
- Batch video loading
- Extract the first frame as PNG
- Extract the actual last frame as PNG
- Preview the final four decoded frames
- Select the best continuation frame visually
- Save the selected frame as `_CONTINUE.png`
- Light and dark themes
- Pastel, technical Go! interface
- FFmpeg-based video decoding

Supported inputs include:

`MP4 / MOV / MKV / AVI / WEBM / M4V`

---

## OUTPUT // FILES

For a source video named:

`scene_014.mp4`

Go!GrabFrame can create:

`scene_014_first.png`

`scene_014_last.png`

`scene_014_CONTINUE.png`

Output images are saved beside the source video.

---

## LAST 4 // CONTINUATION

Select a video and click:

`[ LAST 4 >> ]`

Go!GrabFrame displays the four final decoded frames:

- `FRAME // -03`
- `FRAME // -02`
- `FRAME // -01`
- `FRAME // END`

Click the cleanest frame and then:

`[ SAVE >> CONTINUE ]`

This creates the `_CONTINUE.png` image for the next AI-video generation.

---

## THEME // UI

Go!GrabFrame uses a small visual language inspired by older technical utilities and early web/software interfaces:

- `Go!` application naming
- Monospace technical labels
- `//` section markers
- `[ CONTROL ]` style buttons
- Thin pastel-colored divider lines
- Warm light mode
- Charcoal/navy dark mode

Use `DARK // ON/OFF` in the upper-right corner to switch themes.

---

## RUN // SOURCE

Requirements:

- Python 3
- FFmpeg
- Pillow
- tkinterdnd2

Install the Python dependencies:

```powershell
pip install Pillow tkinterdnd2
```

Start the application:

```powershell
python GoGrabFrame_themed.py
```

FFmpeg must either be available in the Windows PATH or be available to the packaged application.

---

## BUILD // MIN

The MIN build does not bundle FFmpeg. It expects `ffmpeg.exe` to already be available on the computer.

```powershell
python -m PyInstaller --onefile --windowed --name "Go!GrabFrame-min" GoGrabFrame_themed.py
```

The resulting executable is placed under:

`dist\Go!GrabFrame-min.exe`

### MIN // REQUIREMENTS

- No Python installation required after packaging
- FFmpeg must be installed and available in PATH

If FFmpeg cannot be found, Go!GrabFrame reports `FFMPEG // NOT FOUND`.

---

## BUILD // FULL

The FULL edition is intended to bundle FFmpeg with Go!GrabFrame so the application can be moved to a Windows computer without separately installing FFmpeg.

The application code must locate the bundled `ffmpeg.exe` at runtime, and the PyInstaller build must include that binary.

Keep the FULL and MIN builds separate so the lightweight version remains available for machines that already have FFmpeg.

---

## PROJECT // FILES

Typical project layout:

```text
GoGrabFrame\
  GoGrabFrame_themed.py
  README.md
  requirements.txt
  build\
  dist\
```

PyInstaller may also create a `.spec` file during packaging.

---

## DESIGN // PHILOSOPHY

Go!GrabFrame is intentionally small.

It exists to solve one annoying workflow problem quickly rather than becoming a full video editor.

`DROP >> GRAB >> SELECT >> GO!`
