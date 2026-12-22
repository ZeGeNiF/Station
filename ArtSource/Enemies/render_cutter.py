# Превью-рендеры Резака (exec из build_cutter.py или cutter_anims.py; нужны rig, RENDER_DIR).
# Сцена, камера и склейка листов — из render_tick.py (его собственные снимки отключены через __name__).
import os

_saved_name = __name__
__name__ = "__tick_anims__"
exec(open(os.path.join(HERE, "render_tick.py"), encoding="utf-8").read())
__name__ = _saved_name

if __name__ != "__cutter_anims__":
    setup_stage()
    tmp = []
    for nm, yaw, el in (("front", 0, 6), ("side", 90, 4), ("back", 180, 10), ("34", -38, 14)):
        tmp.append(shoot(os.path.join(RENDER_DIR, "_v_%s.png" % nm), yaw, el, (0, 0.45, 1.35), 3.6, (700, 700)))
    sheet(tmp, os.path.join(RENDER_DIR, "views.png"), 2)
    det = [shoot(os.path.join(RENDER_DIR, "_d_head.png"), -35, 12, (0, -0.55, 2.35), 0.9, (600, 600)),
           shoot(os.path.join(RENDER_DIR, "_d_head2.png"), 90, 5, (0, -0.55, 2.35), 0.9, (600, 600)),
           shoot(os.path.join(RENDER_DIR, "_d_arm.png"), -70, 5, (-0.55, -0.4, 1.3), 1.6, (600, 600)),
           shoot(os.path.join(RENDER_DIR, "_d_34b.png"), 145, 25, (0, 0.5, 1.2), 3.4, (600, 600))]
    sheet(det, os.path.join(RENDER_DIR, "details.png"), 2)
    print("RENDER DONE")
