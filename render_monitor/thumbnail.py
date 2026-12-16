"""Single delayed, file-backed preview using Blender's bundled OpenImageIO."""
from time import monotonic
from pathlib import Path
import gpu
from gpu_extras.presets import draw_texture_2d

requested = loaded = texture = alpha = None
since = 0.
images = ()
channels = ()
caption = ""
page = 0
page_count = 1


def request(path):
    global requested, since, page
    if path != requested:
        requested = path
        since = monotonic()
        page = 0


def read_preview(path):
    import OpenImageIO as oi
    import numpy as np
    exr = Path(path).suffix.lower() == ".exr"
    config = oi.ImageSpec()
    config.attribute("oiio:UnassociatedAlpha", 1)
    source = oi.ImageInput.open(str(path), config)
    if not source:
        raise OSError("No image reader")
    rows = []
    choices = []
    try:
        part = 0
        while source.seek_subimage(part, 0):
            spec = source.spec()
            part_name = spec.get_string_attribute("oiio:subimagename")
            groups = {}
            for i, name in enumerate(spec.channelnames):
                prefix, _, component = name.rpartition(".")
                group = prefix or part_name
                dtype = str(spec.channelformats[i] if spec.channelformats else spec.format)
                groups.setdefault(group, []).append((component, i, dtype))
            for group, items in groups.items():
                indices = {n.upper(): i for n,i,_ in items}
                types = {t for _,_,t in items}
                names = " ".join(n for n,_,_ in items)
                detail = names+"   "+items[0][2] if len(types)==1 else "  ".join(
                    f"{n} {t}" for n,_,t in items)
                if exr:
                    rows.append(f"{group or 'Image'}   /   {detail}")
                if all(n in indices for n in "RGB"):
                    combined = "combined" in group.lower().split(".")
                    if not exr or combined or not group:
                        # EXR may have alpha in an unrelated pass such as Cryptomatte.
                        fallback = -1 if exr else spec.alpha_channel
                        alpha_index = indices.get("A", indices.get("ALPHA", fallback))
                        choices.append((0 if combined else 1, part, group,
                                        [indices[n] for n in "RGB"],alpha_index))
            if not exr:
                if not choices:
                    choices.append((1,part,"",[0,0,0],spec.alpha_channel))
                break
            part += 1
        if not choices:
            return (), rows, "No Combined RGB"
        _, part, group, rgb, a = min(choices, key=lambda x:x[0])
        source.seek_subimage(part,0)
        spec = source.spec()
        use_alpha = a >= 0
        selected = rgb + ([a] if use_alpha else [])
        first, end = min(selected), max(selected)+1
        # Decode scanline files in strips instead of retaining a full float frame.
        h,w = spec.height,spec.width
        ratio = min(1.,192/max(w,h))
        ys = np.linspace(h-1,0,max(1,round(h*ratio)),dtype=int)
        xs = np.linspace(0,w-1,max(1,round(w*ratio)),dtype=int)
        if spec.tile_width:
            pixels = source.read_image(part,0,first,end,oi.FLOAT)
            if pixels is None or pixels.ndim != 3:
                return (), rows, "Preview unavailable"
            small = pixels[ys[:,None],xs]
        else:
            small = np.empty((len(ys),len(xs),end-first),dtype=np.float32)
            for y in range(0,h,64):
                stop = min(y+64,h)
                mask = (ys>=y) & (ys<stop)
                if not mask.any():
                    continue
                strip = source.read_scanlines(part,0,spec.y+y,spec.y+stop,spec.z,first,end,oi.FLOAT)
                if strip is None:
                    return (), rows, "Preview unavailable"
                small[mask] = strip[ys[mask,None]-y,xs]

        result = np.ones((*small.shape[:2],4),dtype=np.float32)
        color = small[:,:,[i-first for i in rgb]]
        if exr or spec.format in (oi.FLOAT,oi.HALF):
            color = np.clip(color,0.,1.)
            color = np.where(color <= .0031308,12.92*color,1.055*color**(1/2.4)-.055)
        result[:,:,:3] = np.clip(np.nan_to_num(color),0.,1.)
        data = [result]
        if use_alpha:
            mask = np.ones_like(result)
            mask[:,:,:3] = small[:,:,a-first,None]
            data.append(mask)
        return data, rows, ("Combined" if group and exr else "RGB")
    finally:
        source.close()


def update():
    global loaded, images, channels, caption, texture, alpha
    if requested == loaded or monotonic()-since < .25:
        return False
    loaded = requested
    texture = alpha = None
    images = channels = ()
    caption = ""
    if loaded:
        try:
            images,channels,caption = read_preview(loaded)
        except (ImportError,OSError,RuntimeError,ValueError,IndexError) as exc:
            print("Render Monitor preview:",exc)
    return True


def upload(data):
    h,w = data.shape[:2]
    buf = gpu.types.Buffer("FLOAT",data.size,data.ravel())
    return gpu.types.GPUTexture((w,h), format="RGBA8", data=buf)


def draw(left,bottom,size):
    global texture,alpha
    if texture is None:
        texture = upload(images[0])
        if len(images)>1:
            alpha = upload(images[1])
    h,w = images[0].shape[:2]
    ratio = size/max(w,h)
    for i,tex in enumerate((texture,alpha)):
        if tex is not None:
            x = left+i*size*1.1+(size-w*ratio)/2
            draw_texture_2d(tex,(x,bottom+(size-h*ratio)/2),w*ratio,h*ratio)


def clear():
    global requested,loaded,texture,alpha,images,channels,page,page_count
    requested = loaded = texture = alpha = None
    images = channels = ()
    page = 0
    page_count = 1
