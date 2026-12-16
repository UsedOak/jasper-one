"""Generate fictional documents and artwork in the disposable browser test directory."""
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

dest = Path(os.environ["SAMPLES"])
(dest / "Campaign" / "Spring").mkdir(parents=True)
for index, (name, color, light) in enumerate([
        ("Site survey", "#1762df", "#bbdcff"), ("Service intake", "#13685e", "#a1e3d2"),
        ("Launch review", "#653ccd", "#d7ccff"), ("Asset register", "#0f3f77", "#cbdde9")]):
    image = Image.new("RGB", (710, 920), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 710, 185), color)
    draw.text((44, 35), "JASPER   /   FIELD SERIES     0" + str(index+1), "white", font_size=18)
    draw.text((42, 80), name, "white", font_size=56)
    for i, line in enumerate(["Customer details", "Point of contact", "Location", "Requirements", "Review"]):
        y = 226 + 130*i
        draw.text((44, y), line, color, font_size=25)
        draw.rounded_rectangle((44, y+44, 665, y+106), 10, "#f5f7fa", light, 2)
    image.save(dest / (name + ".pdf"), save_all=True, append_images=[image])
    art = Image.new("RGB", (800, 540), light)
    d = ImageDraw.Draw(art)
    d.ellipse((425, 55, 645, 275), "#fff6d1")
    d.polygon([(0, 265), (220, 110+index*26), (600, 385), (0, 540)], color)
    d.polygon([(0, 505), (525, 205), (800, 348), (800, 540), (0, 540)], "#142f50")
    d.polygon([(0, 530), (800, 360), (800, 540)], "#399fc5")
    art.save(dest / (["Lagoon", "Canopy", "Twilight", "Summit"][index]+".png"))
art.save(dest / "Campaign" / "Spring" / "Banner.png")
logo = Image.new("RGB", (500, 500), "#024f61")
d = ImageDraw.Draw(logo)
for i in range(3):
    d.arc((45, 80+62*i, 455, 320+62*i), 194, 346, "#7aefda", 36)
logo.save(dest / "Wave.png")
