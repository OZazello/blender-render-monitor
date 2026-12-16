"""Short-lived preview for an unsaved F12 result, never an output frame."""
import tempfile
from pathlib import Path
import bpy

pending = session = directory = path = None


def schedule(current):
    global pending
    if current and current.status == "Complete" and current.animation is False and not current.outputs:
        pending = current


def update(current):
    global pending, session, directory, path
    if pending is None or bpy.app.is_job_running("RENDER"):
        return False
    target, pending = pending, None
    if target is not current or target.status != "Complete":
        return False
    scene = bpy.data.scenes.get(target.scene)
    result = bpy.data.images.get("Render Result")
    if scene is None or result is None:
        return False
    settings = scene.render.image_settings
    keys = ("media_type", "file_format", "color_mode", "color_depth",
            "exr_codec", "use_exr_interleave")
    saved = {key: getattr(settings, key) for key in keys}
    cache = tempfile.TemporaryDirectory(prefix="blender_render_monitor_")
    try:
        # save_render needs the scene that owns the render result.
        # Restore its output settings even if encoding fails.
        settings.media_type = "MULTI_LAYER_IMAGE"
        settings.color_mode = "RGBA"
        settings.color_depth = "16"
        settings.exr_codec = "ZIP"
        settings.use_exr_interleave = False
        destination = Path(cache.name)/"Render Result.exr"
        result.save_render(str(destination), scene=scene)
    except (RuntimeError, OSError) as exc:
        print("Render Monitor result preview:", exc)
        cache.cleanup()
        return False
    finally:
        for key, value in saved.items():
            setattr(settings, key, value)
    directory = cache
    path = str(destination)
    session = target
    return True


def path_for(current, frame):
    if current is session and current.history and frame == current.history[-1][0]:
        return path


def clear():
    global pending, session, directory, path
    pending = session = path = None
    if directory is not None:
        directory.cleanup()
        directory = None


def show(context, monitor):
    """Use the original main window, keeping the monitor's editor intact."""
    owner = next((w for w in context.window_manager.windows
                  if w != monitor and w.parent is None and w.scene == context.scene), None)
    if owner is None:
        raise RuntimeError("No main window for this scene")
    area = max((a for a in owner.screen.areas if any(r.type == "WINDOW" for r in a.regions)),
               key=lambda a:a.width*a.height)
    region = next(r for r in area.regions if r.type == "WINDOW")
    view = context.preferences.view
    previous = view.render_display_type
    try:
        view.render_display_type = "WINDOW"
        with context.temp_override(window=owner, area=area, region=region):
            return bpy.ops.render.view_show("INVOKE_DEFAULT")
    finally:
        view.render_display_type = previous
