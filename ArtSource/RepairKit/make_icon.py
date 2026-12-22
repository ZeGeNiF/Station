# Иконка ремонтного набора для HUD: белый контур на прозрачном фоне, как ScrapIcon.
# Запуск: blender -b --factory-startup --python make_icon.py
import bpy, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "Assets", "Sprites", "HUD", "RepairKitIcon.png")
N = 256
y, x = np.mgrid[0:N, 0:N].astype(np.float32) + 0.5   # y вниз


def rbox(cx, cy, hw, hh, r):
    """Расстояние до скруглённого прямоугольника (минус — внутри)."""
    qx = np.abs(x - cx) - (hw - r)
    qy = np.abs(y - cy) - (hh - r)
    out = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0))
    return out + np.minimum(np.maximum(qx, qy), 0) - r


def segment(ax, ay, bx, by, r):
    px, py = x - ax, y - ay
    dx, dy = bx - ax, by - ay
    t = np.clip((px * dx + py * dy) / (dx * dx + dy * dy), 0, 1)
    return np.hypot(px - dx * t, py - dy * t) - r


def circle(cx, cy, r):
    return np.hypot(x - cx, y - cy) - r


S = 13.0  # толщина линий
shape = np.full((N, N), 1e9, np.float32)

# корпус ящика — контур
body = rbox(128, 160, 92, 62, 16)
shape = np.minimum(shape, np.abs(body) - S / 2)
# линия крышки
shape = np.minimum(shape, segment(44, 128, 212, 128, S / 2))
# защёлки на линии крышки
for cx in (78, 178):
    shape = np.minimum(shape, rbox(cx, 128, 10, 14, 4))
# ручка — П-образная
handle = rbox(128, 82, 44, 22, 10)
handle_ring = np.abs(handle) - S / 2
handle_ring = np.maximum(handle_ring, y - 98 + 0.0)  # обрезаем низ, ручка уходит в крышку
shape = np.minimum(shape, handle_ring)
# гаечный ключ по диагонали внутри корпуса
wr = segment(102, 194, 146, 154, 7.5)
head = circle(152, 148, 17)
notch = circle(160, 140, 8.5)
wrench = np.minimum(wr, np.maximum(head, -notch))
shape = np.minimum(shape, wrench)

alpha = np.clip(0.5 - shape, 0, 1)
img = np.ones((N, N, 4), np.float32)
img[..., 3] = alpha
img = img[::-1]  # в Blender картинка снизу вверх

im = bpy.data.images.new("RepairKitIcon", N, N, alpha=True)
im.pixels = img.ravel()
im.filepath_raw = os.path.abspath(OUT)
im.file_format = "PNG"
im.save()
print("ICON", os.path.abspath(OUT))
