import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cairo
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkPixbuf, Gtk, Pango, PangoCairo  # noqa


# Larguras originais (px) para preservar proporções do teclado ABNT2
RAW_KEY_WIDTHS: Dict[str, int] = {
    "esc": 33, "f1": 34, "f2": 33, "f3": 33, "f4": 34,
    "f5": 34, "f6": 33, "f7": 33, "f8": 34,
    "f9": 34, "f10": 33, "f11": 33, "f12": 34,
    "aspas": 34, "1": 33, "2": 32, "3": 33, "4": 33, "5": 32,
    "6": 33, "7": 33, "8": 33, "9": 33, "0": 33, "menos": 34,
    "igual": 32, "backspace": 68,
    "tab": 51, "q": 33, "w": 33, "e": 33, "r": 33, "t": 33,
    "y": 33, "u": 33, "i": 33, "o": 33, "p": 33, "agudo": 33,
    "colchete_esquerdo": 33,
    "capslock": 62, "a": 32, "s": 33, "d": 33, "f": 34, "g": 33,
    "h": 33, "j": 32, "k": 33, "l": 33, "ç": 32, "til": 33,
    "colchete_direito": 33,
    "enter": 52,
    "shift_esquerdo": 50, "barra_esquerda": 33, "z": 33, "x": 33,
    "c": 33, "v": 33, "b": 33, "n": 33, "m": 33, "virgula": 32,
    "ponto": 33, "ponto_virgula": 34, "barra_direita": 33,
    "shift_direito": 51,
    "control_esquerdo": 44, "windows_esquerdo": 44, "alt_esquerdo": 38,
    "espaço": 193, "alt_direito": 39, "windows_direito": 44,
    "menu": 30, "control_direito": 45,
}

# Cores exatas por dedo (correspondentes aos círculos em imagens/mãos.png)
FINGER_COLORS: Dict[str, Tuple[float, float, float]] = {
    "pinky_l": (1.000, 0.961, 0.000),   # #fff500 - Mindinho esquerdo
    "ring_l": (0.937, 0.608, 0.627),    # #ef9ba0 - Anelar esquerdo
    "mid_l": (0.000, 0.576, 0.867),     # #0093dd - Médio esquerdo
    "index_l": (0.000, 0.573, 0.247),   # #00923f - Indicador esquerdo
    "thumb": (0.937, 0.412, 1.000),     # #ef69ff - Polegares (Espaço)
    "index_r": (0.459, 0.773, 0.941),   # #75c5f0 - Indicador direito
    "mid_r": (0.906, 0.471, 0.267),     # #e77844 - Médio direito
    "ring_r": (0.729, 0.702, 0.839),    # #bab3d6 - Anelar direito
    "pinky_r": (0.722, 0.859, 0.486),   # #b8db7c - Mindinho direito
}

KEY_FINGER_GROUP: Dict[str, str] = {
    # Mindinho esquerdo
    "esc": "pinky_l", "f1": "pinky_l", "aspas": "pinky_l", "1": "pinky_l",
    "tab": "pinky_l", "q": "pinky_l", "capslock": "pinky_l", "a": "pinky_l",
    "shift_esquerdo": "pinky_l", "barra_esquerda": "pinky_l", "z": "pinky_l",
    "control_esquerdo": "pinky_l", "windows_esquerdo": "pinky_l",
    # Anelar esquerdo
    "f2": "ring_l", "2": "ring_l", "w": "ring_l", "s": "ring_l",
    "x": "ring_l", "alt_esquerdo": "ring_l",
    # Médio esquerdo
    "f3": "mid_l", "3": "mid_l", "e": "mid_l", "d": "mid_l", "c": "mid_l",
    # Indicador esquerdo
    "f4": "index_l", "f5": "index_l", "4": "index_l", "5": "index_l",
    "r": "index_l", "t": "index_l", "f": "index_l", "g": "index_l",
    "v": "index_l", "b": "index_l",
    # Polegares
    "espaço": "thumb",
    # Indicador direito
    "f6": "index_r", "6": "index_r", "7": "index_r", "y": "index_r",
    "u": "index_r", "h": "index_r", "j": "index_r", "n": "index_r", "m": "index_r",
    # Médio direito
    "f7": "mid_r", "8": "mid_r", "i": "mid_r", "k": "mid_r", "virgula": "mid_r",
    # Anelar direito
    "f8": "ring_r", "9": "ring_r", "o": "ring_r", "l": "ring_r",
    "ponto": "ring_r", "alt_direito": "ring_r",
    # Mindinho direito
    "f9": "pinky_r", "f10": "pinky_r", "f11": "pinky_r", "f12": "pinky_r",
    "0": "pinky_r", "menos": "pinky_r", "igual": "pinky_r", "backspace": "pinky_r",
    "p": "pinky_r", "agudo": "pinky_r", "colchete_esquerdo": "pinky_r",
    "ç": "pinky_r", "til": "pinky_r", "colchete_direito": "pinky_r",
    "enter": "pinky_r", "ponto_virgula": "pinky_r", "barra_direita": "pinky_r",
    "shift_direito": "pinky_r", "windows_direito": "pinky_r",
    "menu": "pinky_r", "control_direito": "pinky_r",
}

# Legendas das teclas (principal, secundária/shift)
KEY_LEGENDS: Dict[str, Tuple[str, str]] = {
    "esc": ("Esc", ""),
    "f1": ("F1", ""), "f2": ("F2", ""), "f3": ("F3", ""), "f4": ("F4", ""),
    "f5": ("F5", ""), "f6": ("F6", ""), "f7": ("F7", ""), "f8": ("F8", ""),
    "f9": ("F9", ""), "f10": ("F10", ""), "f11": ("F11", ""), "f12": ("F12", ""),
    "aspas": ("'", "\""),
    "1": ("1", "!"), "2": ("2", "@"), "3": ("3", "#"), "4": ("4", "$"),
    "5": ("5", "%"), "6": ("6", "¨"), "7": ("7", "&"), "8": ("8", "*"),
    "9": ("9", "("), "0": ("0", ")"),
    "menos": ("-", "_"), "igual": ("=", "+"),
    "backspace": ("Backspace", ""),
    "tab": ("Tab", ""),
    "q": ("Q", ""), "w": ("W", ""), "e": ("E", ""), "r": ("R", ""), "t": ("T", ""),
    "y": ("Y", ""), "u": ("U", ""), "i": ("I", ""), "o": ("O", ""), "p": ("P", ""),
    "agudo": ("´", "`"), "colchete_esquerdo": ("[", "{"),
    "capslock": ("Caps Lock", ""),
    "a": ("A", ""), "s": ("S", ""), "d": ("D", ""), "f": ("F", ""), "g": ("G", ""),
    "h": ("H", ""), "j": ("J", ""), "k": ("K", ""), "l": ("L", ""), "ç": ("Ç", ""),
    "til": ("~", "^"), "colchete_direito": ("]", "}"),
    "enter": ("Enter", ""),
    "shift_esquerdo": ("Shift", ""), "shift_direito": ("Shift", ""),
    "barra_esquerda": ("\\", "|"),
    "z": ("Z", ""), "x": ("X", ""), "c": ("C", ""), "v": ("V", ""),
    "b": ("B", ""), "n": ("N", ""), "m": ("M", ""),
    "virgula": (",", "<"), "ponto": (".", ">"),
    "ponto_virgula": (";", ":"), "barra_direita": ("/", "?"),
    "control_esquerdo": ("Ctrl", ""), "control_direito": ("Ctrl", ""),
    "windows_esquerdo": ("", ""), "windows_direito": ("", ""),
    "alt_esquerdo": ("Alt", ""), "alt_direito": ("AltGr", ""),
    "espaço": ("", ""),
    "menu": ("", ""),
}

KEY_TOOLTIPS: Dict[str, str] = {
    "esc": "Serve para cancelar algo ou voltar para a tela anterior.",
    "f1": "Geralmente exibe a ajuda em diversos programas.",
    "aspas": "Esta tecla contém aspas simples (') e duplas (\" <- Shift + ').",
    "1": "Esta tecla contém o número 1 e exclamação (! <- Shift + 1).",
    "2": "Esta tecla contém o número 2 e arroba (@ <- Shift + 2).",
    "3": "Esta tecla contém o número 3 e cerquilha (# <- Shift + 3).",
    "4": "Esta tecla contém o número 4 e cifrão ($ <- Shift + 4).",
    "5": "Esta tecla contém o número 5 e porcentagem (% <- Shift + 5).",
    "6": "Esta tecla contém o número 6 e trema (¨ <- Shift + 6).",
    "7": "Esta tecla contém o número 7 e & (& <- Shift + 7).",
    "8": "Esta tecla contém o número 8 e asterisco (* <- Shift + 8).",
    "9": "Esta tecla contém o número 9 e parêntese esquerdo (( <- Shift + 9).",
    "0": "Esta tecla contém o número 0 e parêntese direito () <- Shift + 0).",
    "menos": "Esta tecla contém o sinal menos (-) e sublinhado (_ <- Shift + -).",
    "igual": "Esta tecla contém o sinal igual (=) e mais (+ <- Shift + =).",
    "backspace": "Apaga o caractere à esquerda do cursor (|).",
    "tab": "Insere uma tabulação ou alterna entre campos.",
    "agudo": "Esta tecla contém acento agudo (´) e crase (` <- Shift + ´).",
    "colchete_esquerdo": "Esta tecla contém colchete ([) e chave ({ <- Shift + [) esquerdos.",
    "capslock": "Alterna todas as letras digitadas entre maiúsculas e minúsculas.",
    "til": "Esta tecla contém til (~) e acento circunflexo (^ <- Shift + ~).",
    "colchete_direito": "Esta tecla contém colchete (]) e chave (} <- Shift + ]) direitos.",
    "enter": "Confirma ações ou quebra linha em editores de texto.",
    "shift_esquerdo": "Inverte o estado da tecla: a -> A, A -> a, \\ -> |, ; -> ?, etc.",
    "barra_esquerda": "Esta tecla contém barra invertida (\\) e pipe (| <- Shift + \\).",
    "virgula": "Esta tecla contém vírgula (,) e menor que (< <- Shift + ,).",
    "ponto": "Esta tecla contém ponto (.) e maior que (> <- Shift + .).",
    "ponto_virgula": "Esta tecla contém ponto e vírgula (;) e dois pontos (: <- Shift + ;).",
    "barra_direita": "Esta tecla contém barra (/) e interrogação (? <- Shift + /).",
    "shift_direito": "Inverte o estado da tecla: a -> A, A -> a, \\ -> |, ; -> ?, etc.",
    "control_esquerdo": "Tecla modificadora usada para atalhos no teclado.",
    "windows_esquerdo": "Geralmente abre o menu do sistema operacional.",
    "alt_esquerdo": "Tecla modificadora usada para atalhos no teclado.",
    "espaço": "Insere um espaço.",
    "alt_direito": "Tecla modificadora usada para atalhos e caracteres alternativos (AltGr).",
    "windows_direito": "Geralmente abre o menu do sistema operacional.",
    "menu": "Exibe o menu de contexto (equivalente ao botão direito do mouse).",
    "control_direito": "Tecla modificadora usada para atalhos no teclado.",
}


def _mix_rgb(
    c1: Tuple[float, float, float], c2: Tuple[float, float, float], t: float
) -> Tuple[float, float, float]:
    return (
        c1[0] + (c2[0] - c1[0]) * t,
        c1[1] + (c2[1] - c1[1]) * t,
        c1[2] + (c2[2] - c1[2]) * t,
    )


def _lighten(c: Tuple[float, float, float], amount: float) -> Tuple[float, float, float]:
    return _mix_rgb(c, (1.0, 1.0, 1.0), amount)


def _darken(c: Tuple[float, float, float], amount: float) -> Tuple[float, float, float]:
    return _mix_rgb(c, (0.0, 0.0, 0.0), amount)


def _text_color_for(bg: Tuple[float, float, float]) -> Tuple[float, float, float]:
    lum = 0.2126 * bg[0] + 0.7152 * bg[1] + 0.0722 * bg[2]
    if lum < 0.44:
        return (1.0, 1.0, 1.0)
    return (0.09, 0.10, 0.12)


def _rounded_rect_path(cr: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2.0, 0.0)
    cr.arc(x + w - r, y + h - r, r, 0.0, math.pi / 2.0)
    cr.arc(x + r, y + h - r, r, math.pi / 2.0, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def _rounded_enter_path(
    cr: cairo.Context,
    x0: float,
    y0: float,
    w: float,
    h: float,
    notch_w: float,
    notch_y: float,
    r_out: float,
    r_in: float,
) -> None:
    """Traça o polígono em L invertido arredondado da tecla Enter ABNT2."""
    r_out = max(0.0, min(r_out, notch_y / 2.0, (w - notch_w) / 2.0))
    r_in = max(0.0, min(r_in, notch_w * 0.6, (h - notch_y) * 0.4))

    cr.new_sub_path()
    # Topo-esquerdo -> topo-direito
    cr.arc(x0 + w - r_out, y0 + r_out, r_out, -math.pi / 2.0, 0.0)
    # Direita -> base-direita
    cr.arc(x0 + w - r_out, y0 + h - r_out, r_out, 0.0, math.pi / 2.0)
    # Base -> base-esquerda da haste
    cr.arc(x0 + notch_w + r_out, y0 + h - r_out, r_out, math.pi / 2.0, math.pi)
    # Sobe até o canto côncavo interno
    cr.line_to(x0 + notch_w, y0 + notch_y + r_in)
    cr.arc_negative(x0 + notch_w - r_in, y0 + notch_y + r_in, r_in, 0.0, -math.pi / 2.0)
    # Aba superior do Enter -> canto inferior esquerdo da aba
    cr.arc(x0 + r_out, y0 + notch_y - r_out, r_out, math.pi / 2.0, math.pi)
    # Sobe até topo-esquerdo
    cr.arc(x0 + r_out, y0 + r_out, r_out, math.pi, 1.5 * math.pi)
    cr.close_path()


def _build_canonical_layout() -> Tuple[float, float, List[Tuple[str, float, float, float, float]]]:
    """
    Constrói o mapa canônico do teclado ABNT2 em coordenadas virtuais.
    Todas as fileiras alinham exatamente entre x=0.0 e x=512.0.
    """
    base_w = 512.0
    keys: List[Tuple[str, float, float, float, float]] = []

    def add_scaled_row(items: List[Tuple[Optional[str], float]], y: float, h: float, target_w: float = base_w) -> None:
        raw_total = sum(
            (RAW_KEY_WIDTHS[name] if name is not None else gap)
            for name, gap in items
        )
        factor = target_w / raw_total
        x = 0.0
        for name, gap in items:
            if name is None:
                x += gap * factor
            else:
                kw = RAW_KEY_WIDTHS[name] * factor
                keys.append((name, x, y, kw, h))
                x += kw

    # Linha 0: Esc + F1..F12
    row0: List[Tuple[Optional[str], float]] = [
        ("esc", 0.0), (None, 26.67),
        ("f1", 0.0), ("f2", 0.0), ("f3", 0.0), ("f4", 0.0), (None, 24.67),
        ("f5", 0.0), ("f6", 0.0), ("f7", 0.0), ("f8", 0.0), (None, 24.66),
        ("f9", 0.0), ("f10", 0.0), ("f11", 0.0), ("f12", 0.0),
    ]
    add_scaled_row(row0, y=0.0, h=27.0)

    # Linha 1: Aspas, 1..0, menos, igual, backspace
    row1_names = ["aspas", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "menos", "igual", "backspace"]
    row1: List[Tuple[Optional[str], float]] = []
    for idx, name in enumerate(row1_names):
        if idx > 0:
            row1.append((None, 1.5))
        row1.append((name, 0.0))
    add_scaled_row(row1, y=34.0, h=40.0)

    # Linha 2: Tab..colchete_esquerdo (0..458.5, deixando espaço para o Enter)
    row2_names = ["tab", "q", "w", "e", "r", "t", "y", "u", "i", "o", "p", "agudo", "colchete_esquerdo"]
    row2: List[Tuple[Optional[str], float]] = []
    for idx, name in enumerate(row2_names):
        if idx > 0:
            row2.append((None, 1.5))
        row2.append((name, 0.0))
    add_scaled_row(row2, y=75.5, h=40.0, target_w=458.5)

    # Linha 3: CapsLock..colchete_direito (0..470.5, encaixando no recorte do Enter em x=472)
    row3_names = ["capslock", "a", "s", "d", "f", "g", "h", "j", "k", "l", "ç", "til", "colchete_direito"]
    row3: List[Tuple[Optional[str], float]] = []
    for idx, name in enumerate(row3_names):
        if idx > 0:
            row3.append((None, 1.5))
        row3.append((name, 0.0))
    add_scaled_row(row3, y=117.0, h=40.0, target_w=470.5)

    # Enter: x=460..512, y=75.5..157.0
    keys.append(("enter", 460.0, 75.5, 52.0, 81.5))

    # Linha 4: Shift esquerdo .. Shift direito
    row4_names = [
        "shift_esquerdo", "barra_esquerda", "z", "x", "c", "v", "b", "n", "m",
        "virgula", "ponto", "ponto_virgula", "barra_direita", "shift_direito",
    ]
    row4: List[Tuple[Optional[str], float]] = []
    for idx, name in enumerate(row4_names):
        if idx > 0:
            row4.append((None, 1.5))
        row4.append((name, 0.0))
    add_scaled_row(row4, y=158.5, h=40.0)

    # Linha 5: Ctrl .. Ctrl
    row5_names = [
        "control_esquerdo", "windows_esquerdo", "alt_esquerdo", "espaço",
        "alt_direito", "windows_direito", "menu", "control_direito",
    ]
    row5: List[Tuple[Optional[str], float]] = []
    for idx, name in enumerate(row5_names):
        if idx > 0:
            row5.append((None, 5.0))
        row5.append((name, 0.0))
    add_scaled_row(row5, y=200.0, h=40.0)

    base_h = 240.0
    return base_w, base_h, keys


class KeyboardWidget(Gtk.DrawingArea):
    """Widget de teclado ABNT2 vetorial Cairo com teclas 3D e cores por dedo."""

    TRAY_PAD = 7.0

    def __init__(self, base_path: Optional[Path] = None):
        super().__init__()
        self._base_path = base_path
        self._keys_w, self._keys_h, self._layout = _build_canonical_layout()
        self._base_w = self._keys_w + 2.0 * self.TRAY_PAD
        self._base_h = self._keys_h + 2.0 * self.TRAY_PAD
        self._rects: Dict[str, Tuple[float, float, float, float]] = {
            name: (x + self.TRAY_PAD, y + self.TRAY_PAD, w, h)
            for name, x, y, w, h in self._layout
        }
        self._key_state: Dict[str, Tuple[str, str]] = {
            name: ("normais", name) for name, *_ in self._layout
        }

        self.set_size_request(300, int(300 * self._base_h / self._base_w))
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_has_tooltip(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)

        self.connect("draw", self._on_draw)
        self.connect("query-tooltip", self._on_query_tooltip)

    def set_key_image(self, key_name: str, folder: str, image_name: Optional[str] = None) -> None:
        if key_name not in self._key_state:
            return
        target_image = image_name or key_name
        new_state = (folder, target_image)
        if self._key_state[key_name] != new_state:
            self._key_state[key_name] = new_state
            self.queue_draw()

    def reset_all(self) -> None:
        changed = False
        for name in self._key_state:
            if self._key_state[name] != ("normais", name):
                self._key_state[name] = ("normais", name)
                changed = True
        if changed:
            self.queue_draw()

    def _compute_transform(self) -> Tuple[float, float, float]:
        alloc = self.get_allocation()
        w = max(alloc.width, 1)
        h = max(alloc.height, 1)
        scale = min(w / self._base_w, h / self._base_h)
        offset_x = (w - self._base_w * scale) / 2.0
        offset_y = (h - self._base_h * scale) / 2.0
        return scale, offset_x, offset_y

    def get_key_rect(self, key_name: str) -> Optional[Gdk.Rectangle]:
        if key_name not in self._rects:
            return None
        scale, ox, oy = self._compute_transform()
        vx, vy, vw, vh = self._rects[key_name]
        rect = Gdk.Rectangle()
        if key_name == "enter":
            rect.x = int(ox + (vx + vw * 0.25) * scale)
            rect.y = int(oy + vy * scale)
            rect.width = max(1, int(vw * 0.75 * scale))
            rect.height = max(1, int(vh * scale))
        else:
            rect.x = int(ox + vx * scale)
            rect.y = int(oy + vy * scale)
            rect.width = max(1, int(vw * scale))
            rect.height = max(1, int(vh * scale))
        return rect

    def _resolve_visual_style(
        self, key_name: str, folder: str, img_name: str
    ) -> Tuple[Tuple[float, float, float], str, Optional[Tuple[float, float, float]]]:
        """Retorna (cor_base, modo, cor_borda_extra) para o estado da tecla."""
        finger_color = FINGER_COLORS[KEY_FINGER_GROUP[key_name]]
        if folder == "brancas":
            return (1.0, 1.0, 1.0), "target", (0.145, 0.388, 0.922)
        if folder == "vermelhas":
            return (0.918, 0.231, 0.231), "error", (0.65, 0.10, 0.10)
        if folder == "interrogacao":
            is_red = "red" in img_name or "vermelho" in img_name
            if is_red:
                return (0.918, 0.231, 0.231), "question_red", (0.65, 0.10, 0.10)
            return (1.0, 1.0, 1.0), "question_white", (0.145, 0.388, 0.922)
        return finger_color, "normal", None

    def _draw_pango_text(
        self,
        cr: cairo.Context,
        text: str,
        cx: float,
        cy: float,
        font_px: float,
        color: Tuple[float, float, float],
        alpha: float = 1.0,
        bold: bool = True,
        align_left: bool = False,
    ) -> None:
        layout = PangoCairo.create_layout(cr)
        desc = Pango.FontDescription()
        desc.set_family("Sans")
        desc.set_weight(Pango.Weight.SEMIBOLD if bold else Pango.Weight.NORMAL)
        desc.set_absolute_size(max(4.0, font_px) * Pango.SCALE)
        layout.set_font_description(desc)
        layout.set_text(text, -1)
        tw, th = layout.get_pixel_size()

        cr.save()
        cr.set_source_rgba(color[0], color[1], color[2], alpha)
        x = cx if align_left else cx - tw / 2.0
        y = cy - th / 2.0
        cr.move_to(x, y)
        PangoCairo.show_layout(cr, layout)
        cr.restore()

    def _draw_vector_icon(
        self,
        cr: cairo.Context,
        key_name: str,
        fx: float,
        fy: float,
        fw: float,
        fh: float,
        scale: float,
        ink: Tuple[float, float, float],
    ) -> bool:
        """Desenha ícones vetoriais limpos para teclas especiais. Retorna True se já cobriu a tecla."""
        lw = max(1.0, 1.45 * scale)
        cr.save()
        cr.set_source_rgb(*ink)
        cr.set_line_width(lw)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)

        if key_name in ("windows_esquerdo", "windows_direito"):
            size = min(fw, fh) * 0.38
            gap = max(1.0, size * 0.14)
            cell = (size - gap) / 2.0
            sx = fx + (fw - size) / 2.0
            sy = fy + (fh - size) / 2.0
            for r in range(2):
                for c in range(2):
                    _rounded_rect_path(cr, sx + c * (cell + gap), sy + r * (cell + gap), cell, cell, max(0.5, 0.8 * scale))
                    cr.fill()
            cr.restore()
            return True

        if key_name == "menu":
            mw = min(fw, fh) * 0.42
            mh = mw * 0.85
            sx = fx + (fw - mw) / 2.0
            sy = fy + (fh - mh) / 2.0
            _rounded_rect_path(cr, sx, sy, mw, mh, max(0.8, 1.2 * scale))
            cr.stroke()
            for row in range(3):
                ly = sy + mh * (0.28 + row * 0.22)
                cr.move_to(sx + mw * 0.22, ly)
                cr.line_to(sx + mw * 0.78, ly)
            cr.stroke()
            cr.restore()
            return True

        if key_name == "espaço":
            bw = fw * 0.28
            bh = max(1.5, 2.2 * scale)
            _rounded_rect_path(cr, fx + (fw - bw) / 2.0, fy + (fh - bh) / 2.0, bw, bh, bh / 2.0)
            cr.set_source_rgba(ink[0], ink[1], ink[2], 0.35)
            cr.fill()
            cr.restore()
            return True

        if key_name in ("shift_esquerdo", "shift_direito"):
            # Seta Shift vetorial + texto compacto
            icon_h = fh * 0.34
            icon_w = icon_h * 0.95
            cx = fx + fw * 0.24
            cy = fy + fh * 0.50
            hw = icon_w / 2.0
            hh = icon_h / 2.0
            stem_w = hw * 0.44
            cr.move_to(cx, cy - hh)
            cr.line_to(cx + hw, cy - hh * 0.05)
            cr.line_to(cx + stem_w, cy - hh * 0.05)
            cr.line_to(cx + stem_w, cy + hh)
            cr.line_to(cx - stem_w, cy + hh)
            cr.line_to(cx - stem_w, cy - hh * 0.05)
            cr.line_to(cx - hw, cy - hh * 0.05)
            cr.close_path()
            cr.stroke()
            cr.restore()
            self._draw_pango_text(cr, "Shift", fx + fw * 0.64, fy + fh * 0.50, 7.6 * scale, ink, bold=True)
            return True

        if key_name == "backspace":
            # Seta para esquerda + texto
            ax = fx + fw * 0.14
            ay = fy + fh * 0.50
            alen = fw * 0.16
            head = 3.2 * scale
            cr.move_to(ax + alen, ay)
            cr.line_to(ax, ay)
            cr.move_to(ax + head, ay - head * 0.75)
            cr.line_to(ax, ay)
            cr.line_to(ax + head, ay + head * 0.75)
            cr.stroke()
            cr.restore()
            self._draw_pango_text(cr, "Backspace", fx + fw * 0.63, fy + fh * 0.50, 6.6 * scale, ink, bold=True)
            return True

        if key_name == "tab":
            # Ícone duplo Tab + texto
            ax = fx + fw * 0.18
            ay = fy + fh * 0.32
            alen = fw * 0.24
            h_sz = 2.0 * scale
            # Seta direita com batente
            cr.move_to(ax, ay)
            cr.line_to(ax + alen, ay)
            cr.move_to(ax + alen - h_sz, ay - h_sz)
            cr.line_to(ax + alen, ay)
            cr.line_to(ax + alen - h_sz, ay + h_sz)
            cr.move_to(ax + alen, ay - h_sz)
            cr.line_to(ax + alen, ay + h_sz)
            cr.stroke()
            cr.restore()
            self._draw_pango_text(cr, "Tab", fx + fw * 0.52, fy + fh * 0.65, 7.6 * scale, ink, bold=True)
            return True

        cr.restore()
        return False

    def _draw_key_legend(
        self,
        cr: cairo.Context,
        key_name: str,
        fx: float,
        fy: float,
        fw: float,
        fh: float,
        scale: float,
        mode: str,
        ink: Tuple[float, float, float],
    ) -> None:
        if mode in ("question_white", "question_red"):
            if key_name == "enter":
                cx = fx + fw * 0.62
                cy = fy + fh * 0.52
            else:
                cx = fx + fw / 2.0
                cy = fy + fh / 2.0
            self._draw_pango_text(cr, "?", cx, cy, min(fw, fh) * 0.50, ink, bold=True)
            return

        if key_name == "enter":
            # Texto Enter + seta retorno na região direita principal
            cx = fx + fw * 0.61
            cy = fy + fh * 0.44
            self._draw_pango_text(cr, "Enter", cx, cy, 8.2 * scale, ink, bold=True)
            # Seta ↵ abaixo do texto
            lw = max(1.0, 1.35 * scale)
            rx = cx + 6.0 * scale
            lx = cx - 7.0 * scale
            ry = fy + fh * 0.60
            by = fy + fh * 0.70
            head = 2.5 * scale
            cr.save()
            cr.set_source_rgb(*ink)
            cr.set_line_width(lw)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            cr.move_to(rx, ry)
            cr.line_to(rx, by)
            cr.line_to(lx, by)
            cr.move_to(lx + head, by - head * 0.8)
            cr.line_to(lx, by)
            cr.line_to(lx + head, by + head * 0.8)
            cr.stroke()
            cr.restore()
            return

        if self._draw_vector_icon(cr, key_name, fx, fy, fw, fh, scale, ink):
            return

        primary, secondary = KEY_LEGENDS.get(key_name, (key_name.upper(), ""))
        if secondary:
            # Tecla dupla: símbolo Shift no topo-esquerdo, caractere principal mais abaixo à direita/centro
            pad_x = fw * 0.22
            pad_y_top = fh * 0.28
            pad_y_bot = fh * 0.68
            sec_size = 9.4 * scale if key_name in ("aspas", "agudo") else 8.6 * scale
            pri_size = 12.6 * scale if key_name in ("aspas", "agudo", "menos", "virgula", "ponto", "til") else 11.2 * scale
            self._draw_pango_text(cr, secondary, fx + pad_x + 1.5 * scale, fy + pad_y_top, sec_size, ink, alpha=0.84, bold=True)
            self._draw_pango_text(cr, primary, fx + fw * 0.58, fy + pad_y_bot, pri_size, ink, bold=True)
        else:
            if key_name in ("esc", "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12"):
                font_px = 8.4 * scale
            elif key_name == "capslock":
                font_px = 7.5 * scale
            elif key_name in ("control_esquerdo", "control_direito", "alt_esquerdo", "alt_direito"):
                font_px = 8.2 * scale
            else:
                font_px = 12.2 * scale
            self._draw_pango_text(cr, primary, fx + fw / 2.0, fy + fh / 2.0, font_px, ink, bold=True)

    def _draw_standard_key(
        self,
        cr: cairo.Context,
        key_name: str,
        dx: float,
        dy: float,
        dw: float,
        dh: float,
        scale: float,
        base_color: Tuple[float, float, float],
        mode: str,
        accent: Optional[Tuple[float, float, float]],
    ) -> None:
        r_skirt = min(dw, dh) * 0.16
        r_face = max(1.5, r_skirt - 0.8 * scale)

        # Sombra sutil sob a tecla
        cr.save()
        _rounded_rect_path(cr, dx, dy + 1.1 * scale, dw, dh, r_skirt)
        cr.set_source_rgba(0.0, 0.0, 0.0, 0.28)
        cr.fill()
        cr.restore()

        # Corpo / saia 3D da tecla
        skirt_color = _darken(base_color, 0.30) if mode != "target" else (0.76, 0.81, 0.88)
        cr.save()
        _rounded_rect_path(cr, dx, dy, dw, dh, r_skirt)
        cr.set_source_rgb(*skirt_color)
        cr.fill()
        cr.restore()

        # Topo da tecla (face levemente recuada para criar relevo)
        inset_x = 1.2 * scale
        inset_top = 0.7 * scale
        inset_bot = 3.0 * scale
        fx = dx + inset_x
        fy = dy + inset_top
        fw = max(2.0, dw - 2.0 * inset_x)
        fh = max(2.0, dh - inset_top - inset_bot)

        top_grad = cairo.LinearGradient(fx, fy, fx, fy + fh)
        top_grad.add_color_stop_rgb(0.0, *_lighten(base_color, 0.18 if mode == "normal" else 0.08))
        top_grad.add_color_stop_rgb(1.0, *base_color)

        cr.save()
        _rounded_rect_path(cr, fx, fy, fw, fh, r_face)
        cr.set_source(top_grad)
        cr.fill_preserve()
        if accent is not None:
            cr.set_source_rgb(*accent)
            cr.set_line_width(max(1.2, 1.7 * scale))
        else:
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.42)
            cr.set_line_width(max(0.8, 0.9 * scale))
        cr.stroke()
        cr.restore()

        # Indicador discreto da cor do dedo quando destacada em branco ("brancas")
        if mode == "target":
            finger_rgb = FINGER_COLORS[KEY_FINGER_GROUP[key_name]]
            dot_r = max(1.8, min(fw, fh) * 0.085)
            cr.save()
            cr.arc(fx + fw - dot_r * 1.9, fy + fh - dot_r * 1.8, dot_r, 0, 2 * math.pi)
            cr.set_source_rgb(*finger_rgb)
            cr.fill_preserve()
            cr.set_source_rgba(0.0, 0.0, 0.0, 0.35)
            cr.set_line_width(max(0.6, 0.7 * scale))
            cr.stroke()
            cr.restore()

        ink = (1.0, 1.0, 1.0) if mode in ("error", "question_red") else _text_color_for(base_color)
        self._draw_key_legend(cr, key_name, fx, fy, fw, fh, scale, mode, ink)

    def _draw_enter_key(
        self,
        cr: cairo.Context,
        dx: float,
        dy: float,
        dw: float,
        dh: float,
        scale: float,
        base_color: Tuple[float, float, float],
        mode: str,
        accent: Optional[Tuple[float, float, float]],
    ) -> None:
        notch_w = 12.0 * scale
        notch_y = 40.5 * scale
        r_out = 4.8 * scale
        r_in = 3.2 * scale

        # Sombra
        cr.save()
        _rounded_enter_path(cr, dx, dy + 1.1 * scale, dw, dh, notch_w, notch_y, r_out, r_in)
        cr.set_source_rgba(0.0, 0.0, 0.0, 0.28)
        cr.fill()
        cr.restore()

        # Corpo / saia 3D
        skirt_color = _darken(base_color, 0.30) if mode != "target" else (0.76, 0.81, 0.88)
        cr.save()
        _rounded_enter_path(cr, dx, dy, dw, dh, notch_w, notch_y, r_out, r_in)
        cr.set_source_rgb(*skirt_color)
        cr.fill()
        cr.restore()

        # Face superior em L
        inset_x = 1.2 * scale
        inset_top = 0.7 * scale
        inset_bot = 3.0 * scale
        fx = dx + inset_x
        fy = dy + inset_top
        fw = max(4.0, dw - 2.0 * inset_x)
        fh = max(4.0, dh - inset_top - inset_bot)
        f_notch_y = max(4.0, notch_y - inset_top - 2.2 * scale)

        top_grad = cairo.LinearGradient(fx, fy, fx, fy + fh)
        top_grad.add_color_stop_rgb(0.0, *_lighten(base_color, 0.18 if mode == "normal" else 0.08))
        top_grad.add_color_stop_rgb(1.0, *base_color)

        cr.save()
        _rounded_enter_path(cr, fx, fy, fw, fh, notch_w, f_notch_y, r_out * 0.85, r_in * 0.85)
        cr.set_source(top_grad)
        cr.fill_preserve()
        if accent is not None:
            cr.set_source_rgb(*accent)
            cr.set_line_width(max(1.2, 1.7 * scale))
        else:
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.42)
            cr.set_line_width(max(0.8, 0.9 * scale))
        cr.stroke()
        cr.restore()

        if mode == "target":
            finger_rgb = FINGER_COLORS[KEY_FINGER_GROUP["enter"]]
            dot_r = max(1.8, 3.0 * scale)
            cr.save()
            cr.arc(fx + fw - dot_r * 1.9, fy + fh - dot_r * 1.8, dot_r, 0, 2 * math.pi)
            cr.set_source_rgb(*finger_rgb)
            cr.fill_preserve()
            cr.set_source_rgba(0.0, 0.0, 0.0, 0.35)
            cr.set_line_width(max(0.6, 0.7 * scale))
            cr.stroke()
            cr.restore()

        ink = (1.0, 1.0, 1.0) if mode in ("error", "question_red") else _text_color_for(base_color)
        self._draw_key_legend(cr, "enter", fx, fy, fw, fh, scale, mode, ink)

    def _on_draw(self, _widget: Gtk.Widget, cr: cairo.Context) -> bool:
        scale, ox, oy = self._compute_transform()

        # Base / moldura arredondada do teclado
        tray_w = self._base_w * scale
        tray_h = self._base_h * scale
        tray_r = max(6.0, 9.0 * scale)
        tray_grad = cairo.LinearGradient(ox, oy, ox, oy + tray_h)
        tray_grad.add_color_stop_rgb(0.0, 0.17, 0.19, 0.23)
        tray_grad.add_color_stop_rgb(1.0, 0.12, 0.13, 0.16)

        cr.save()
        _rounded_rect_path(cr, ox, oy, tray_w, tray_h, tray_r)
        cr.set_source(tray_grad)
        cr.fill_preserve()
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.08)
        cr.set_line_width(max(1.0, 1.2 * scale))
        cr.stroke()
        cr.restore()

        for name, vx, vy, vw, vh in self._layout:
            folder, img_name = self._key_state[name]
            base_color, mode, accent = self._resolve_visual_style(name, folder, img_name)

            dx = ox + (vx + self.TRAY_PAD) * scale
            dy = oy + (vy + self.TRAY_PAD) * scale
            dw = vw * scale
            dh = vh * scale

            if name == "enter":
                self._draw_enter_key(cr, dx, dy, dw, dh, scale, base_color, mode, accent)
            else:
                self._draw_standard_key(cr, name, dx, dy, dw, dh, scale, base_color, mode, accent)

        return False

    def _hit_test(self, px: float, py: float) -> Optional[str]:
        scale, ox, oy = self._compute_transform()
        if scale <= 0:
            return None
        vx = (px - ox) / scale - self.TRAY_PAD
        vy = (py - oy) / scale - self.TRAY_PAD

        for name, kx, ky, kw, kh in self._layout:
            if name == "enter":
                in_top = kx <= vx <= kx + kw and ky <= vy <= ky + 40.5
                in_bot = (kx + 12.0) <= vx <= kx + kw and ky + 40.5 <= vy <= ky + kh
                if in_top or in_bot:
                    return name
            elif kx <= vx <= kx + kw and ky <= vy <= ky + kh:
                return name
        return None

    def _on_query_tooltip(
        self, _widget: Gtk.Widget, x: int, y: int, keyboard_mode: bool, tooltip: Gtk.Tooltip
    ) -> bool:
        if keyboard_mode:
            return False
        key_name = self._hit_test(float(x), float(y))
        if key_name and key_name in KEY_TOOLTIPS:
            tooltip.set_text(KEY_TOOLTIPS[key_name])
            return True
        return False


class ScalableImage(Gtk.DrawingArea):
    """Imagem responsiva que preserva proporção exata sem impor tamanho mínimo grande."""

    def __init__(self, image_path: Path, min_width: int = 180):
        super().__init__()
        self._pixbuf = GdkPixbuf.Pixbuf.new_from_file(str(image_path))
        self._img_w = max(1, self._pixbuf.get_width())
        self._img_h = max(1, self._pixbuf.get_height())
        self._aspect = self._img_h / self._img_w

        self.set_size_request(min_width, max(60, int(min_width * self._aspect)))
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.connect("draw", self._on_draw)

    def _on_draw(self, _widget: Gtk.Widget, cr: cairo.Context) -> bool:
        alloc = self.get_allocation()
        w = max(1, alloc.width)
        h = max(1, alloc.height)
        scale = min(w / self._img_w, h / self._img_h)
        dw = self._img_w * scale
        dh = self._img_h * scale
        ox = (w - dw) / 2.0
        oy = (h - dh) / 2.0

        cr.save()
        cr.translate(ox, oy)
        cr.scale(scale, scale)
        Gdk.cairo_set_source_pixbuf(cr, self._pixbuf, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_BILINEAR)
        cr.paint()
        cr.restore()
        return False
