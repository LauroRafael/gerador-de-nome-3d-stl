"""Preview 3D próprio com z-buffer real (numpy + PIL).

Rasteriza triângulos com z-buffer por pixel, backface culling correto
e sombreamento plano. Sem dependência além do que já existe (numpy, PIL).

Coordenadas: objeto em mm, Z para cima. Câmera ortográfica (CAD).
"""

import math

import numpy as np

try:
    from PIL import Image, ImageDraw
    HAS_PIL = True
except Exception:  # pragma: no cover
    HAS_PIL = False

BASE_COLOR = (43, 43, 43)     # fundo #2b2b2b
TEXT_COLOR = (212, 0, 0)       # nome   #d40000
BG_COLOR = (244, 244, 244)     # #f4f4f4
WIRE_COLOR = (0, 0, 0)
LIGHT = (-0.35, -0.55, 0.75)   # direção da luz no espaço da vista


def _norm_rows(v):
    n = np.linalg.norm(v, axis=1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def render_mesh_image(tris_base, tris_text, width, height,
                      yaw=-60.0, elev=28.0, zoom=1.0,
                      show_base=True, show_text=True, wireframe=False,
                      pan=(0.0, 0.0), bg=BG_COLOR):
    """Rasteriza as malhas e devolve PIL.Image.

    tris_*: (N,3,3) float ou None. yaw/elev graus. zoom: 1 = cabe na tela.
    """
    w, h = max(int(width), 8), max(int(height), 8)
    img = Image.new("RGB", (w, h), bg) if HAS_PIL else None
    if not HAS_PIL:
        return img

    parts = []
    if show_base and tris_base is not None and len(tris_base):
        parts.append((np.asarray(tris_base, dtype=np.float32), BASE_COLOR))
    if show_text and tris_text is not None and len(tris_text):
        parts.append((np.asarray(tris_text, dtype=np.float32), TEXT_COLOR))
    if not parts:
        return img

    all_v = np.vstack([t.reshape(-1, 3) for t, _ in parts])
    center = (all_v.min(axis=0) + all_v.max(axis=0)) / 2
    span = float(max(np.ptp(all_v[:, 0]), np.ptp(all_v[:, 1]), 1e-6))

    # Rotação da câmera: Rx(90-elev) @ Rz(yaw). Câmera olha ao longo de +Y'.
    a = math.radians(yaw)
    rz = np.array([[math.cos(a), -math.sin(a), 0.0],
                   [math.sin(a),  math.cos(a), 0.0],
                   [0.0,          0.0,         1.0]], dtype=np.float32)
    b = math.radians(90.0 - elev)
    rx = np.array([[1.0, 0.0,        0.0       ],
                   [0.0, math.cos(b), -math.sin(b)],
                   [0.0, math.sin(b),  math.cos(b)]], dtype=np.float32)
    r = rx @ rz
    # Direção da câmera (de objeto p/ câmera) no espaço do objeto:
    # câmera está em -Y' olhando para +Y', então direção p/ câmera = -eixo Y do espaço vista
    view_dir_view = np.array([0.0, -1.0, 0.0], dtype=np.float32)
    view_dir_obj = view_dir_view @ r.T  # direção no espaço do objeto

    scale = min(w, h) / (span * 1.18) * float(zoom)
    cx, cy = w / 2.0 + pan[0], h / 2.0 + pan[1]

    light = np.array(LIGHT, dtype=np.float32)
    light = light / max(float(np.linalg.norm(light)), 1e-12)

    zbuf = np.full((h, w), np.inf, dtype=np.float64)
    cbuf = np.empty((h, w, 3), dtype=np.uint8)
    cbuf[:, :] = np.asarray(bg, dtype=np.uint8)
    wire_segs = [] if wireframe else None

    for tris, color in parts:
        v = (tris - center) @ r.T                # (N,3,3) espaço da vista
        x = v[:, :, 0].astype(np.float64)
        y = v[:, :, 1].astype(np.float64)
        z = v[:, :, 2].astype(np.float64)
        sx = (x * scale + cx).astype(np.float64)
        sy = (cy - z * scale).astype(np.float64)
        depth = y                                # menor = mais perto (câmera em -Y')

        # Normal de cada triângulo no espaço da vista
        e1 = v[:, 1] - v[:, 0]
        e2 = v[:, 2] - v[:, 0]
        n = np.cross(e1, e2)
        nl = np.linalg.norm(n, axis=1)
        keep = nl > 1e-12
        n = n / np.maximum(nl[:, None], 1e-12)
        # Backface culling: face visível se normal aponta p/ câmera
        keep = keep & (n @ view_dir_view > 1e-6)

        idx = np.nonzero(keep)[0]
        if len(idx) == 0:
            continue
        shade = 0.45 + 0.55 * np.clip(n[idx] @ light, 0.0, 1.0)
        base_col = np.array(color, dtype=np.float32)
        cols = np.clip(base_col[None, :] * shade[:, None], 0, 255).astype(np.uint8)

        sxi = sx[idx]          # (M,3)
        syi = sy[idx]
        dep = depth[idx]       # (M,3)
        # Ordena triângulos longe -> perto (ajuda z-buffer e wireframe)
        order = np.argsort(dep.mean(axis=1), kind="stable")[::-1]

        for k in order:
            px0, px1, px2 = float(sxi[k, 0]), float(sxi[k, 1]), float(sxi[k, 2])
            py0, py1, py2 = float(syi[k, 0]), float(syi[k, 1]), float(syi[k, 2])
            x0 = int(math.floor(min(px0, px1, px2)))
            x1 = int(math.ceil(max(px0, px1, px2)))
            if x1 < 0 or x0 >= w:
                continue
            y0 = int(math.floor(min(py0, py1, py2)))
            y1 = int(math.ceil(max(py0, py1, py2)))
            if y1 < 0 or y0 >= h:
                continue

            den = (py1 - py2) * (px0 - px2) + (px2 - px1) * (py0 - py2)
            if abs(den) < 1e-12:
                continue

            x0c, x1c = max(x0, 0), min(x1, w - 1)
            y0c, y1c = max(y0, 0), min(y1, h - 1)
            if x1c < x0c or y1c < y0c:
                continue

            gx = np.arange(x0c, x1c + 1, dtype=np.float64) + 0.5
            gy = np.arange(y0c, y1c + 1, dtype=np.float64) + 0.5
            gx, gy = np.meshgrid(gx, gy)

            l1 = ((py1 - py2) * (gx - px2) + (px2 - px1) * (gy - py2)) / den
            l2 = ((py2 - py0) * (gx - px2) + (px0 - px2) * (gy - py2)) / den
            l3 = 1.0 - l1 - l2
            inside = (l1 >= -1e-9) & (l2 >= -1e-9) & (l3 >= -1e-9)
            if not inside.any():
                continue

            d = l1 * dep[k, 0] + l2 * dep[k, 1] + l3 * dep[k, 2]
            sub_z = zbuf[y0c:y1c + 1, x0c:x1c + 1]
            # epsilon evita z-fighting entre faces coplanares da base
            upd = inside & (d < sub_z - 1e-5)
            if not upd.any():
                continue
            sub_z[upd] = d[upd]
            sub_c = cbuf[y0c:y1c + 1, x0c:x1c + 1]
            sub_c[upd] = cols[k]

            if wireframe:
                wire_segs.append(((px0, py0), (px1, py1), (px2, py2)))

    out = Image.fromarray(cbuf)
    if wire_segs:
        draw = ImageDraw.Draw(out)
        for p0, p1, p2 in wire_segs:
            draw.line([p0, p1, p2, p0], fill=WIRE_COLOR, width=1)
    return out


def render_mesh_image_draft(tris_base, tris_text, width, height,
                            yaw=-60.0, elev=28.0, zoom=1.0,
                            show_base=True, show_text=True, wireframe=False,
                            pan=(0.0, 0.0), bg=BG_COLOR):
    """Rascunho rápido (painter do PIL) p/ arrastar/girar/zoom.

    ~10x mais rápido que o z-buffer porque desenha em C (ImageDraw),
    ordenando triângulos longe->perto. Pode ter pequenos artefatos de
    ordenação em interseções — por isso só vale durante o gesto; ao
    soltar, `render_mesh_image` (z-buffer) redesenha o frame final.
    """
    w, h = max(int(width), 8), max(int(height), 8)
    img = Image.new("RGB", (w, h), bg) if HAS_PIL else None
    if not HAS_PIL:
        return img
    parts = []
    if show_base and tris_base is not None and len(tris_base):
        parts.append((np.asarray(tris_base, dtype=np.float32), BASE_COLOR))
    if show_text and tris_text is not None and len(tris_text):
        parts.append((np.asarray(tris_text, dtype=np.float32), TEXT_COLOR))
    if not parts:
        return img
    all_v = np.vstack([t.reshape(-1, 3) for t, _ in parts])
    center = (all_v.min(axis=0) + all_v.max(axis=0)) / 2
    span = float(max(np.ptp(all_v[:, 0]), np.ptp(all_v[:, 1]), 1e-6))
    a = math.radians(yaw)
    rz = np.array([[math.cos(a), -math.sin(a), 0.0],
                   [math.sin(a), math.cos(a), 0.0],
                   [0.0, 0.0, 1.0]], dtype=np.float32)
    b = math.radians(90.0 - elev)
    rx = np.array([[1.0, 0.0, 0.0],
                   [0.0, math.cos(b), -math.sin(b)],
                   [0.0, math.sin(b), math.cos(b)]], dtype=np.float32)
    r = rx @ rz
    view_dir_view = np.array([0.0, -1.0, 0.0], dtype=np.float32)
    scale = min(w, h) / (span * 1.18) * float(zoom)
    cx, cy = w / 2.0 + pan[0], h / 2.0 + pan[1]
    light = np.array(LIGHT, dtype=np.float32)
    light = light / max(float(np.linalg.norm(light)), 1e-12)

    polys = []
    for tris, color in parts:
        v = (tris - center) @ r.T
        n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
        nl = np.linalg.norm(n, axis=1)
        keep = nl > 1e-12
        n = n / np.maximum(nl[:, None], 1e-12)
        keep = keep & (n @ view_dir_view > 1e-6)
        idx = np.nonzero(keep)[0]
        if len(idx) == 0:
            continue
        sx = v[idx, :, 0] * scale + cx
        sy = cy - v[idx, :, 2] * scale
        dep = v[idx, :, 1]
        shade = 0.45 + 0.55 * np.clip(n[idx] @ light, 0.0, 1.0)
        cols = [tuple(int(c * s) for c in color) for s in shade]
        pts = np.stack([sx, sy], axis=-1).tolist()
        polys.extend(zip(dep.mean(axis=1).tolist(), pts, cols))
    polys.sort(key=lambda x: -x[0])  # longe primeiro
    draw = ImageDraw.Draw(img)
    outline = WIRE_COLOR if wireframe else None
    for _, p, c in polys:
        draw.polygon(p, fill=c, outline=outline)
    return img


class MeshView:
    """Painel Tk com render próprio (PIL/numpy, z-buffer real)."""

    def __init__(self, master, bg="#f4f4f4"):
        import tkinter as tk
        self.bg = bg
        self.frame = tk.Frame(master, bg=bg)
        self.canvas = tk.Canvas(self.frame, bg=bg, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.tris_base = None
        self.tris_text = None
        self.show_base = True
        self.show_text = True
        self.wireframe = False
        self.yaw = -60.0
        self.elev = 28.0
        self.zoom = 1.0
        self.pan = [0.0, 0.0]
        self._drag = None
        self._pan_drag = None
        self._draft = False       # True durante arrasto/zoom/spin (rascunho rápido)
        self._settle_job = None
        self._render_job = None
        self._photo = None
        self._spin = False
        self._spin_job = None

        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag_motion)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<ButtonPress-2>", self._pan_press)
        self.canvas.bind("<B2-Motion>", self._pan_motion)
        self.canvas.bind("<ButtonRelease-2>", self._pan_release)
        self.canvas.bind("<ButtonPress-3>", self._pan_press)
        self.canvas.bind("<B3-Motion>", self._pan_motion)
        self.canvas.bind("<ButtonRelease-3>", self._pan_release)
        self.canvas.bind("<Double-Button-1>", lambda e: self.reset_view())
        self.canvas.bind("<Configure>", lambda e: self.render())
        self.canvas.bind("<Button-4>", lambda e: self.zoom_step(1 / 0.9))
        self.canvas.bind("<Button-5>", lambda e: self.zoom_step(0.9))
        self.canvas.bind("<MouseWheel>", self._on_wheel)

    def pack(self, **kw):
        self.frame.pack(**kw)

    def grid(self, **kw):
        self.frame.grid(**kw)

    def set_meshes(self, tris_base, tris_text):
        self.tris_base = tris_base
        self.tris_text = tris_text
        self.render()

    def set_show(self, base, text):
        self.show_base = bool(base)
        self.show_text = bool(text)
        self.render()

    def set_wireframe(self, on):
        self.wireframe = bool(on)
        self.render()

    def reset_view(self):
        self._cancel_pending()
        self._draft = False
        self.yaw, self.elev, self.zoom = -60.0, 28.0, 1.0
        self.pan = [0.0, 0.0]
        self.render()

    def zoom_step(self, factor):
        self.zoom = min(8.0, max(0.15, self.zoom * factor))
        self._draft = True
        self._schedule()
        self._finish_soon()

    def set_spin(self, on):
        self._spin = bool(on)
        if on:
            self._spin_tick()
        else:
            if self._spin_job:
                try:
                    self.frame.after_cancel(self._spin_job)
                except Exception:
                    pass
                self._spin_job = None
            self._draft = False
            self.render()

    def _cancel_pending(self):
        for attr in ("_render_job", "_settle_job"):
            job = getattr(self, attr, None)
            if job:
                try:
                    self.frame.after_cancel(job)
                except Exception:
                    pass
                setattr(self, attr, None)

    def _finish_soon(self):
        """Após parar o gesto, redesenha em qualidade total."""
        if self._settle_job:
            try:
                self.frame.after_cancel(self._settle_job)
            except Exception:
                pass
        try:
            self._settle_job = self.frame.after(200, self._settle)
        except Exception:
            pass

    def _settle(self):
        self._settle_job = None
        self._draft = False
        self.render()

    def _press(self, e):
        self._drag = (e.x, e.y, self.yaw, self.elev)

    def _drag_motion(self, e):
        if not self._drag:
            return
        x0, y0, yaw0, elev0 = self._drag
        self.yaw = yaw0 + (e.x - x0) * 0.5
        # Vertical trackball: arrastar p/ baixo inclina o topo p/ baixo
        # (elev diminui); o sinal + fazia o topo subir contra o mouse.
        self.elev = min(89.0, max(-89.0, elev0 - (e.y - y0) * 0.4))
        self._draft = True
        self._schedule()

    def _release(self, e):
        self._drag = None
        self._cancel_pending()
        self._draft = False
        self.render()

    def _pan_release(self, e):
        self._pan_drag = None
        self._cancel_pending()
        self._draft = False
        self.render()

    def _pan_press(self, e):
        self._pan_drag = (e.x, e.y, self.pan[0], self.pan[1])

    def _pan_motion(self, e):
        if not self._pan_drag:
            return
        x0, y0, px, py = self._pan_drag
        self.pan = [px + (e.x - x0), py + (e.y - y0)]
        self._draft = True
        self._schedule()

    def _on_wheel(self, e):
        try:
            d = e.delta
        except Exception:
            d = 0
        self.zoom_step(1 / 0.9 if d > 0 else 0.9)

    def _spin_tick(self):
        if not self._spin:
            return
        self.yaw = (self.yaw + 2.0) % 360.0
        self._draft = True
        self.render()
        try:
            self._spin_job = self.frame.after(60, self._spin_tick)
        except Exception:
            pass

    def _schedule(self):
        # Throttle ~30fps: um render pendente por vez, sempre com os
        # ângulos mais recentes (evita fila de frames atrasados).
        if self._render_job:
            return
        try:
            self._render_job = self.frame.after(30, self.render)
        except Exception:
            self.render()

    def render(self):
        self._render_job = None
        try:
            w = self.canvas.winfo_width()
            h = self.canvas.winfo_height()
        except Exception:
            return
        if w < 8 or h < 8:
            return
        renderer = render_mesh_image_draft if self._draft else render_mesh_image
        img = renderer(
            self.tris_base, self.tris_text, w, h,
            yaw=self.yaw, elev=self.elev, zoom=self.zoom,
            show_base=self.show_base, show_text=self.show_text,
            wireframe=self.wireframe, pan=tuple(self.pan))
        try:
            from PIL import ImageTk
            self._photo = ImageTk.PhotoImage(img)
            self.canvas.delete("all")
            self.canvas.create_image(0, 0, anchor="nw", image=self._photo)
        except Exception:
            pass
