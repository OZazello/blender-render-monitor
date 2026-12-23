"""Blender callbacks transfer only immutable data to the main thread."""
import os
from queue import SimpleQueue
from time import monotonic

import bpy
from bpy.app.handlers import persistent
from .model import Session, SAMPLES
from . import controls

events = SimpleQueue()
current = None


def callback(name):
    @persistent
    def receive(arg, *_):
        now = monotonic()
        value = None
        if name == "init":
            r = arg.render
            folder = os.path.dirname(bpy.path.abspath(r.frame_path()))
            value = (bpy.data.filepath or "Untitled", arg.name, r.engine,
                     folder, arg.frame_start, arg.frame_end, arg.frame_step,
                     arg.frame_current, now)
        elif name == "pre":
            value = arg.frame_current
        elif name == "write" and not arg.render.is_movie_format:
            value = bpy.path.abspath(arg.render.frame_path(frame=arg.frame_current))
        elif name == "stats":
            if isinstance(arg, str) and arg.rsplit("|", 1)[-1].strip().lower() in {"cancelled", "canceled"}:
                # A cancelled Cycles still can emit post and complete afterwards.
                events.put(("cancel", now, None))
                return
            if not isinstance(arg, str) or (not SAMPLES.search(arg) and "Remaining" not in arg):
                return
            value = arg
        events.put((name, now, value))
    return receive


handlers = {name: callback(name) for name in
            ("init", "pre", "stats", "post", "write", "complete", "cancel")}


def consume():
    from . import pro
    global current
    started = completed = False
    while not events.empty():
        name, now, value = events.get()
        if name == "init":
            current = Session(*value)
            controls.initialize(current)
            if pro:
                current = pro.begin(current)
            started, completed = True, False
        elif current and current.stopped is None:
            if name == "pre":
                current.begin_frame(value, now)
            elif name == "stats":
                current.stats(value, now)
            elif name == "post":
                current.post(now)
            elif name == "write":
                current.written += 1
                if value:
                    if pro:
                        value = pro.written(current, value)
                    if value:
                        current.outputs[current.frame] = value
            elif name in {"complete", "cancel"}:
                completed = name == "complete"
                current.finish(now, completed)
                if pro and not pro.job:
                    pro.save_task(current)
    if current and current.animation is None and bpy.app.is_job_running("RENDER"):
        for win in bpy.context.window_manager.windows:
            op = next((o for o in win.modal_operators if o.bl_idname == "RENDER_OT_render"), None)
            if op:
                current.animation = op.properties.animation
                if pro and current.animation:
                    pro.save_task(current)
                break
    if current and current.stopped is not None and not bpy.app.is_job_running("RENDER"):
        controls.restore()
    return started, completed


def attach(enable):
    global current, events
    for name, func in handlers.items():
        target = getattr(bpy.app.handlers, "render_" + name)
        if enable and func not in target:
            target.append(func)
        elif not enable and func in target:
            target.remove(func)
    if not enable:
        current = None
        events = SimpleQueue()
