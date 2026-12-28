"""Aspecto de la app en Linux: tamaño correcto en pantallas de alta densidad y colores claros u oscuros según el
escritorio. En Windows no cambia nada: Tk ya usa el aspecto del sistema.

Tk no mira la escala del escritorio y, encima, las letras sí salen agrandadas: sin ajustar(), la ventana queda
enana y el texto cortado."""

import re
import shutil
import subprocess
import sys
from tkinter import filedialog, font, ttk

LINUX = sys.platform.startswith("linux")
OSCURO = dict(fondo="#0d0e0b", panel="#151712", campo="#1e211a", borde="#343a2c", texto="#ecefe2", suave="#979b8a",
              acento="#c3ee4f", sobre="#12140c", pasa="#2a2f23", elegido="#39451c")
CLARO = dict(fondo="#f3f3ee", panel="#ffffff", campo="#ffffff", borde="#cfcfc4", texto="#16170f", suave="#62645a",
             acento="#1b1d14", sobre="#d4f570", pasa="#e6e6dd", elegido="#dcebaf")


def dpi_del_escritorio():
    """Los puntos por pulgada que pide el escritorio (96 es el 100 %, 192 el 200 %)."""
    try:
        recursos = subprocess.run(["xrdb", "-query"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return 96.0
    dpi = re.search(r"^Xft\.dpi:\s*([\d.]+)", recursos, re.M)
    return min(max(float(dpi[1]), 96.0), 480.0) if dpi else 96.0


def ajustar(raiz):
    """Hace que Tk mida las letras como el escritorio y devuelve por cuánto multiplicar los píxeles."""
    dpi = dpi_del_escritorio()
    raiz.tk.call("tk", "scaling", dpi / 72)
    return dpi / 96


def tema_oscuro():
    try:
        r = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
                           capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return False
    return "dark" in r.stdout


class Estilo:
    """px(n): n píxeles a la escala de la pantalla. colores: los del tema (None en Windows)."""

    def __init__(self, raiz):
        self.raiz, self.escala, self.colores = raiz, 1, None
        if LINUX:
            self.escala = ajustar(raiz)
            self.colores = OSCURO if tema_oscuro() else CLARO
            self._vestir()

    def px(self, *n):
        r = tuple(round(x * self.escala) for x in n)
        return r[0] if len(r) == 1 else r

    def ventana(self, ancho, alto):
        """Tamaño inicial, y uno mínimo en el que cabe todo: nunca se puede encoger hasta cortar algo."""
        self.raiz.update_idletasks()
        tope = self.raiz.winfo_screenwidth(), int(self.raiz.winfo_screenheight() * .9)
        minimo = min(self.raiz.winfo_reqwidth(), tope[0]), min(self.raiz.winfo_reqheight(), tope[1])
        self.raiz.minsize(*minimo)
        w, h = (min(max(self.px(pedido), m), t) for pedido, m, t in zip((ancho, alto), minimo, tope))
        self.raiz.geometry(f"{w}x{h}")

    def texto(self, widget):
        """Los tk.Text no siguen el tema de ttk."""
        if self.colores:
            c = self.colores
            widget.configure(bg=c["campo"], fg=c["texto"], insertbackground=c["texto"], selectbackground=c["elegido"],
                             selectforeground=c["texto"], relief="flat", bd=0, highlightthickness=self.px(1),
                             highlightbackground=c["borde"], highlightcolor=c["acento"], padx=self.px(8), pady=self.px(6))
        return widget

    def _vestir(self):
        c, px, s = self.colores, self.px, ttk.Style(self.raiz)
        for nombre in ("TkDefaultFont", "TkTextFont", "TkHeadingFont", "TkMenuFont", "TkCaptionFont"):
            font.nametofont(nombre, self.raiz).configure(family="Ubuntu", size=11)
        font.nametofont("TkHeadingFont", self.raiz).configure(weight="bold")
        s.theme_use("clam")
        self.raiz.configure(bg=c["fondo"])
        self.raiz.option_add("*Toplevel.background", c["fondo"])
        self.raiz.option_add("*Dialog.background", c["fondo"])
        s.configure(".", background=c["fondo"], foreground=c["texto"], bordercolor=c["borde"], troughcolor=c["fondo"],
                    lightcolor=c["fondo"], darkcolor=c["fondo"], focuscolor=c["acento"], fieldbackground=c["campo"],
                    insertcolor=c["texto"], selectbackground=c["elegido"], selectforeground=c["texto"])
        s.configure("Suave.TLabel", foreground=c["suave"])
        s.configure("TButton", background=c["panel"], lightcolor=c["panel"], darkcolor=c["panel"], padding=px(12, 6),
                    width=0, focusthickness=0)
        s.map("TButton", background=[("disabled", c["fondo"]), ("active", c["pasa"])], lightcolor=[("active", c["pasa"])],
              darkcolor=[("active", c["pasa"])], foreground=[("disabled", c["suave"])], bordercolor=[("focus", c["acento"])])
        p = c["acento"]
        s.configure("Principal.TButton", background=p, foreground=c["sobre"], bordercolor=p, lightcolor=p, darkcolor=p)
        s.map("Principal.TButton", background=[("disabled", c["panel"]), ("active", p)],
              lightcolor=[("disabled", c["panel"]), ("active", p)], darkcolor=[("disabled", c["panel"]), ("active", p)],
              bordercolor=[("disabled", c["borde"])], foreground=[("disabled", c["suave"])])
        s.configure("TEntry", padding=px(8, 6), lightcolor=c["campo"], darkcolor=c["campo"])
        s.map("TEntry", bordercolor=[("focus", c["acento"])], lightcolor=[("focus", c["acento"])])
        alto = font.nametofont("TkDefaultFont", self.raiz).metrics("linespace")
        s.configure("Treeview", background=c["panel"], fieldbackground=c["panel"], rowheight=alto + px(10),
                    borderwidth=0, lightcolor=c["borde"], darkcolor=c["borde"])
        s.map("Treeview", background=[("selected", c["elegido"])], foreground=[("selected", c["texto"])])
        s.configure("Treeview.Heading", background=c["campo"], foreground=c["suave"], padding=px(4, 6), relief="flat",
                    lightcolor=c["campo"], darkcolor=c["campo"])
        s.map("Treeview.Heading", background=[("active", c["pasa"])])
        s.configure("Vertical.TScrollbar", background=c["borde"], lightcolor=c["borde"], darkcolor=c["borde"],
                    bordercolor=c["fondo"], arrowsize=px(12), gripcount=0)
        s.map("Vertical.TScrollbar", background=[("disabled", c["fondo"]), ("active", c["suave"])])
        s.configure("Sash", sashthickness=px(10), gripcount=0)


def _zenity(*opciones):
    """El diálogo de archivos del escritorio; el de Tk en Linux es de otra época. None si no está zenity."""
    if not (LINUX and shutil.which("zenity")):
        return None
    return subprocess.run(["zenity", "--file-selection", *opciones], capture_output=True, text=True).stdout.rstrip("\n")


def elegir_archivos(titulo, tipos, varios=False):
    r = _zenity(f"--title={titulo}", *[f"--file-filter={n} | {p}" for n, p in tipos],
                *(["--multiple", "--separator=\n"] if varios else []))
    if r is None:
        pedir = filedialog.askopenfilenames if varios else filedialog.askopenfilename
        return pedir(title=titulo, filetypes=tipos)
    return tuple(r.splitlines()) if varios else r


def elegir_destino(propuesto, carpeta, extension):
    r = _zenity("--save", "--title=Guardar como", f"--filename={carpeta}/{propuesto}")
    if r is None:
        return filedialog.asksaveasfilename(initialdir=carpeta, initialfile=propuesto, defaultextension=extension,
                                            filetypes=[(extension.upper().lstrip("."), f"*{extension}")])
    return r + extension if r and not r.lower().endswith(extension.lower()) else r
