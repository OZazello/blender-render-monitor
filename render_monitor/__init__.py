bl_info = {
    "name": "Render Monitor", "author": "Render Monitor Project",
    "version": (0, 9, 2), "blender": (5, 2, 5),
    "location": "Render > Render Monitor", "category": "Render",
    "description": "Monitor render progress, samples and frame timings",
}

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
import traceback
import bpy
from . import capture, placement, dashboard, controls, footer, interaction, thumbnail, preferences, result_preview

device = None
drawing = None


def notify(report=None):
    global device
    import aud
    if device is None:
        device = aud.Device()
    return preferences.play(device, report)


def export(s):
    path = Path(s.folder) / datetime.now().strftime("render_%Y%m%d_%H%M%S_%f.json")
    data = asdict(s)
    data["elapsed_seconds"] = s.elapsed(s.stopped)
    data["mean_seconds"] = sum(t for _,t in s.history)/len(s.history) if s.history else None
    data["total_frames"] = s.total
    data["completed_frames"] = len(s.history)
    data["frame_timings"] = [dict(zip(
        ("preparation_seconds", "remaining_work_seconds", "total_seconds"),
        s.split_time(frame, s.stopped)), frame=frame) for frame, _ in s.history]
    for key in ("since", "began", "stopped"):
        del data[key]
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
    return path


class RENDER_OT_monitor_action(bpy.types.Operator):
    bl_idname = "render.monitor_action"
    bl_label = "Render Monitor"
    action: bpy.props.StringProperty(default="SHOW", options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, properties):
        return {"PREVIEW":"Play the selected completion sound",
                "RESULT":"Open Render Result",
                "TOGGLE":"Expand monitor" if placement.expanded else "Collapse to one line",
                "RENDER":"Restart the last render from the beginning",
                "CONTINUE":"Retry the interrupted frame and render the remaining sequence",
                "PIN":"Toggle always on top (Windows)", "SOUND":"Toggle completion sound",
                "SAVE":"Save final JSON to output folder", "FOLDER":"Open output folder"}.get(
                    properties.action,"Open Render Monitor")

    def execute(self, context):
        s = capture.current
        try:
            if self.action == "PREVIEW":
                notify(self.report)
            elif self.action == "SHOW":
                placement.show()
            elif self.action == "RESULT":
                return result_preview.show(context, placement.window)
            elif self.action in {"RENDER", "CONTINUE"}:
                controls.launch(context, s, self.action == "CONTINUE")
            elif self.action == "TOGGLE":
                placement.toggle_compact()
            elif self.action == "PIN":
                if not placement.topmost(not placement.pinned):
                    raise RuntimeError("No compatible native window")
                placement.remember()
            elif self.action == "SOUND":
                dashboard.sound = not dashboard.sound
            elif not s or not Path(s.folder).is_dir():
                raise RuntimeError("Output directory unavailable")
            elif self.action == "FOLDER":
                return bpy.ops.wm.path_open(filepath=s.folder)
            elif self.action == "SAVE":
                if s.stopped is None:
                    raise RuntimeError("Wait for the render to finish")
                self.report({"INFO"}, str(export(s)))
        except (RuntimeError, OSError) as exc:
            self.report({"WARNING"}, str(exc))
            return {"CANCELLED"}
        return {"FINISHED"}


def menu(self, context):
    self.layout.operator("render.monitor_action", text="Render Monitor", icon="TIME").action = "SHOW"
    self.layout.separator()


busy = False


def tick():
    global busy
    if busy:
        return .2
    busy = True
    try:
        return refresh()
    finally:
        busy = False


def refresh():
    try:
        was_running = capture.current and capture.current.stopped is None
        started, completed = capture.consume()
        if started:
            thumbnail.clear()
            result_preview.clear()
            placement.show()
        if completed:
            result_preview.schedule(capture.current)
        cached = result_preview.update(capture.current)
        if placement.exists():
            placement.ensure_bottom()
            if not started:
                placement.remember()
            if thumbnail.update() or cached or was_running or started or completed or (capture.current and capture.current.stopped is None):
                placement.area.tag_redraw()
        elif placement.window is not None:
            interaction.pointer = None
            thumbnail.clear()
            placement.release()
        if completed and dashboard.sound:
            notify()
    except Exception:
        traceback.print_exc()
        return 1.
    return .2 if capture.current and capture.current.stopped is None else .2


@bpy.app.handlers.persistent
def clear_job(*_):
    if placement.expanded and placement.exists():
        placement.toggle_compact()
    thumbnail.clear()
    result_preview.clear()
    interaction.pointer = None
    controls.reset()
    capture.current = None
    while not capture.events.empty():
        capture.events.get()


def register():
    global drawing
    if bpy.app.background:
        return
    bpy.utils.register_class(RENDER_OT_monitor_action)
    bpy.utils.register_class(preferences.MonitorPreferences)
    bpy.types.TOPBAR_MT_render.prepend(menu)
    footer.register()
    interaction.register()
    drawing = bpy.types.SpaceInfo.draw_handler_add(dashboard.draw, (), "WINDOW", "POST_PIXEL")
    bpy.app.handlers.load_pre.append(clear_job)
    capture.attach(True)
    bpy.app.timers.register(tick, persistent=True)


def unregister():
    global device
    if bpy.app.background:
        return
    if bpy.app.timers.is_registered(tick):
        bpy.app.timers.unregister(tick)
    bpy.app.handlers.load_pre.remove(clear_job)
    controls.reset()
    capture.attach(False)
    placement.release()
    bpy.types.SpaceInfo.draw_handler_remove(drawing, "WINDOW")
    interaction.unregister()
    thumbnail.clear()
    result_preview.clear()
    footer.unregister()
    bpy.types.TOPBAR_MT_render.remove(menu)
    bpy.utils.unregister_class(preferences.MonitorPreferences)
    bpy.utils.unregister_class(RENDER_OT_monitor_action)
    device = None
