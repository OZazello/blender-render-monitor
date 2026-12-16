"""Dashboard painted only in the monitor's Info area."""
from datetime import datetime, timedelta
from time import monotonic
from pathlib import Path
import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from . import capture, placement, interaction, thumbnail, result_preview


sound = True
show_preparation = True
preparation_toggle = None


def duration(seconds):
    if seconds is None:
        return "—"
    mins, secs = divmod(max(seconds, 0.), 60)
    return f"{int(mins//60):02}:{int(mins%60):02}:{int(secs):02}" if mins else f"{secs:.1f} s"


def catalog_colors(theme):
    """Match the unselected catalog rows in the Asset Browser sidebar."""
    ui = theme.user_interface
    color = theme.regions.sidebars.back[:3]
    for widget in (ui.wcol_box, ui.wcol_list_item):
        r,g,b,a = widget.inner
        color = tuple(v*(1-a)+t*a for v,t in zip(color,(r,g,b)))
    return color, ui.wcol_list_item.text[:3]


def draw():
    global preparation_toggle
    ctx = bpy.context
    if ctx.area != placement.area:
        return
    preparation_toggle = None
    width, height = ctx.region.width, ctx.region.height
    editor = ctx.preferences.themes[0].info.space
    theme = ctx.preferences.themes[0].user_interface
    fg = editor.text[:3]
    accent = theme.wcol_progress.item[:3]
    base = editor.back[:3]
    muted = tuple(.78*f + .22*b for f,b in zip(fg,base))
    bg = tuple(.2*f + .8*b for f,b in zip(fg,base))
    scale = min(ctx.preferences.system.ui_scale, width/470, height/355)
    if scale <= 0:
        return
    shader = gpu.shader.from_builtin("UNIFORM_COLOR")

    def box(x, y, dx, dy, color):
        if dx <= 0 or dy <= 0:
            return
        y = height-y
        verts = [(x,y),(x+dx,y),(x+dx,y-dy),(x,y-dy)]
        batch = batch_for_shader(shader, "TRI_FAN", {"pos":verts})
        shader.bind()
        shader.uniform_float("color", (*color, 1.))
        batch.draw(shader)

    pad = 20*scale
    span = width-2*pad
    right_edge = width-pad

    def text(x, y, value, size=13, color=fg, limit=None, anchor=0.):
        blf.size(0, max(1, round(size*scale)))
        value = str(value)
        if limit and blf.dimensions(0,value)[0] > limit:
            while value and blf.dimensions(0,value+"…")[0] > limit:
                value = value[:-1]
            value += "…"
        if anchor:
            x -= anchor*blf.dimensions(0,value)[0]
        blf.color(0,*color,1.)
        blf.position(0,x,height-y*scale,0)
        blf.draw(0,value)

    box(0,0,width,height,base)
    if placement.expanded:
        thumbnail.request(None)
        return
    s = capture.current
    text(pad,31,"Render Monitor",19)
    if not s:
        text(pad,64,"Waiting for a render",14,muted)
        return
    now = monotonic()
    text(right_edge,31,s.status,14,anchor=1)
    text(pad,56,f"{Path(s.project).name}   /   {s.scene}   /   {s.engine}",14,muted,span)

    def bar(y, fraction, title, detail):
        text(pad,y,title,15,limit=span*.31)
        text(width/2,y,detail,13,muted,span*.36,anchor=.5)
        text(right_edge,y,f"{fraction:.1%}" if fraction is not None else "—",14,anchor=1)
        box(pad,(y+10)*scale,span,6*scale,bg)
        box(pad,(y+10)*scale,span*(fraction or 0),6*scale,accent)

    samples = f"{s.sample} / {s.limit} samples" if s.limit else "Samples —"
    bar(91,s.fraction,f"Frame {s.frame}",samples)
    text(pad,131,f"Elapsed   {duration(s.frame_time(now))}",13,muted)
    text(right_edge,131,f"Remaining   {duration(s.remaining)}",13,muted,anchor=1)
    mode = f"{s.start} – {s.end}  × {s.step}" if s.animation else ("Still" if s.animation is False else "Detecting…")
    bar(169,s.progress,mode,f"{len(s.history)} / {s.total or '—'} frames")
    eta = s.eta(now)
    finish = (datetime.now()+timedelta(seconds=eta)).strftime("%H:%M:%S") if eta is not None else "—"
    mean = sum(t for _,t in s.history)/len(s.history) if s.history else None
    for i,(label,value) in enumerate([("Total time",duration(s.elapsed(now))),("Mean frame",duration(mean)),("Est. finish",finish)]):
        anchor = i/2
        x = pad+span*anchor
        text(x,214,label,12,muted,anchor=anchor)
        text(x,238,value,17,anchor=anchor)
    box(pad,255*scale,span,1,bg)
    frames = s.chart_frames(int(span / (3 * scale)))
    if not frames:
        return
    times = s.chart_times(show_preparation)
    peak = max(times.values(), default=0.)
    active = s.frame if s.since is not None else None
    fraction = s.fraction if active is not None else None
    title = "Frame duration"
    text(pad,280,title,14)
    blf.size(0, max(1, round(14*scale)))
    check_x = pad + blf.dimensions(0,title)[0] + 14*scale
    check_y = 268*scale
    prep_color = tuple(.65*a+.35*b for a,b in zip(
        ctx.preferences.themes[0].user_interface.axis_y[:3], base))
    box(check_x,check_y,13*scale,13*scale,muted)
    box(check_x+scale,check_y+scale,11*scale,11*scale,prep_color if show_preparation else base)
    if show_preparation:
        marks = [(check_x+3*scale,height-check_y-6*scale),
                 (check_x+6*scale,height-check_y-10*scale),
                 (check_x+11*scale,height-check_y-3*scale)]
        check = batch_for_shader(shader,"LINE_STRIP",{"pos":marks})
        shader.bind()
        shader.uniform_float("color",(*fg,1.))
        gpu.state.line_width_set(2)
        check.draw(shader)
        gpu.state.line_width_set(1)
    text(check_x+19*scale,280,"(Show preparation)",11,muted)
    blf.size(0,max(1,round(11*scale)))
    check_right = check_x+19*scale+blf.dimensions(0,"(Show preparation)")[0]
    preparation_toggle = (check_x, height-check_y-16*scale, check_right, height-check_y+3*scale)
    if peak:
        text(right_edge,280,f"Peak   {duration(peak)}",12,muted,anchor=1)

    bottom = height-32*scale
    chart_height = bottom-294*scale
    # Leave gaps only between columns, never after the final frame.
    count = len(frames)
    gap = min(4*scale, max(1, span/count*.12), span/count*.4)
    pitch = (span+gap)/count
    bar_width = pitch-gap
    empty = tuple(.89*b + .11*f for b,f in zip(base,fg))
    live = tuple(.56*a + .44*f for a,f in zip(accent,fg))
    # Batch rectangles by color so draw calls stay constant on long sequences.
    groups = {}
    def column(x, h, color, offset=0.):
        if h <= 0:
            return
        y = height-bottom+offset
        right = x+bar_width
        groups.setdefault(color, []).extend([
            (x,y), (right,y), (right,y+h), (x,y), (right,y+h), (x,y+h)])

    for i, frame in enumerate(frames):
        x = pad + pitch*i
        column(x, chart_height, empty)
        if frame == active:
            prep,rest,total = s.split_time(frame, now)
            filled = chart_height*(fraction or 0.)
            # The live slot still follows sample progress. Final bars use seconds.
            prep_height = filled*prep/total if show_preparation and prep is not None and total else 0.
            column(x, prep_height, prep_color)
            column(x, filled-prep_height, live, prep_height)
        elif peak and frame in times:
            prep = min(s.preparation.get(frame,0.),times[frame]) if show_preparation else 0.
            rest_height = chart_height*(times[frame]-prep)/peak
            prep_height = chart_height*prep/peak
            column(x, prep_height, prep_color)
            column(x, rest_height, accent, prep_height)
    for color, vertices in groups.items():
        batch = batch_for_shader(shader, "TRIS", {"pos":vertices})
        shader.bind()
        shader.uniform_float("color", (*color, 1.))
        batch.draw(shader)

    box(pad,bottom,span,1,bg)
    # Measure labels before placing them. Anchor both ends and thin the interior.
    blf.size(0,max(1,round(11*scale)))
    widest = max(blf.dimensions(0,str(n))[0] for n in (frames[0],frames[-1]))
    intervals = min(count-1, max(1,int((span-2*widest)/(widest+22*scale))))
    for j in range(intervals+1):
        i = round(j*(count-1)/max(1,intervals))
        label = str(frames[i])
        size = blf.dimensions(0,label)[0]
        x = pad+i*pitch+(bar_width-size)/2
        text(max(pad,min(x,width-pad-size)),height/scale-11,label,11,muted)

    point = interaction.pointer
    if point:
        mx,my = point[0]-ctx.region.x, point[1]-ctx.region.y
        if pad <= mx < width-pad and 32*scale <= my <= height-294*scale:
            index = min(count-1,int((mx-pad+gap/2)/pitch))
            frame = frames[index]
            marker = pad+index*pitch
            box(marker,bottom-3*scale,bar_width,3*scale,fg)
            elapsed = dict(s.history).get(frame)
            path = s.outputs.get(frame) or result_preview.path_for(s, frame)
            detail = "Pending"
            if elapsed is not None:
                detail = f"Rendered   {duration(elapsed)}"
                samples = s.frame_samples.get(frame)
                if samples:
                    detail += f"   ·   {samples[0]}/{samples[1]} samples"
            elif frame == active:
                detail = f"{s.status}   {duration(s.frame_time(now))}"
                if s.limit:
                    detail += f"   ·   {s.sample}/{s.limit} samples"
            elif s.history and frame < s.history[-1][0]:
                detail = "No render data"
            thumbnail.request(path)
            prep, rest, total = s.split_time(frame, now)
            ready = path and path == thumbnail.loaded
            images = len(thumbnail.images) if ready else 0
            lines = thumbnail.channels if ready else ()
            card = min(span, (480 if images==2 or lines else 360)*scale)
            # Wrap long pass names and use wheel paging for large EXR files.
            blf.size(0,max(1,round(11*scale)))
            rows = []
            for line in lines:
                while blf.dimensions(0,line)[0] > card-24*scale:
                    cut = max(1,int(len(line)*(card-24*scale)/blf.dimensions(0,line)[0]))
                    while cut>1 and blf.dimensions(0,line[:cut])[0]>card-24*scale:
                        cut -= 1
                    rows.append(line[:cut])
                    line = line[cut:]
                rows.append(line)
            # Fit the image and its caption together, even for wide frames.
            image_h = 0.
            if images:
                h,w = thumbnail.images[0].shape[:2]
                image_h = 82*h/max(w,h)
            head = max(92, image_h+36)
            timing_height = 30 if total is not None else 0
            head += timing_height
            capacity = max(1,int((height/scale-head-52)/17))
            thumbnail.page_count = max(1,(len(rows)+capacity-1)//capacity)
            thumbnail.page = min(thumbnail.page,thumbnail.page_count-1)
            offset = thumbnail.page*capacity
            visible = rows[offset:offset+capacity]
            panel_h = (head+(30+17*len(visible) if rows else 0))*scale
            left = max(pad,min(mx+14*scale,width-pad-card))
            top = max(8*scale,height-my-panel_h-12*scale)
            surface, ink = catalog_colors(ctx.preferences.themes[0])
            secondary = tuple(.8*f+.2*b for f,b in zip(ink,surface))
            line_color = tuple(.28*f+.72*b for f,b in zip(ink,surface))
            box(left-1,top-1,card+2,panel_h+2,secondary)
            box(left,top,card,panel_h,surface)
            if images:
                center_y = top/scale+(head-timing_height-16)/2
                thumbnail.draw(left+12*scale,height-(center_y+41)*scale,82*scale)
                caption_y = center_y+image_h/2+14
                for i,label in enumerate((thumbnail.caption,"Alpha")[:images]):
                    text(left+(53+90.2*i)*scale,caption_y,label,11,ink,anchor=.5)
            tx = left+(12+90.2*images)*scale
            limit = left+card-12*scale-tx
            mid = top/scale+(head-timing_height)/2
            text(tx,mid-20,f"Frame {frame}   ·   {s.engine}",14,ink,limit)
            text(tx,mid+4,detail,12,ink,limit)
            cached = result_preview.path_for(s, frame)
            note = "Render Result (not saved)" if cached else Path(path).name if path else f"{s.scene}   ·   Step {s.step}"
            text(tx,mid+27,note,11,secondary,limit)
            if total is not None:
                # Unknown phases remain unknown, rather than subtracting an estimate.
                summary = f"Prep ~ {duration(prep)}   |   Rest {duration(rest)}   |   Total {duration(total)}"
                text(left+12*scale,top/scale+head-9,summary,11,ink,card-24*scale)
            if rows:
                box(left+12*scale,top+head*scale,card-24*scale,1,line_color)
                title = "EXR channels" if images else thumbnail.caption
                text(left+12*scale,top/scale+head+18,title,12,ink)
                if thumbnail.page_count>1:
                    text(left+card-12*scale,top/scale+head+18,
                         f"Wheel  {thumbnail.page+1}/{thumbnail.page_count}",12,secondary,anchor=1)
                for j,line in enumerate(visible):
                    text(left+12*scale,top/scale+head+36+17*j,line,11,secondary)
            return
    thumbnail.request(None)
