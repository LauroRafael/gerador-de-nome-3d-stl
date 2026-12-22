"""Gerador de chaveiro/tag de nome em STL — interface desktop (Tkinter)."""
import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from matplotlib import font_manager
from shapely.geometry import Polygon

from app_info import (APP_NAME, APP_VERSION, APP_DESCRIPTION, APP_AUTHOR,
                      APP_YEAR, APP_WEBSITE, CREDITS)
from nametag_core import Params, build, export_all, make_preview_meshes, mesh_tris

# Render 3D próprio com z-buffer (preview3d.py). Sem matplotlib 3D.
try:
    from preview3d import MeshView, HAS_PIL
    HAS_3D = bool(HAS_PIL)
except Exception:  # pragma: no cover
    MeshView = None
    HAS_3D = False

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "fonts")
GERADOS_DIR = os.path.join(HERE, "Gerados")
PREFER = ("pacifico", "lobster", "script", "brush", "dancing", "vibes", "cursive", "kaushan")


def safe_name(text: str) -> str:
    """Nome seguro para arquivo/pasta a partir do texto digitado."""
    base = (text or "").replace("\n", "_").strip().strip("_")
    base = "".join(ch for ch in base if ch.isalnum() or ch in "_-")
    return base or "nome"


def discover_fonts():
    """Fontes da pasta ./fonts + fontes do sistema. Retorna {nome: caminho}."""
    fonts = {}
    if os.path.isdir(FONT_DIR):
        for f in sorted(os.listdir(FONT_DIR)):
            if f.lower().endswith((".ttf", ".otf")):
                fonts["★ " + os.path.splitext(f)[0]] = os.path.join(FONT_DIR, f)
    for fe in font_manager.fontManager.ttflist:
        if fe.fname.lower().endswith((".ttf", ".otf")):
            fonts.setdefault(f"{fe.name} ({fe.style})", fe.fname)
    return fonts


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} v{APP_VERSION} — {APP_DESCRIPTION}")
        self.geometry("1180x800")
        self.minsize(960, 660)
        self.fonts = discover_fonts()
        self._job = None
        self._job3d = None
        self._seq3d = 0
        self._view = None        # (scale, ox, oy) mm -> pixel
        self._dragging = False
        self.vars = {}
        # estado 3D (o MeshView guarda yaw/elev/zoom; aqui só o cache)
        self._tris_base = None
        self._tris_text = None
        self._faces_info = ""
        self._view3d = None
        self._ext_view = None
        self._ext_win = None
        self._build_ui()
        self.refresh()
        self._request_3d()

    # ---------- UI ----------
    def _build_ui(self):
        side = ttk.Frame(self, padding=10)
        side.pack(side="left", fill="y")

        right = ttk.Frame(self)
        right.pack(side="right", fill="both", expand=True)
        self.nb = ttk.Notebook(right)
        self.nb.pack(fill="both", expand=True)

        footer = ttk.Frame(right, padding=(8, 4))
        footer.pack(side="bottom", fill="x")
        ttk.Label(footer, text=f"{APP_NAME} v{APP_VERSION}  •  © {APP_YEAR} {APP_AUTHOR}",
                  foreground="#666").pack(side="left")
        ttk.Button(footer, text="Sobre…", command=self.show_about).pack(side="right")

        tab2d = ttk.Frame(self.nb)
        tab3d = ttk.Frame(self.nb)
        self.nb.add(tab2d, text="2D — posicionar furo")
        self.nb.add(tab3d, text="3D — órbita livre")

        # --- aba 2D (canvas original) ---
        self.canvas = tk.Canvas(tab2d, bg="#f4f4f4", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.redraw())
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", lambda e: setattr(self, "_dragging", False))

        # --- aba 3D (render próprio com z-buffer: MeshView) ---
        if HAS_3D:
            bar = ttk.Frame(tab3d, padding=(8, 6))
            bar.pack(side="top", fill="x")
            ttk.Button(bar, text="⟲ Resetar vista", command=self._reset_view).pack(side="left", padx=2)
            self.wire_var = tk.BooleanVar(value=False)
            ttk.Checkbutton(bar, text="Wireframe", variable=self.wire_var,
                            command=self._apply_show).pack(side="left", padx=6)
            self.spin_var = tk.BooleanVar(value=False)
            ttk.Checkbutton(bar, text="Girar sozinho", variable=self.spin_var,
                            command=self._toggle_spin).pack(side="left", padx=6)
            self.show_base_var = tk.BooleanVar(value=True)
            self.show_text_var = tk.BooleanVar(value=True)
            ttk.Checkbutton(bar, text="Fundo", variable=self.show_base_var,
                            command=self._apply_show).pack(side="left", padx=2)
            ttk.Checkbutton(bar, text="Nome", variable=self.show_text_var,
                            command=self._apply_show).pack(side="left", padx=2)
            ttk.Button(bar, text="Abrir em janela ⧉", command=self._open_3d_window).pack(side="right", padx=2)
            ttk.Button(bar, text="Zoom +", width=7, command=self._zoom_in).pack(side="right", padx=1)
            ttk.Button(bar, text="Zoom −", width=7, command=self._zoom_out).pack(side="right", padx=1)

            self._view3d = MeshView(tab3d, bg="#f4f4f4")
            self._view3d.pack(fill="both", expand=True)
            self.label3d = ttk.Label(tab3d, text="Arraste: orbitar • scroll: zoom • botão direito: mover • duplo-clique: recentralizar",
                                     foreground="#555", padding=(8, 4))
            self.label3d.pack(side="bottom", fill="x")
        else:
            ttk.Label(tab3d, text="Preview 3D indisponível: PIL não encontrada (instale pillow).",
                      foreground="red", padding=20).pack()
            self._view3d = None

        ttk.Label(side, text="Texto (Enter = nova linha)").pack(anchor="w")
        self.txt = tk.Text(side, width=30, height=2, font=("TkDefaultFont", 12))
        self.txt.insert("1.0", "Camila")
        self.txt.pack(fill="x", pady=(0, 6))
        self.txt.bind("<KeyRelease>", lambda e: self.schedule())

        ttk.Label(side, text="Fonte").pack(anchor="w")
        names = list(self.fonts.keys())
        default = next((n for n in names if n.startswith("★ Pacifico")), None) or \
            next((n for n in names if any(k in n.lower() for k in PREFER)), names[0] if names else "")
        self.font_var = tk.StringVar(value=default)
        cb = ttk.Combobox(side, textvariable=self.font_var, values=names, width=32)
        cb.pack(fill="x")
        cb.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        cb.bind("<Return>", lambda e: self.refresh())
        ttk.Button(side, text="Escolher arquivo .ttf/.otf…", command=self.browse_font).pack(fill="x", pady=(2, 8))

        def num(label, key, val, lo, hi, step):
            f = ttk.Frame(side)
            f.pack(fill="x", pady=1)
            ttk.Label(f, text=label, width=24).pack(side="left")
            v = tk.DoubleVar(value=val)
            self.vars[key] = v
            sp = ttk.Spinbox(f, from_=lo, to=hi, increment=step, textvariable=v, width=8,
                             command=self.schedule)
            sp.pack(side="right")
            sp.bind("<KeyRelease>", lambda e: self.schedule())
            return v

        num("Tamanho da fonte (mm)", "font_size", 20, 4, 200, 1)
        num("Margem do fundo (mm)", "margin", 2, 0, 20, 0.5)
        num("Suavizar vãos (mm)", "smooth", 1.5, 0, 10, 0.5)
        num("Altura do fundo (mm)", "base_h", 2, 0.4, 20, 0.2)
        num("Altura do nome (mm)", "text_h", 1.5, 0.2, 20, 0.2)
        num("Engrossar letras (mm)", "text_expand", 0.2, 0, 1, 0.05)

        ttk.Separator(side).pack(fill="x", pady=8)
        ttk.Label(side, text="Chanfro / acabamento (topo)").pack(anchor="w")

        self.text_bevel_on = tk.BooleanVar(value=False)
        ttk.Checkbutton(side, text="Chanfro no nome", variable=self.text_bevel_on,
                        command=self.schedule).pack(anchor="w")
        num("Tam. chanfro nome (mm)", "text_bevel", 0.5, 0, 5, 0.1)
        br1 = ttk.Frame(side)
        br1.pack(fill="x", pady=1)
        ttk.Label(br1, text="Tipo chanfro nome", width=24).pack(side="left")
        self.text_bevel_type = tk.StringVar(value="arredondado")
        cb1 = ttk.Combobox(br1, textvariable=self.text_bevel_type,
                            values=["arredondado", "reto (45°)"], width=10, state="readonly")
        cb1.pack(side="right")
        cb1.bind("<<ComboboxSelected>>", lambda e: self.schedule())

        self.base_bevel_on = tk.BooleanVar(value=False)
        ttk.Checkbutton(side, text="Chanfro no fundo", variable=self.base_bevel_on,
                        command=self.schedule).pack(anchor="w", pady=(4, 0))
        num("Tam. chanfro fundo (mm)", "base_bevel", 0.6, 0, 5, 0.1)
        br2 = ttk.Frame(side)
        br2.pack(fill="x", pady=1)
        ttk.Label(br2, text="Tipo chanfro fundo", width=24).pack(side="left")
        self.base_bevel_type = tk.StringVar(value="arredondado")
        cb2 = ttk.Combobox(br2, textvariable=self.base_bevel_type,
                            values=["arredondado", "reto (45°)"], width=10, state="readonly")
        cb2.pack(side="right")
        cb2.bind("<<ComboboxSelected>>", lambda e: self.schedule())

        self.fill_inner = tk.BooleanVar(value=True)
        ttk.Checkbutton(side, text="Preencher miolos (ex.: dentro do 'a')",
                        variable=self.fill_inner, command=self.schedule).pack(anchor="w", pady=2)

        ttk.Separator(side).pack(fill="x", pady=8)
        self.hole_on = tk.BooleanVar(value=True)
        ttk.Checkbutton(side, text="Furo para chaveiro/fita", variable=self.hole_on,
                        command=self.schedule).pack(anchor="w")
        num("Diâmetro do furo (mm)", "hole_d", 4, 1, 20, 0.5)
        num("Parede em volta (mm)", "hole_wall", 2, 0.8, 10, 0.5)
        hx = num("Furo X (mm)", "hole_x", -30, -300, 300, 1)
        hy = num("Furo Y (mm)", "hole_y", 8, -300, 300, 1)

        pf = ttk.Frame(side)
        pf.pack(fill="x", pady=3)
        for lbl, pos in (("◀ Esq.", "L"), ("▲ Topo", "T"), ("Dir. ▶", "R"), ("▼ Base", "B")):
            ttk.Button(pf, text=lbl, width=7, command=lambda p=pos: self.preset(p)).pack(side="left", padx=1)
        ttk.Label(side, text="Dica: aba 2D arrasta o furo • aba 3D arrasta para orbitar.",
                  foreground="#666", wraplength=260).pack(anchor="w")

        ttk.Separator(side).pack(fill="x", pady=8)
        ttk.Button(side, text="Gerar STL…", command=self.export).pack(fill="x", ipady=6)
        ttk.Button(side, text="Salvar direto em /Gerados/Nome",
                   command=self.export_quick).pack(fill="x", pady=(4, 0))
        self.info = ttk.Label(side, text="", foreground="#444", wraplength=260)
        self.info.pack(anchor="w", pady=6)

    # ---------- parâmetros ----------
    def params(self):
        g = lambda k: float(self.vars[k].get())
        tb = "redondo" if self.text_bevel_type.get().startswith("arred") else "reto"
        bb = "redondo" if self.base_bevel_type.get().startswith("arred") else "reto"
        return Params(
            text=self.txt.get("1.0", "end").strip("\n"),
            font_path=self.fonts.get(self.font_var.get(), self.font_var.get() if os.path.isfile(self.font_var.get()) else ""),
            font_size=g("font_size"), margin=g("margin"), smooth=g("smooth"),
            fill_inner=self.fill_inner.get(), base_h=g("base_h"), text_h=g("text_h"),
            text_expand=g("text_expand"),
            text_bevel_on=self.text_bevel_on.get(),
            text_bevel=max(0.0, g("text_bevel")), text_bevel_type=tb,
            base_bevel_on=self.base_bevel_on.get(),
            base_bevel=max(0.0, g("base_bevel")), base_bevel_type=bb,
            hole_on=self.hole_on.get(), hole_d=g("hole_d"), hole_wall=g("hole_wall"),
            hole_x=g("hole_x"), hole_y=g("hole_y"))

    def schedule(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(150, self.refresh)
        if self._job3d:
            self.after_cancel(self._job3d)
        self._job3d = self.after(350, self._request_3d)

    def show_about(self):
        messagebox.showinfo(f"Sobre {APP_NAME}", CREDITS)

    def browse_font(self):
        f = filedialog.askopenfilename(title="Escolha a fonte",
                                       filetypes=[("Fontes", "*.ttf *.otf"), ("Todos", "*.*")])
        if f:
            name = "📁 " + os.path.basename(f)
            self.fonts[name] = f
            self.font_var.set(name)
            self.refresh()

    def preset(self, pos):
        """Posiciona o furo nas bordas do texto atual."""
        try:
            p = self.params()
            t, _ = build(Params(**{**p.__dict__, "hole_on": False}))
            minx, miny, maxx, maxy = t.bounds
            r = p.hole_d / 2 + p.hole_wall
            cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
            x, y = {"L": (minx - r * 0.2, maxy - r * 0.2),
                    "R": (maxx + r * 0.2, maxy - r * 0.2),
                    "T": (cx, maxy + r * 0.2),
                    "B": (cx, miny - r * 0.2)}[pos]
            self.vars["hole_x"].set(round(x, 1))
            self.vars["hole_y"].set(round(y, 1))
            self.refresh()
        except Exception as e:
            self.info.config(text=f"Erro: {e}")

    # ---------- desenho ----------
    def refresh(self):
        self._job = None
        try:
            self.p = self.params()
            self.t, self.b = build(self.p)
            self.info.config(text="")
        except Exception as e:
            self.t = self.b = Polygon()
            self.info.config(text=f"Erro: {e}")
        self.redraw()
        self._request_3d()

    def _polys(self, g):
        if g.is_empty:
            return []
        return [g] if g.geom_type == "Polygon" else list(g.geoms)

    def redraw(self):
        c = self.canvas
        c.delete("all")
        if not hasattr(self, "b") or self.b.is_empty:
            return
        minx, miny, maxx, maxy = self.b.bounds
        W, H = max(c.winfo_width(), 50), max(c.winfo_height(), 50)
        pad = 40
        s = min((W - 2 * pad) / max(maxx - minx, 1e-6), (H - 2 * pad) / max(maxy - miny, 1e-6))
        ox = W / 2 - s * (minx + maxx) / 2
        oy = H / 2 + s * (miny + maxy) / 2
        self._view = (s, ox, oy)
        tp = lambda x, y: (ox + x * s, oy - y * s)

        def flat(coords):
            out = []
            for x, y in coords:
                out.extend(tp(x, y))
            return out

        for poly in self._polys(self.b):
            c.create_polygon(flat(poly.exterior.coords), fill="#1c1c1c", outline="")
            for i in poly.interiors:   # furo: mostra o fundo do canvas
                c.create_polygon(flat(i.coords), fill="#f4f4f4", outline="#888")
        for poly in self._polys(self.t):
            c.create_polygon(flat(poly.exterior.coords), fill="#d40000", outline="")
            for i in poly.interiors:
                c.create_polygon(flat(i.coords), fill="#1c1c1c", outline="")
        # indica o topo do chanfro (face superior menor) com contorno tracejado
        try:
            if getattr(self.p, "text_bevel_on", False) and self.p.text_bevel > 0.01:
                top = self.t.buffer(-self.p.text_bevel, join_style=1, resolution=16)
                for poly in self._polys(top):
                    c.create_polygon(flat(poly.exterior.coords), fill="", outline="#ff99bb",
                                     width=1, dash=(5, 3))
            if getattr(self.p, "base_bevel_on", False) and self.p.base_bevel > 0.01:
                btop = self.b.buffer(-self.p.base_bevel, join_style=1, resolution=16)
                for poly in self._polys(btop):
                    c.create_polygon(flat(poly.exterior.coords), fill="", outline="#999999",
                                     width=1, dash=(5, 3))
        except Exception:
            pass
        if self.p.hole_on:
            x, y = tp(self.p.hole_x, self.p.hole_y)
            r = self.p.hole_d / 2 * s
            c.create_oval(x - r, y - r, x + r, y + r, outline="#00aaff", width=2, dash=(3, 2))
        w, h = maxx - minx, maxy - miny
        c.create_text(10, H - 10, anchor="sw", fill="#555",
                      text=f"Tamanho final: {w:.1f} × {h:.1f} × {self.p.base_h + self.p.text_h:.1f} mm")

    # ---------- preview 3D (render próprio, z-buffer real) ----------
    def _request_3d(self):
        """Debounce + thread: gera malha leve sem travar a digitação."""
        self._job3d = None
        if not HAS_3D:
            return
        if not hasattr(self, "p"):
            return
        self._seq3d += 1
        seq = self._seq3d
        try:
            p = self.p
        except Exception:
            return
        if hasattr(self, "label3d"):
            self.label3d.config(text="Atualizando 3D…")
        threading.Thread(target=self._build_3d_worker, args=(seq, p), daemon=True).start()

    def _build_3d_worker(self, seq, p):
        try:
            base_m, text_m = make_preview_meshes(p)
            tb = mesh_tris(base_m)
            tt = mesh_tris(text_m)
            nb = 0 if tb is None else len(tb)
            nt = 0 if tt is None else len(tt)
            info = f"{nb + nt} tris • {p.base_h + p.text_h:.1f} mm Z"
            err = None
            if tb is None and tt is None:
                err = "Nada para mostrar no 3D."
        except Exception as e:  # noqa: BLE001
            tb, tt, info, err = None, None, "", str(e)
        self.after(0, lambda: self._apply_3d(seq, tb, tt, info, err))

    def _apply_3d(self, seq, tb, tt, info, err):
        if seq != self._seq3d:
            return  # job obsoleto: usuário já digitou mais
        self._tris_base = tb
        self._tris_text = tt
        self._faces_info = info
        if err and (tb is None and tt is None):
            if hasattr(self, "label3d"):
                self.label3d.config(text=f"3D: {err}")
            return
        for view in (self._view3d, self._ext_view):
            try:
                if view is not None:
                    view.set_meshes(tb, tt)
            except Exception:
                pass
        if hasattr(self, "label3d"):
            base_txt = ("Arraste: orbitar • scroll: zoom • botão direito: mover"
                        " • duplo-clique: recentralizar")
            if self._faces_info:
                base_txt += f"  •  {self._faces_info}"
            self.label3d.config(text=base_txt)

    def _views(self):
        vs = []
        if getattr(self, "_view3d", None) is not None:
            vs.append(self._view3d)
        try:
            if self._ext_view is not None and self._ext_win is not None \
                    and self._ext_win.winfo_exists():
                vs.append(self._ext_view)
        except Exception:
            pass
        return vs

    def _apply_show(self):
        b = self.show_base_var.get()
        t = self.show_text_var.get()
        w = self.wire_var.get()
        for view in self._views():
            try:
                view.set_show(b, t)
                view.set_wireframe(w)
            except Exception:
                pass

    def _reset_view(self):
        for view in self._views():
            try:
                view.reset_view()
            except Exception:
                pass

    def _zoom_in(self):
        for view in self._views():
            try:
                view.zoom_step(1 / 0.85)
            except Exception:
                pass

    def _zoom_out(self):
        for view in self._views():
            try:
                view.zoom_step(0.85)
            except Exception:
                pass

    def _toggle_spin(self):
        on = self.spin_var.get()
        for view in self._views():
            try:
                view.set_spin(on)
            except Exception:
                pass

    def _open_3d_window(self):
        if not HAS_3D:
            return
        if self._ext_win is not None:
            try:
                if self._ext_win.winfo_exists():
                    self._ext_win.lift()
                    self._ext_win.focus_force()
                    return
            except Exception:
                pass
        win = tk.Toplevel(self)
        win.title("Preview 3D — janela separada (acompanha os parâmetros)")
        win.geometry("640x560")
        self._ext_win = win
        self._ext_view = MeshView(win, bg="#f4f4f4")
        self._ext_view.pack(fill="both", expand=True)
        try:
            self._ext_view.set_show(self.show_base_var.get(),
                                    self.show_text_var.get())
            self._ext_view.set_wireframe(self.wire_var.get())
            self._ext_view.set_meshes(self._tris_base, self._tris_text)
            self._ext_view.set_spin(self.spin_var.get())
        except Exception:
            pass
        ttk.Label(win, text="Arraste: orbitar • scroll: zoom • acompanha a aba 3D",
                  foreground="#555", padding=(8, 4)).pack(side="bottom", fill="x")

        def _on_close():
            try:
                for view in (self._ext_view,):
                    try:
                        if view is not None:
                            view.set_spin(False)
                    except Exception:
                        pass
                win.destroy()
            finally:
                self._ext_win = None
                self._ext_view = None

        win.protocol("WM_DELETE_WINDOW", _on_close)

    # ---------- arrastar furo ----------
    def _to_mm(self, px, py):
        s, ox, oy = self._view
        return (px - ox) / s, (oy - py) / s

    def _press(self, e):
        if not self._view or not self.p.hole_on:
            return
        x, y = self._to_mm(e.x, e.y)
        r = self.p.hole_d / 2 + self.p.hole_wall
        if (x - self.p.hole_x) ** 2 + (y - self.p.hole_y) ** 2 <= r * r:
            self._dragging = True
        else:  # clique fora: move o furo para lá
            self._dragging = True
            self._drag(e)

    def _drag(self, e):
        if not self._dragging or not self._view:
            return
        x, y = self._to_mm(e.x, e.y)
        self.vars["hole_x"].set(round(x, 1))
        self.vars["hole_y"].set(round(y, 1))
        self.schedule()

    # ---------- exportar ----------
    def export(self):
        """Janela 'Salvar como' que já sugere /Gerados/<Nome>/<Nome>.stl.

        Mesmo que o diálogo do sistema não mostre o botão 'Criar pasta',
        basta digitar uma pasta nova no caminho (ex.: .../Gerados/Kamila/...)
        que ela é criada automaticamente via os.makedirs.
        Se salvar direto em /Gerados/, embrulhamos em uma subpasta /Gerados/<Nome>/.
        """
        p = self.params()
        name = safe_name(p.text)
        os.makedirs(GERADOS_DIR, exist_ok=True)
        suggestion_dir = os.path.join(GERADOS_DIR, name)
        os.makedirs(suggestion_dir, exist_ok=True)

        path = filedialog.asksaveasfilename(
            title="Salvar STL — pode digitar uma pasta nova que ela será criada",
            defaultextension=".stl",
            initialdir=suggestion_dir,
            initialfile=name + ".stl",
            filetypes=[("STL", "*.stl")])
        if not path:
            return
        if not path.lower().endswith(".stl"):
            path += ".stl"
        try:
            # Garante que a pasta digitada/inexistente seja criada
            # (compensa diálogos sem botão "Nova pasta").
            parent = os.path.dirname(os.path.abspath(path))
            if os.path.abspath(parent) == os.path.abspath(GERADOS_DIR):
                # Salvou direto em /Gerados/ -> organiza em /Gerados/<Nome>/
                stem = os.path.splitext(os.path.basename(path))[0]
                new_dir = os.path.join(GERADOS_DIR, safe_name(stem))
                os.makedirs(new_dir, exist_ok=True)
                path = os.path.join(new_dir, os.path.basename(path))
            else:
                os.makedirs(parent, exist_ok=True)

            files = export_all(p, path)
            messagebox.showinfo("Pronto!", "Arquivos gerados:\n\n" + "\n".join(files) +
                                "\n\nUse o _fundo e o _texto separados para impressão em 2 cores.")
        except Exception as e:
            messagebox.showerror("Erro ao gerar STL", str(e))

    def export_quick(self):
        """Um clique: salva direto em /Gerados/<Nome>/<Nome>.stl (cria a pasta)."""
        p = self.params()
        name = safe_name(p.text)
        try:
            target_dir = os.path.join(GERADOS_DIR, name)
            os.makedirs(target_dir, exist_ok=True)
            path = os.path.join(target_dir, name + ".stl")
            files = export_all(p, path)
            messagebox.showinfo("Pronto!", "Arquivos gerados:\n\n" + "\n".join(files) +
                                "\n\nUse o _fundo e o _texto separados para impressão em 2 cores.")
        except Exception as e:
            messagebox.showerror("Erro ao gerar STL", str(e))


if __name__ == "__main__":
    App().mainloop()
