"""Offline verification of the socket, renderer, request mediation and viewport."""
import base64
import io
import json
import socket

from PIL import Image

url = "https://preview.example.org/"
html = b"""<title>Offline fixture</title>
<body style="background:teal"><img src="/asset.png"></body>"""
with socket.socket(socket.AF_UNIX) as sock:
    sock.settimeout(40)
    sock.connect("/run/jasper-preview.sock")
    with sock.makefile("rb") as stream:
        def send(body, mime):
            message = dict(url=url, data=base64.b64encode(body).decode(), headers={"content-type":mime})
            sock.sendall(json.dumps(message).encode()+b"\n")

        send(html,"text/html")
        assert json.loads(stream.readline(4096)) == {"get":url+"asset.png"}
        png = io.BytesIO()
        Image.new("RGB",(60,60),"red").save(png,format="PNG")
        send(png.getvalue(),"image/png")
        data = json.loads(stream.readline(1500000))["image"]
        with Image.open(io.BytesIO(base64.b64decode(data))) as im:
            assert im.size == (1440,900) and im.format == "WEBP"
            assert im.getpixel((30,30))[0] > 220 and im.getpixel((600,500))[0] < 30
print("Isolated website preview renderer verified.")
