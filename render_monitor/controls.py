"""Restart the last job and temporarily narrow a resumed image sequence."""
import bpy

pending = None
restore_data = None


def restore():
    global restore_data
    if restore_data:
        scene, start, temporary = restore_data
        restore_data = None
        try:
            if scene.frame_start == temporary:
                scene.frame_start = start
        except ReferenceError:
            pass  # The file was closed.


def launch(ctx, last, resume):
    global pending, restore_data
    if pending or bpy.app.is_job_running("RENDER") or (last and last.stopped is None):
        raise RuntimeError("Stop the active job first")
    restore()
    scene = ctx.scene
    if last:
        if (scene.name, bpy.data.filepath or "Untitled") != (last.scene, last.project):
            raise RuntimeError("Return to the original scene and file")
        if last.animation is None:
            raise RuntimeError("Could not identify the last render mode")
    animation = bool(last and last.animation)
    if resume and (not last or last.status == "Complete"):
        raise RuntimeError("No interrupted render")
    if animation:
        if (scene.frame_start, scene.frame_end, scene.frame_step) != (last.start,last.end,last.step):
            raise RuntimeError("Restore the original frame range and step first")
        if resume:
            if scene.render.is_movie_format:
                raise RuntimeError("Continue requires an image sequence, not a movie")
            if not last.start <= last.frame <= last.end:
                raise RuntimeError("Interrupted frame outside original range")
            restore_data = scene, scene.frame_start, last.frame
            scene.frame_start = last.frame
    elif last:
        scene.frame_set(last.frame)
    pending = (last, resume, animation)
    try:
        result = bpy.ops.render.render("INVOKE_DEFAULT", animation=animation)
        if not result.intersection({"RUNNING_MODAL", "FINISHED"}):
            raise RuntimeError("Blender refused the render")
    except Exception:
        pending = None
        restore()
        raise


def initialize(session):
    global pending
    if pending:
        last, resume, animation = pending
        pending = None
        session.animation = animation
        if resume and animation:
            session.start = last.start
            session.history = [(f,t) for f,t in last.history if f < last.frame]
            session.outputs = {f:v for f,v in last.outputs.items() if f < last.frame}
            session.frame_samples = {f:v for f,v in last.frame_samples.items() if f < last.frame}
            session.preparation = {f:v for f,v in last.preparation.items() if f < last.frame}
            session.written = min(last.written, len(session.history))
            session.began -= last.elapsed(last.stopped)


@bpy.app.handlers.persistent
def reset(*_):
    global pending
    pending = None
    restore()
