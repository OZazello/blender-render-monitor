"""Horizontal viewport shared by both editions. Indices are half-open."""
from math import cos, sin, tau
from gpu_extras.batch import batch_for_shader
from . import placement

key = geometry = None
lo = hi = 0
manual = False


def view(source, frames, follow=None):
    global key, lo, hi, manual
    if key != (source, frames):
        key = source, frames
        manual = False
        lo, hi = 0, len(frames)
    if not manual and follow:
        lo = frames.index(follow[0])
        hi = lo+len(follow)
    return frames[lo:hi]


def draw(shader, pad, span, y, scale, bg, fg, accent, pointer):
    global geometry
    count = len(key[1])
    if count < 2:
        return
    # Reserve space for both handles even at maximum zoom.
    unit = (span-36*scale)/count
    left = pad+8*scale+lo*unit
    right = pad+28*scale+hi*unit
    geometry = left,right,y,scale,unit
    hot = pointer and left-8*scale <= pointer[0] <= right+8*scale and abs(pointer[1]-y)<=8*scale
    fill = accent if hot else tuple(.45*a+.55*b for a,b in zip(fg,bg))
    def capsule(start, end, radius, color):
        # Two semicircles, including the straight edges' endpoints.
        verts = [(x+radius*cos(i*tau/20), y+radius*sin(i*tau/20))
                 for x,first in ((end,-5),(start,5))
                 for i in range(first,first+11)]
        shader.bind()
        shader.uniform_float("color",(*color,1.))
        batch_for_shader(shader,"TRI_FAN",{"pos":verts}).draw(shader)

    r = 6*scale
    capsule(pad+r, pad+span-r, r, bg)
    capsule(left, right, r, fill)
    for x in (left,right):
        capsule(x, x, 4.5*scale, fg)


def press(op, ctx, event, region):
    global manual
    if not geometry:
        return False
    left,right,y,scale,unit = geometry
    x = event.mouse_x-region.x
    if abs(event.mouse_y-region.y-y)>8*scale or not left-8*scale<=x<=right+8*scale:
        return False
    side = -1 if x<=left+8*scale else 1 if x>=right-8*scale else 0
    op.nav_drag = key,lo,hi,event.mouse_x,unit,side,manual
    manual = True
    ctx.window_manager.modal_handler_add(op)
    return True


def drag(op, event):
    global lo, hi, manual
    source,a,b,start,unit,side,previous = op.nav_drag
    if source != key or not placement.exists() or not geometry:
        return {"CANCELLED"}
    placement.area.tag_redraw()
    if event.type in {"ESC","RIGHTMOUSE","WINDOW_DEACTIVATE"}:
        lo,hi,manual = a,b,previous
        return {"CANCELLED"}
    if event.type in {"MOUSEMOVE","LEFTMOUSE"}:
        delta = round((event.mouse_x-start)/unit)
        count = len(key[1])
        if side < 0:
            lo = max(0,min(b-1,a+delta))
        elif side > 0:
            hi = max(a+1,min(count,b+delta))
        else:
            shift = max(-a,min(count-b,delta))
            lo,hi = a+shift,b+shift
    if event.type=="LEFTMOUSE" and event.value=="RELEASE":
        manual = previous or (lo,hi)!=(a,b)
        return {"FINISHED"}
    return {"RUNNING_MODAL"}
