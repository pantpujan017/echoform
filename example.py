import argparse
from io import BytesIO

import requests
from PIL import Image, ImageDraw

from app import reference_icon

parser = argparse.ArgumentParser(description="Send an icon to the running local backend")
parser.add_argument("icon", choices=["Search", "Cart", "triangle"], default="Search", nargs="?")
args = parser.parse_args()
if args.icon == "triangle":
    icon = Image.new("L", (64, 64), 255)
    ImageDraw.Draw(icon).polygon([(32, 4), (58, 58), (6, 58)], fill=0)
else:
    icon = reference_icon(args.icon)
buffer = BytesIO()
icon.save(buffer, format="PNG")
reply = requests.post("http://127.0.0.1:8765/label",
                      data={"screen_id": "home", "control_id": "toolbar-button"},
                      files={"image": ("crop.png", buffer.getvalue(), "image/png")}, timeout=5)
reply.raise_for_status()
print(reply.text.strip())

