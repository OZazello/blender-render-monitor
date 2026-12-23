# Render Monitor Free

[Download 0.10.20 for Blender](https://github.com/OZazello/blender-render-monitor/releases/download/v0.10.20/RenderMonitor-Free-0.10.20.zip) · [Controls](CONTROLS.en.md) · [Русский](README.ru.md)

Track a still or an animation in a separate Blender window. See which frames took longest, check the estimated finish time and inspect a completed frame without leaving the graph. Collapse the window to a draggable strip while you work.

![Expanded monitor showing frame progress, sequence progress and frame durations](docs/images/expanded.png)

## Install

This pre-release targets **Blender 5.2.5 LTS on Windows 11**. Tested with Cycles and Eevee.

1. Download the add-on ZIP linked above. Leave it zipped.
2. In Blender, open **Edit → Preferences → Add-ons** and choose **Install from Disk** from the menu.
3. Select the ZIP and enable **Render Monitor**.

Press **F12** for a still or **Ctrl+F12** for an animation. The monitor opens automatically. Use **Render → Render Monitor** to open it before starting or bring it back.

## New in Free since 0.9.2

- Check the project, scene, engine, output filename pattern and frame range before rendering. The output path stays visible during rendering.
- Drag either end of the bar below the graph to zoom. Drag its middle to scroll through a long sequence.
- Follow the timeline frame with the red line. Yellow highlights the frame being rendered.
- Use **Render Current Frame** to render a still. **Shift+click** repeats the last regular render, including an animation.

![Ready view with the output pattern and an empty graph](docs/images/ready.png)

## Read the graph

Each column represents a frame. Toggle **Show preparation** to include or exclude the time before the first sampling update. The dotted grid helps compare durations. Hover over a completed frame to inspect it.

![Frame durations and the navigation bar](docs/images/frame-times.png)

Compare RGB and alpha or browse EXR channels with the mouse wheel. Use **Render Result** for the full image.

![Frame preview and channel controls](docs/images/preview-channels.png)

## Keep progress in sight

Click the far-right arrow to collapse the monitor. Drag the dots on the left to reposition it. Pin the strip above other windows or turn on a completion sound.

![Compact render monitor](docs/images/compact.png)

**Continue Render** resumes an interrupted image sequence in the same session. **JSON** exports timing data manually. See the [controls guide](CONTROLS.en.md) for resume conditions, preview limits and preferences.

## Build from source

Run `python build.py` in the repository root to package the Free add-on as an installable ZIP.
