# Превью-рендеры Регулятора (exec из build_regulator.py или regulator_anims.py; нужны rig, RENDER_DIR).
# Сцена, камера и склейка листов — из render_tick.py (его собственные снимки отключены через __name__).
import os

_saved_name = __name__
__name__ = "__tick_anims__"
exec(open(os.path.join(HERE, "render_tick.py"), encoding="utf-8").read())
__name__ = _saved_name

if __name__ != "__regulator_anims__":
    setup_stage()
    tmp = []
    for nm, yaw, el in (("front", 0, 6), ("side", 90, 4), ("back", 180, 10), ("34", -38, 14)):
        tmp.append(shoot(os.path.join(RENDER_DIR, "_v_%s.png" % nm), yaw, el, (0, 0.0, 1.25), 2.9, (700, 700)))
    sheet(tmp, os.path.join(RENDER_DIR, "views.png"), 2)
    det = [shoot(os.path.join(RENDER_DIR, "_d_head.png"), -25, 6, (0, -0.42, 2.2), 0.42, (600, 600)),
           shoot(os.path.join(RENDER_DIR, "_d_head2.png"), 50, 6, (0, -0.42, 2.2), 0.42, (600, 600)),
           shoot(os.path.join(RENDER_DIR, "_d_chest.png"), -10, 8, (0, -0.25, 1.7), 0.9, (600, 600)),
           shoot(os.path.join(RENDER_DIR, "_d_hand.png"), -80, 5, (-0.5, -0.25, 0.55), 0.6, (600, 600))]
    sheet(det, os.path.join(RENDER_DIR, "details.png"), 2)
    print("RENDER DONE")
