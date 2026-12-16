"""Mouse actions scoped to the monitor. Never consume events in other windows."""
import bpy
from . import placement as p, thumbnail, dashboard

bindings = []
pointer = None


class WM_OT_monitor_pointer(bpy.types.Operator):
    bl_idname = "wm.monitor_pointer"
    bl_label = "Render Monitor pointer"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, ctx):
        return p.window is not None and ctx.window == p.window and ctx.area == p.area

    def invoke(self, ctx, event):
        global pointer
        if not p.expanded and event.type == "LEFTMOUSE":
            rect = dashboard.preparation_toggle
            region = next((r for r in p.area.regions if r.type == "WINDOW"), None)
            if rect and region:
                x,y = event.mouse_x-region.x,event.mouse_y-region.y
                if rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]:
                    dashboard.show_preparation = not dashboard.show_preparation
                    pointer = None
                    p.area.tag_redraw()
                    return {"FINISHED"}
        if event.type in {"WHEELUPMOUSE","WHEELDOWNMOUSE"}:
            if not p.expanded and thumbnail.requested and thumbnail.page_count>1:
                delta = 1 if event.type=="WHEELDOWNMOUSE" else -1
                thumbnail.page = max(0,min(thumbnail.page_count-1,thumbnail.page+delta))
                p.area.tag_redraw()
                return {"FINISHED"}
            return {"PASS_THROUGH"}
        if not p.expanded:
            pointer = None if event.type == "WINDOW_DEACTIVATE" else (event.mouse_x, event.mouse_y)
            p.area.tag_redraw()
        elif event.type == "LEFTMOUSE" and event.mouse_x < 26 * ctx.preferences.system.ui_scale:
            self.anchor = (event.mouse_x, event.mouse_y)
            self.initial = p.origin()
            ctx.window_manager.modal_handler_add(self)
            return {"RUNNING_MODAL"}
        return {"PASS_THROUGH"}

    def modal(self, ctx, event):
        if not p.expanded or ctx.window != p.window:
            return {"CANCELLED"}
        if event.type == "MOUSEMOVE":
            x,y = p.origin()
            p.move(x + event.mouse_x - self.anchor[0], y - event.mouse_y + self.anchor[1])
        elif event.type in {"LEFTMOUSE", "ESC", "WINDOW_DEACTIVATE"}:
            if event.type == "ESC":
                p.move(*self.initial)
            p.remember()
            return {"FINISHED"}
        return {"RUNNING_MODAL"}


def register():
    bpy.utils.register_class(WM_OT_monitor_pointer)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        km = kc.keymaps.new(name="Window")
        for key, value in (("WHEELUPMOUSE","PRESS"), ("WHEELDOWNMOUSE","PRESS"), ("MOUSEMOVE","ANY"), ("LEFTMOUSE","PRESS"), ("WINDOW_DEACTIVATE","ANY")):
            target = kc.keymaps.new(name="View2D") if key.startswith("WHEEL") else km
            item = target.keymap_items.new(WM_OT_monitor_pointer.bl_idname, key, value, head=True)
            bindings.append((target,item))


def unregister():
    global pointer
    pointer = None
    for km,item in bindings:
        km.keymap_items.remove(item)
    bindings.clear()
    bpy.utils.unregister_class(WM_OT_monitor_pointer)
