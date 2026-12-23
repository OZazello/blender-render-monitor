# Render Monitor Free controls

[Overview and screenshots](README.md) · [Русский](CONTROLS.md)

## Start and resume

| Action | Result |
| --- | --- |
| Render → Render Monitor | Open the monitor or bring back its window |
| F12 / Ctrl+F12 | Render a still / animation and open the monitor |
| Render Current Frame | Render the frame selected on the Blender timeline |
| Shift+click the render button | Repeat the last regular render job |
| Continue Render | Retry the interrupted frame and continue the image sequence |
| Render Result | Open the rendered image |
| Output | Open the output folder |
| JSON | Export render statistics |

Resume requires the same session, scene, original range and frame step. It applies to image sequences only. Blender's overwrite setting still applies. The frame range changes temporarily while resuming. Wait for it to return to its original values before saving the scene. Switching files or disabling the add-on clears session history.

## Inspect a sequence

Drag either round handle below the chart to change the visible range. Drag between the handles to pan. The red line tracks the scene's current frame. Zooming leaves the render range unchanged.

**Show preparation** changes the graph display only. Preparation is estimated from the first sampling message. The finish estimate uses up to eight recent frame times and skips the first frame when possible.

Hover over a completed frame for a preview. Use the wheel to page through available channels. EXR previews use a simplified linear-to-sRGB conversion and can look different from Blender's AgX view. Open **Render Result** to check the image in Blender.

## Compact mode

Restore a maximized window before collapsing it. Click the rightmost arrow to switch views and drag the left dots to move the strip. **F** shows the current frame, **done** counts completed frames and **ETA** gives the estimated local finish time.

## Preferences

Open **Edit → Preferences → Add-ons → Render Monitor** to set **Start in compact mode**, **Always on top** and **Play sound on completion** for new windows. The pin and sound buttons affect the current window.

Choose a **Sound file** and click **Preview** to test it. Clear the path to restore the built-in chime. Save preferences manually if automatic saving is disabled.
