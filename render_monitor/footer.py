"""Blender Info header, customized only for the monitor area."""
from datetime import datetime, timedelta
from time import monotonic

import bpy
from . import capture, placement, dashboard

original = None


def frame_label(s, width):
    if not s:
        return "Render Monitor"
    text = f"F {s.frame}"
    if s.animation and s.total and width >= 530:
        text += f"   {len(s.history)}/{s.total} done"
    return text


def draw(self, ctx):
    if ctx.area != placement.area:
        return original(self, ctx)
    layout = self.layout
    s = capture.current
    width = ctx.region.width / ctx.preferences.system.ui_scale
    mini = placement.expanded is not None
    running = bpy.app.is_job_running("RENDER")
    seq = False
    if mini:
        layout.label(text="", icon="GRIP")
    if running:
        if width >= 475:
            frames = layout.row()
            frames.ui_units_x = 6 if width >= 655 else 4
            frames.label(text=frame_label(s, width))
        layout.separator_spacer()
        # Blender supplies the image button, status, progress and X together.
        layout.template_running_jobs()
        if width >= 655:
            layout.separator(factor=8)
    else:
        from . import pro
        if pro and not mini and s and not s.animation and pro.index and not pro.browse:
            layout.operator("render.monitor_action",text="",icon="SEQ_SEQUENCER").action = "SHOW"
        seq = pro and pro.index and not mini and (pro.browse or not s or s.animation)
        group = layout.row(align=True)
        restart = group.row(align=True)
        restart.enabled = not hasattr(s,"job_total")
        restart.operator_context = "INVOKE_DEFAULT"
        title = "Render Current Frame" if width >= (660 if seq else 460) else ""
        restart.operator("render.monitor_action", text=title, icon="RENDER_STILL").action = "CURRENT"
        resume = group.row(align=True)
        resume.enabled = bool(s and s.stopped is not None and s.status != "Complete"
                              and (not hasattr(s,"job_total") or
                                   (pro and not pro.job and pro.jobs.resumable(s,pro.index))))
        resume.operator("render.monitor_action", text="Continue Render" if width >= (910 if seq else 660) else "",
                        icon="PLAY").action = "CONTINUE"
        if seq:
            pro.toolbar.draw(group,pro.index,width)
        result = group.row(align=True)
        result.enabled = bool(s and s.history)
        result.operator("render.monitor_action", icon="IMAGE_DATA",
                        text="Render Result" if not mini and width >= (1035 if seq else 775) else "").action = "RESULT"
        if mini and s:
            layout.separator_spacer()
            layout.label(text=f"{s.status}   {frame_label(s, width)}")
    layout.separator_spacer()
    if running and s and width >= 655:
        eta = s.eta(monotonic())
        finish = (datetime.now()+timedelta(seconds=eta)).strftime("%H:%M:%S") if eta is not None else "—"
        timing = layout.row()
        timing.ui_units_x = 5
        timing.label(text=f"ETA {finish}" if eta is not None else f"Time {dashboard.duration(s.elapsed(monotonic()))}")
    row = layout.row(align=True)
    for action, icon, label in [
        ("PIN", "PINNED" if placement.pinned else "UNPINNED", ""),
        ("SOUND", "SPEAKER" if dashboard.sound else "MUTE_IPO_OFF", ""),
        ("FOLDER", "FILE_FOLDER", "Output"), ("SAVE", "EXPORT", "JSON")
    ]:
        row.operator("render.monitor_action", icon=icon,
                     text="" if mini or running or width < (745 if seq else 525) else label).action = action
    layout.operator("render.monitor_action", icon="TRIA_DOWN" if mini else "TRIA_UP",
                    text="").action = "TOGGLE"


def register():
    global original
    original = bpy.types.INFO_HT_header.draw
    bpy.types.INFO_HT_header.draw = draw


def unregister():
    if bpy.types.INFO_HT_header.draw is draw:
        bpy.types.INFO_HT_header.draw = original
