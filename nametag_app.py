"""Gerador de chaveiro/tag de nome em STL — interface desktop (Tkinter)."""
import os
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from matplotlib import font_manager
from shapely.geometry import Polygon

from nametag_core import Params, build, export_all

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
        self.title("Gerador de Nome 3D (STL)")
        self.geometry("1100x780")
        self.minsize(900, 640)
        self.fonts = discover_fonts()
        self._job = None
        self._view = None        # (scale, ox, oy) mm -> pixel
        self._dragging = False
        self.vars = {}
        self._build_ui()
        self.refresh()

    # ---------- UI ----------
    def _build_ui(self):
        side = ttk.Frame(self, padding=10)
        side.pack(side="left", fill="y")
        self.canvas = tk.Canvas(self, bg="#f4f4f4", highlightthickness=0)
        self.canvas.pack(side="right", fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.redraw())
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", lambda e: setattr(self, "_dragging", False))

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
        ttk.Label(side, text="Dica: arraste o furo no preview com o mouse.",
                  foreground="#666").pack(anchor="w")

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
