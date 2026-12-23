"""Persistent Blender preferences. Toolbar switches affect the open window only."""
from pathlib import Path
import bpy
import json

FIELDS = ("mode","sound","pin","file")


def transfer_path():
    return Path(bpy.utils.user_resource("CONFIG",create=True))/"render_monitor_preferences.json"


def backup():
    prefs = current()
    if prefs:
        try:
            data = {name:getattr(prefs,name) for name in FIELDS}
            transfer_path().write_text(json.dumps(data),encoding="utf8")
        except OSError as exc:
            print("Render Monitor preferences:",exc)


def restore():
    prefs = current()
    if not prefs or any(prefs.is_property_set(name) for name in FIELDS):
        return
    try:
        data = json.loads(transfer_path().read_text(encoding="utf8"))
        for name in FIELDS:
            setattr(prefs,name,data[name])
    except FileNotFoundError:
        pass
    except (KeyError,OSError,ValueError,TypeError) as exc:
        print("Render Monitor preferences:",exc)



def current():
    entry = bpy.context.preferences.addons.get(__package__)
    return entry.preferences if entry else None


class MonitorPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__
    pin: bpy.props.BoolProperty(name="Always on top", default=False)
    sound: bpy.props.BoolProperty(name="Play sound on completion", default=True)
    mode: bpy.props.EnumProperty(name="Open monitor", items=[
        ("FULL", "Full window", "Show frame statistics and chart"),
        ("COMPACT", "Compact strip", "Start in one-line mode")], default="FULL")
    # Keep the 0.7 enum as storage so existing preferences survive upgrades.
    compact: bpy.props.BoolProperty(name="Start in compact mode",
        description="Unchecked opens the full monitor",
        get=lambda self: self.mode=="COMPACT",
        set=lambda self,value: setattr(self,"mode","COMPACT" if value else "FULL"))
    file: bpy.props.StringProperty(name="Custom sound", subtype="FILE_PATH",
        description="Select an audio file or leave empty for the built-in chime")

    def draw(self, context):
        layout = self.layout
        layout.label(text="Defaults for new windows")
        layout.prop(self, "compact")
        layout.prop(self, "pin")
        layout.prop(self, "sound")
        row = layout.row(align=True)
        row.prop(self, "file", text="Sound file")
        row.operator("render.monitor_action", text="Preview", icon="PLAY").action = "PREVIEW"
        if not self.file:
            layout.label(text="Built-in chime • Clear the file field to return to this sound")
        elif not Path(bpy.path.abspath(self.file)).is_file():
            layout.label(text="File not found. The built-in chime will play.", icon="ERROR")


def play(device, report=None):
    import aud
    prefs = current()
    if prefs and prefs.file:
        try:
            path = Path(bpy.path.abspath(prefs.file))
            if not path.is_file():
                raise FileNotFoundError(path)
            return device.play(aud.Sound.file(str(path)))
        except Exception as exc:
            message = f"Cannot play selected sound ({exc}). Using built-in chime."
            if report:
                report({"WARNING"}, message)
            else:
                print("Render Monitor:", message)
    return device.play(aud.Sound.file(str(Path(__file__).with_name("chime.wav"))))
