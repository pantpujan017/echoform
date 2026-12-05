from io import BytesIO
from warnings import catch_warnings, simplefilter

from flask import Flask, jsonify, render_template, request
from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageStat, UnidentifiedImageError

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024


def reference_icon(label, stroke=4):
    image = Image.new("L", (64, 64), 255)
    draw = ImageDraw.Draw(image)
    if label == "Search":
        draw.ellipse((8, 8, 43, 43), outline=0, width=stroke)
        draw.line((38, 38, 56, 56), fill=0, width=stroke)
    elif label == "Cart":
        draw.line([(4, 10), (12, 10), (20, 43), (50, 43)], fill=0, width=stroke)
        draw.line([(15, 17), (56, 17), (51, 35), (19, 35)], fill=0, width=stroke)
        for x in (24, 45):
            draw.ellipse((x-3, 48, x+3, 54), fill=0)
    return image


def silhouette(image):
    rgba = image.convert("RGBA")
    alpha = rgba.getchannel("A")
    if alpha.getextrema()[0] < 32:
        mask = alpha.point(lambda a: 255 if a >= 128 else 0)
    else:
        gray = ImageOps.grayscale(rgba)
        w, h = gray.size
        corners = [gray.getpixel(p) for p in ((0, 0), (w-1, 0), (0, h-1), (w-1, h-1))]
        background = sorted(corners)[2]
        mask = gray.point(lambda v: 255 if abs(v-background) >= 48 else 0)
    bounds = mask.getbbox()
    if not bounds:
        return None
    shape = ImageOps.contain(mask.crop(bounds), (48, 48), Image.Resampling.NEAREST)
    canvas = Image.new("L", (48, 48))
    canvas.paste(shape, ((48-shape.width)//2, (48-shape.height)//2))
    return canvas


references = {name: [silhouette(reference_icon(name, width)) for width in (3, 5, 7)]
              for name in ("Search", "Cart")}


def suggest(image):
    shape = silhouette(image)
    if shape is None:
        return "unknown"
    scores = []
    for name, variants in references.items():
        best = 0
        for template in variants:
            overlap = ImageStat.Stat(ImageChops.darker(shape, template)).sum[0]
            union = ImageStat.Stat(ImageChops.lighter(shape, template)).sum[0]
            best = max(best, overlap / union)
        scores.append((best, name))
    scores.sort(reverse=True)
    score, name = scores[0]
    return name if score >= 0.65 and score - scores[1][0] >= 0.10 else "unknown"


@app.errorhandler(413)
def too_large(error):
    return jsonify(error="Request exceeds 2 MiB"), 413


@app.get("/")
@app.get("/label")
def upload_form():
    return render_template("companion.html", library=False)


@app.get("/library")
def library():
    return render_template("companion.html", library=True)

@app.post("/label")
def label():
    screen_id = request.form.get("screen_id", "")
    control_id = request.form.get("control_id", "")
    upload = request.files.get("image")
    if not screen_id.strip() or not control_id.strip() or upload is None:
        return jsonify(error="Send screen_id, control_id and image"), 400
    try:
        with catch_warnings():
            simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(upload.read()), formats=("PNG", "JPEG", "WEBP")) as icon:
                if icon.width > 1024 or icon.height > 1024:
                    return jsonify(error="Crop must fit within 1024 by 1024 pixels"), 400
                suggestion = suggest(icon)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError,
            Image.DecompressionBombWarning):
        return jsonify(error="Send a readable PNG, JPEG or WebP crop"), 400
    return jsonify(screen_id=screen_id, control_id=control_id, label=suggestion)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8765)



