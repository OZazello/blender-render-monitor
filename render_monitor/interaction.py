"""Mouse actions scoped to the monitor. Never consume events in other windows."""
import bpy
from . import placement as p, thumbnail, dashboard, navigation

bindings = []
checking = False
pointer = None


def over_checkbox(region):
    rect = dashboard.preparation_toggle
    if rect and pointer:
        x,y = pointer[0]-region.x,pointer[1]-region.y
        return rect[0]<=x<=rect[2] and rect[1]<=y<=rect[3]
    return False


class WM_OT_monitor_pointer(bpy.types.Operator):
    bl_idname = "wm.monitor_pointer"
    bl_label = "Render Monitor pointer"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, ctx):
        return p.window is not None and ctx.window == p.window and ctx.area == p.area

    def invoke(self, ctx, event):
        global pointer,checking
        if event.type=="RIGHTMOUSE":
            return {"FINISHED"}
        if not p.expanded and event.type=="MIDDLEMOUSE":
            from . import pro
            if pro and ctx.region.type=="WINDOW":
                return pro.selection.press(self,ctx,event,ctx.region) or {"PASS_THROUGH"}
            return {"PASS_THROUGH"}
        if not p.expanded and event.type == "LEFTMOUSE":
            rect = dashboard.preparation_toggle
            region = next((r for r in p.area.regions if r.type == "WINDOW"), None)
            from . import pro
            if region and navigation.press(self,ctx,event,region):
                pointer = None
                return {"RUNNING_MODAL"}
            if pro and region:
                result = pro.selection.press(self,ctx,event,region)
                if result:
                    pointer = None if hasattr(self,"drag_range") else (event.mouse_x,event.mouse_y)
                    return result
            if rect and region:
                x,y = event.mouse_x-region.x,event.mouse_y-region.y
                if rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]:
                    checking = True
                    self.checkbox = True
                    pointer = event.mouse_x,event.mouse_y
                    ctx.window_manager.modal_handler_add(self)
                    p.area.tag_redraw()
                    return {"RUNNING_MODAL"}
            # Info's own select-box must never see a drag in the dashboard.
            # Keep the header and ordinary Info editors untouched.
            if region and region.x <= event.mouse_x < region.x+region.width and region.y <= event.mouse_y < region.y+region.height:
                self.blank = True
                pointer = None
                ctx.window_manager.modal_handler_add(self)
                p.area.tag_redraw()
                return {"RUNNING_MODAL"}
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
        global checking,pointer
        if hasattr(self,"nav_drag"):
            return navigation.drag(self,event)
        if hasattr(self,"blank"):
            if event.type in {"WINDOW_DEACTIVATE","ESC","RIGHTMOUSE","LEFTMOUSE"}:
                return {"FINISHED"}
            return {"RUNNING_MODAL"}
        if hasattr(self,"field_index"):
            from . import pro
            return pro.selection.fields.modal(self,ctx,event)
        if hasattr(self,"checkbox"):
            if not p.exists() or event.type in {"ESC","WINDOW_DEACTIVATE","RIGHTMOUSE"}:
                checking = False
                pointer = None
                if p.exists():
                    p.area.tag_redraw()
                return {"CANCELLED"}
            pointer = event.mouse_x,event.mouse_y
            p.area.tag_redraw()
            if event.type=="LEFTMOUSE" and event.value=="RELEASE":
                checking = False
                region = next(r for r in p.area.regions if r.type=="WINDOW")
                if over_checkbox(region):
                    dashboard.show_preparation = not dashboard.show_preparation
                return {"FINISHED"}
            return {"RUNNING_MODAL"}
        if hasattr(self,"drag_range"):
            from . import pro
            return pro.selection.drag(self,event)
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
        info = kc.keymaps.new(name="Info",space_type="INFO")
        for key, value in (("RIGHTMOUSE","PRESS"), ("MIDDLEMOUSE","PRESS"), ("WHEELUPMOUSE","PRESS"), ("WHEELDOWNMOUSE","PRESS"), ("MOUSEMOVE","ANY"), ("LEFTMOUSE","PRESS"), ("WINDOW_DEACTIVATE","ANY")):
            target = kc.keymaps.new(name="View2D") if key.startswith("WHEEL") or key=="MIDDLEMOUSE" else km
            if key=="RIGHTMOUSE":
                target = info
            item = target.keymap_items.new(WM_OT_monitor_pointer.bl_idname, key, value, head=True)
            bindings.append((target,item))


def unregister():
    global pointer
    pointer = None
    for km,item in bindings:
        km.keymap_items.remove(item)
    bindings.clear()
    bpy.utils.unregister_class(WM_OT_monitor_pointer)
