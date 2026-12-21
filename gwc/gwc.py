import re
import time
import json
from json import load
from pathlib import Path
from random import choice, shuffle
import sys

import gi

gi.require_version("GLib", "2.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa

from gwc.widgets import KeyboardWidget, ScalableImage  # noqa


def retornar_local() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


local_da_execucao = retornar_local()

with open(local_da_execucao / "config/teclas.json", encoding="utf-8") as arquivo:
    dicionário = load(arquivo)

# Mapeamento de shift e dedos (ABNT2)
right_shift = "qwertasdfgzxcvbãáâàêé"
left_shift = "yuiophjklçnmíõôóú"
lr = right_shift + left_shift
dedos = [
    "'\"1qaz\\|",
    "2wsx",
    "3edc",
    "45rtfgvb",
    "0pç;:/?~^´`-_=+[]{}\n",
    "9ol>.",
    "8ik<,",
    "67yuhjnm",
]
jogo1 = "abcdefghijklmnopqrstuvxwyzç,.;/~]´[\\"
jogo4 = "ãêáõôéâíóúà`´~^" + "ãêáõôéâíóúà".upper()
caracteres_pt_br = "abcdefghijklmnopqrstuvwxyzç"
ACERTOS_CONSECUTIVOS_PARA_DOMINIO = 20

with open(local_da_execucao / "palavras.txt", "r", encoding="utf-8") as file:
    palavras = {p.strip() for p in file if p.strip()}

palavras_erradas_path = local_da_execucao / "palavras_erradas.txt"
if not palavras_erradas_path.exists() and Path("palavras_erradas.txt").exists():
    palavras_erradas_path = Path("palavras_erradas.txt")

if palavras_erradas_path.exists():
    with open(palavras_erradas_path, encoding="utf-8") as file:
        palavras_erradas = {p.strip() for p in file if p.strip()}
    palavras -= palavras_erradas
else:
    palavras_erradas = set()

palavras = list(palavras)
palavras_erradas = list(palavras_erradas)


def colorir(texto: str, posicao: int, cor: str = "#26a269") -> str:
    """Colore a palavra na posição informada escapando markup XML com segurança."""
    tokens = ["".join(t) for t in re.findall(r"(\s*)(\S*)(\s*)", texto)]
    tokens = [t for t in tokens if t != ""]
    if not tokens:
        return ""
    escapados = [GLib.markup_escape_text(t) for t in tokens]
    if 0 <= posicao < len(escapados):
        escapados[posicao] = f'<span color="{cor}" weight="bold">{escapados[posicao]}</span>'
    return "".join(escapados)


class Janela:
    def __init__(self):
        self._apagar = False
        self.cache = ""
        self.red_cache = ""
        self.prof_cache = ""
        self.texto_do_arquivo = []
        self._total_linhas_arquivo = 0
        self.n_word_cache = -1
        self.jogo_escolhido = "0"
        self._caps_lock_ativo = False
        self._sequencia_teclas = ""
        self._progresso_teclas = {}
        self._teclas_dominadas = set()
        self._par_teclas = []
        self._sequencias_par = 0
        self.n_jogos = {
            "0": lambda: None,
            "1": self._jogo1,
            "2": self._jogo2,
            "3": self._jogo3,
            "5": self._jogo5,
        }

        # Estado responsivo
        self._is_compact = False
        self._split_ratio = 0.65
        self._programmatic_paned = False
        self._current_font_pt = 0
        self._popover_key = None
        self._pending_popover_reposition = False

        # Métricas de digitação
        self._hits = 0
        self._misses = 0
        self._start_time = None
        self._prev_aluno_len = 0
        self._atualizando_programaticamente = False

        # Interface Glade
        self.builder = Gtk.Builder()
        self.builder.add_from_file(str(local_da_execucao / "gwc.glade"))

        self._janela = self.builder.get_object("janela")
        self._root_box = self.builder.get_object("root_box")
        self._workspace_paned = self.builder.get_object("workspace_paned")
        self._keyboard_slot = self.builder.get_object("keyboard_slot")
        self._maos_slot = self.builder.get_object("maos_slot")
        self._sidebar_scroll = self.builder.get_object("sidebar_scroll")
        self._sidebar_flow = self.builder.get_object("sidebar_flow")

        self._mostrar_maos = self.builder.get_object("mostrar_maos")
        self._auto_apagar = self.builder.get_object("auto_apagar")
        self._professor = self.builder.get_object("professor")
        self._aluno = self.builder.get_object("aluno")
        self._aluno_texto = self.builder.get_object("texto_aluno")
        self._professor_texto = self.builder.get_object("texto_professor")
        self._arquivo = self.builder.get_object("arquivo")
        self._limpar_arquivo = self.builder.get_object("limpar_arquivo")
        self._popover = self.builder.get_object("popover")
        self._poplabel = self.builder.get_object("poplabel")
        self._jogos = self.builder.get_object("jogos")
        self._niveis = self.builder.get_object("niveis")
        self._area_arquivo = self.builder.get_object("area_arquivo")
        self._area_opcoes = self.builder.get_object("area_opcoes")
        self._niveis_botao = self.builder.get_object("níveis")
        self._remover_palavra = self.builder.get_object("remover_palavra")
        self._reset_stats = self.builder.get_object("reset_stats")
        self._finger_label = self.builder.get_object("finger_label")
        self._stats_label = self.builder.get_object("stats_label")
        self._rotulo_treino = self.builder.get_object("rotulo_treino")

        # Widgets responsivos de teclado e mãos
        self._keyboard = KeyboardWidget(local_da_execucao)
        self._keyboard.show()
        self._keyboard_slot.pack_start(self._keyboard, True, True, 0)

        self._maos = ScalableImage(local_da_execucao / "imagens" / "mãos.png")
        self._maos.show()
        self._maos_slot.pack_start(self._maos, True, True, 0)

        self._popover.set_relative_to(self._keyboard)

        # CSS responsivo para fonte das caixas de texto e estilo limpo
        self._font_css_provider = Gtk.CssProvider()
        self._professor.get_style_context().add_provider(
            self._font_css_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self._aluno.get_style_context().add_provider(
            self._font_css_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self._aplicar_fonte(14)

        # Configuração da janela: tamanho mínimo definido, sem tamanho máximo (ideal para Sway)
        self._janela.set_resizable(True)
        self._janela.set_size_request(480, 420)
        self._janela.set_title("GWC Learning — Aprenda a Digitar")
        self.builder.get_object("text_box").get_style_context().add_class("card")
        for child in self._sidebar_flow.get_children():
            child.get_style_context().add_class("card")
        self._aplicar_tema()

        # Conectando sinais
        self._janela.connect("destroy", Gtk.main_quit)
        self._janela.connect("size-allocate", self._on_window_size_allocate)
        self._workspace_paned.connect("size-allocate", self._on_paned_size_allocate)
        self._workspace_paned.connect("notify::position", self._on_paned_position_changed)
        self._keyboard.connect("size-allocate", self._on_keyboard_size_allocate)
        self._keyboard.connect("button-press-event", lambda *_: self._aluno.grab_focus())

        self._mostrar_maos.connect("toggled", self.mostrar_imagem)
        self._aluno_texto.connect("end-user-action", self._on_aluno_user_action)
        self._aluno.connect("key-press-event", self._on_aluno_key_press)
        self._professor_texto.connect("end-user-action", self.professor_digitando)
        self._auto_apagar.connect("toggled", self.auto_apagar_clicado)
        self._arquivo.connect("file-set", self.arquivo_escolhido)
        self._limpar_arquivo.connect("clicked", self.remover_arquivo)
        self._jogos.connect("changed", self.jogo_alterado)
        self._niveis_botao.connect("changed", self._nivel_alterado)
        self._remover_palavra.connect("clicked", self._remover_palavra_funcao)
        self._reset_stats.connect("clicked", self._resetar_metricas)

        self._atualizar_stats_label()

    def _aplicar_tema(self) -> None:
        """Aplica o tema do Matugen aos widgets da interface GTK (sem tocar no teclado)."""
        paleta = {
            "bg": "#202127", "surface": "#292a32", "text": "#e4e1e9",
            "muted": "#bcb8c4", "accent": "#b8c5ff", "accent_text": "#202945",
            "border": "#454650", "input": "#24252c", "selection": "#4b5075",
        }
        arquivo = Path.home() / ".cache/matugen/colors"
        try:
            dados = json.loads(arquivo.read_text(encoding="utf-8"))
            cores_por_nome = {}

            def coletar_cores(obj):
                if isinstance(obj, dict):
                    for chave, valor in obj.items():
                        if isinstance(valor, str) and re.fullmatch(r"#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?", valor):
                            cores_por_nome[chave.lower()] = valor[:7]
                        else:
                            if isinstance(valor, dict):
                                principal = valor.get("default")
                                if isinstance(principal, str) and re.fullmatch(r"#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?", principal):
                                    cores_por_nome[chave.lower()] = principal[:7]
                            coletar_cores(valor)
                elif isinstance(obj, list):
                    for valor in obj:
                        coletar_cores(valor)

            coletar_cores(dados)
            for nome, valor in paleta.items():
                chaves = {"bg": ("surface", "background", "surface_container_low"), "surface": ("surface_container", "surface_container_high", "surface_variant"), "text": ("on_surface", "foreground"), "muted": ("on_surface_variant", "secondary"), "accent": ("primary",), "accent_text": ("on_primary",), "border": ("outline_variant", "outline"), "input": ("surface_container_lowest", "surface_dim"), "selection": ("secondary_container",)}[nome]
                cor = next((cores_por_nome[k] for k in chaves if k in cores_por_nome), None)
                if cor:
                    paleta[nome] = cor
        except (OSError, ValueError, TypeError):
            pass
        css = f'''window {{ background-color: {paleta['bg']}; color: {paleta['text']}; }}
        .card {{ background-color: {paleta['surface']}; border: 1px solid {paleta['border']}; border-radius: 12px; padding: 8px; }}
        textview, textview text {{ background-color: {paleta['input']}; color: {paleta['text']}; }}
        textview text selection {{ background-color: {paleta['selection']}; color: {paleta['text']}; }}
        label {{ color: {paleta['text']}; }}
        .secondary {{ color: {paleta['muted']}; }}
        button, combobox, filechooserbutton {{ border-radius: 8px; }}
        button {{ padding: 6px 10px; }}
        button:hover {{ background-color: {paleta['selection']}; }}
        button:checked, checkbutton:checked {{ color: {paleta['accent']}; }}
        progressbar progress {{ background-color: {paleta['accent']}; }}'''
        provider = Gtk.CssProvider()
        provider.load_from_data(css.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_screen(
            self._janela.get_screen(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    def _aplicar_fonte(self, pt: int) -> None:
        if pt == self._current_font_pt:
            return
        self._current_font_pt = pt
        css = f"textview {{ font-size: {pt}pt; }}".encode("utf-8")
        self._font_css_provider.load_from_data(css)

    def _on_window_size_allocate(self, _widget: Gtk.Widget, alloc) -> None:
        w, h = alloc.width, alloc.height
        # Alterna layout horizontal <-> vertical com histerese para evitar oscilação
        if not self._is_compact and w < 620:
            self._is_compact = True
            self._root_box.set_orientation(Gtk.Orientation.VERTICAL)
            self._sidebar_flow.set_max_children_per_line(4)
            self._sidebar_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.NEVER)
            self._sidebar_scroll.set_propagate_natural_height(True)
        elif self._is_compact and w >= 680:
            self._is_compact = False
            self._root_box.set_orientation(Gtk.Orientation.HORIZONTAL)
            self._sidebar_flow.set_max_children_per_line(1)
            self._sidebar_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            self._sidebar_scroll.set_propagate_natural_height(False)

        # Escala a fonte suavemente conforme o tamanho da janela
        pt = max(11, min(22, int(round(min(w / 54.0, h / 36.0)))))
        self._aplicar_fonte(pt)

    def _on_paned_size_allocate(self, paned: Gtk.Paned, alloc) -> None:
        if alloc.height <= 0:
            return
        target = int(round(alloc.height * self._split_ratio))
        current = paned.get_position()
        if abs(current - target) > 2:
            self._programmatic_paned = True
            try:
                paned.set_position(target)
            finally:
                self._programmatic_paned = False

    def _on_paned_position_changed(self, paned: Gtk.Paned, _pspec) -> None:
        if self._programmatic_paned:
            return
        h = paned.get_allocated_height()
        if h > 100:
            self._split_ratio = max(0.30, min(0.85, paned.get_position() / h))

    def _on_keyboard_size_allocate(self, _widget: Gtk.Widget, _alloc) -> None:
        if self._popover_key and self._popover.get_visible() and not self._pending_popover_reposition:
            self._pending_popover_reposition = True
            GLib.idle_add(self._reposicionar_popover)

    def _reposicionar_popover(self) -> bool:
        self._pending_popover_reposition = False
        if self._popover_key and self._popover.get_visible():
            rect = self._keyboard.get_key_rect(self._popover_key)
            if rect is not None:
                self._popover.set_pointing_to(rect)
        return False

    def _on_aluno_user_action(self, widget: Gtk.TextBuffer) -> None:
        if self._atualizando_programaticamente:
            return
        if self.jogo_escolhido == "0":
            self.aluno_digitando(widget)
        else:
            self._jogo(widget)

    def _on_aluno_key_press(self, _widget: Gtk.Widget, event: Gdk.EventKey) -> bool:
        if event.keyval == Gdk.KEY_Caps_Lock:
            self._caps_lock_ativo = not self._caps_lock_ativo
            if self.jogo_escolhido in ("0", "2"):
                self._normalizar_imagem()
                if self.jogo_escolhido == "2":
                    self._imagens_jogo_2(self._professor_texto, self._aluno_texto)
                else:
                    self._imagens(self._professor_texto, self._aluno_texto)
        else:
            self._caps_lock_ativo = bool(event.state & Gdk.ModifierType.LOCK_MASK)
        return False

    def mostrar_imagem(self, widget: Gtk.CheckButton) -> None:
        """Mostra ou oculta o diagrama de posicionamento das mãos."""
        ativo = widget.get_active()
        self._maos_slot.set_visible(ativo)
        if ativo:
            self._split_ratio = max(self._split_ratio, 0.72)
        else:
            self._split_ratio = 0.65
        h = self._workspace_paned.get_allocated_height()
        if h > 0:
            self._programmatic_paned = True
            try:
                self._workspace_paned.set_position(int(round(h * self._split_ratio)))
            finally:
                self._programmatic_paned = False

    def _registrar_tentativa(self, acertou: bool, qtd: int = 1) -> None:
        if self._start_time is None:
            self._start_time = time.monotonic()
        if acertou:
            self._hits += max(1, qtd)
        else:
            self._misses += max(1, qtd)
        self._atualizar_stats_label()

    def _atualizar_stats_label(self) -> None:
        total = self._hits + self._misses
        precisao = int(round((100.0 * self._hits) / total)) if total > 0 else 100
        ppm = 0
        if self._start_time is not None and self._hits > 0:
            minutos = (time.monotonic() - self._start_time) / 60.0
            if minutos >= (2.0 / 60.0):
                ppm = int(round((self._hits / 5.0) / minutos))
        linha_info = ""
        if self._total_linhas_arquivo > 0:
            feitas = self._total_linhas_arquivo - len(self.texto_do_arquivo)
            linha_info = f" | Linha {feitas}/{self._total_linhas_arquivo}"
        self._stats_label.set_text(
            f"Acertos: {self._hits} | Erros: {self._misses} | Precisão: {precisao}% | {ppm} PPM{linha_info}"
        )

    def _resetar_metricas(self, _widget=None) -> None:
        self._hits = 0
        self._misses = 0
        self._start_time = None
        self._atualizar_stats_label()
        self._aluno.grab_focus()

    def aluno_digitando(self, widget: Gtk.TextBuffer) -> None:
        """Verifica o texto digitado e atualiza as teclas e métricas."""
        prof = self._professor_texto
        aluno = widget
        texto = self._obter_texto("aluno")
        texto_professor = self._obter_texto("professor")

        if texto_professor:
            if texto_professor.startswith(texto):
                if len(texto) > self._prev_aluno_len:
                    self._registrar_tentativa(True, len(texto) - self._prev_aluno_len)
            elif texto and len(texto) >= self._prev_aluno_len:
                self._registrar_tentativa(False, 1)

        self._normalizar_imagem()
        concluiu = self._textos_iguais(texto, texto_professor, prof, aluno)
        if concluiu:
            self._prev_aluno_len = 0
        else:
            self._prev_aluno_len = len(self._obter_texto("aluno"))
        self._imagens(prof, aluno)

    def _textos_iguais(self, texto: str, texto_professor: str, prof: Gtk.TextBuffer, aluno: Gtk.TextBuffer) -> bool:
        """Verifica se o aluno completou o texto do professor."""
        if texto_professor == texto and texto_professor != "":
            if self.texto_do_arquivo:
                proxima = self.texto_do_arquivo.pop(0)
                self._set_buffer_text(prof, proxima)
                self.n_word_cache = -1
                self.professor_digitando(self._professor_texto)
            else:
                self.remover_arquivo(None)
                self._set_buffer_text(prof, "")
            self._set_buffer_text(aluno, "")
            self._atualizar_stats_label()
            return True
        return False

    def _textos_iguais_jogo_2(self, texto: str, texto_professor: str, prof: Gtk.TextBuffer, aluno: Gtk.TextBuffer) -> bool:
        """Verifica se o aluno completou a palavra no Jogo 2."""
        if texto_professor == texto and texto_professor != "":
            if self.texto_do_arquivo:
                proxima = self.texto_do_arquivo.pop(0)
                self._set_buffer_text(prof, proxima)
                self.n_word_cache = -1
                self.professor_digitando(self._professor_texto)
            else:
                self._set_buffer_text(prof, "")
            self._set_buffer_text(aluno, "")
            return True
        return False

    def _set_buffer_text(self, buf: Gtk.TextBuffer, text: str) -> None:
        self._atualizando_programaticamente = True
        try:
            buf.set_text(text)
        finally:
            self._atualizando_programaticamente = False

    def _imagens(self, _prof: Gtk.TextBuffer, _aluno: Gtk.TextBuffer) -> None:
        """Define os destaques de tecla (branca = próxima, vermelha = erro)."""
        texto = self._obter_texto("aluno")
        texto_professor = self._obter_texto("professor")
        if not texto_professor:
            self._esconder_popup()
            return

        if texto_professor.startswith(texto) and texto_professor != texto:
            self.cache = texto_professor[len(texto):][0]
            self._definir_imagem(
                self.cache, "brancas",
                sem_shift=self._caps_lock_ativo and self.cache.isalpha(),
            )
        elif not texto_professor.startswith(texto):
            if all([texto, self._apagar]):
                self._atualizando_programaticamente = True
                try:
                    self._aluno.do_backspace(self._aluno)
                finally:
                    self._atualizando_programaticamente = False
                self._prev_aluno_len = len(self._obter_texto("aluno"))
                texto = self._obter_texto("aluno")
            elif texto:
                self._definir_imagem("backspace", "brancas")
            if texto:
                self.red_cache = texto[-1]
                self._definir_imagem(self.red_cache, "vermelhas")
        self._colorir_texto(texto_professor, texto)

    def _imagens_jogo_2(self, _prof: Gtk.TextBuffer, _aluno: Gtk.TextBuffer) -> None:
        """Define os destaques de tecla no Jogo 2 conforme a dificuldade."""
        texto = self._obter_texto("aluno")
        texto_professor = self._obter_texto("professor")
        if not texto_professor:
            return

        if texto_professor.startswith(texto) and texto_professor != texto:
            self.cache = texto_professor[len(texto):][0]
            botao_ativo = int(self._niveis_botao.get_active_id() or "0")
            if botao_ativo > 0:
                self._definir_imagem(
                    self.cache, "interrogacao", "pequenas",
                    sem_shift=self._caps_lock_ativo and self.cache.isalpha(),
                )
            else:
                self._definir_imagem(
                    self.cache, "brancas",
                    sem_shift=self._caps_lock_ativo and self.cache.isalpha(),
                )
        elif not texto_professor.startswith(texto):
            if all([texto, self._apagar]):
                self._atualizando_programaticamente = True
                try:
                    self._aluno.do_backspace(self._aluno)
                finally:
                    self._atualizando_programaticamente = False
                self._prev_aluno_len = len(self._obter_texto("aluno"))
                texto = self._obter_texto("aluno")
            elif texto:
                self._definir_imagem("backspace", "brancas")
            if texto:
                self.red_cache = texto[-1]
                self._definir_imagem(self.red_cache, "interrogacao", "pequenas_red")
        self._colorir_texto(texto_professor, texto)

    def professor_digitando(self, _widget: Gtk.TextBuffer) -> None:
        """Gerencia o destaque inicial quando o texto do professor muda."""
        if self._atualizando_programaticamente:
            return
        texto_professor = self._obter_texto("professor")
        if texto_professor:
            self._normalizar_imagem()
            self.cache = self.prof_cache = texto_professor[0]
            self._definir_imagem(self.prof_cache, "brancas")
            self.n_word_cache = -1
        else:
            self._normalizar_imagem()
            self._esconder_popup()

    def auto_apagar_clicado(self, _widget: Gtk.CheckButton) -> None:
        self._apagar = not self._apagar
        self._set_buffer_text(self._aluno_texto, "")
        self._prev_aluno_len = 0
        if self.jogo_escolhido == "0":
            self.aluno_digitando(self._aluno_texto)
        else:
            self._jogo(None)
        self._aluno.grab_focus()

    def _normalizar_imagem(self) -> None:
        """Retorna as teclas previamente destacadas ao estado normal."""
        if self.cache:
            self._definir_imagem(self.cache, "normais")
            self.cache = ""
        if self.red_cache:
            self._definir_imagem(self.red_cache, "normais")
            self._definir_imagem("backspace", "normais")
            self.red_cache = ""
        if self.prof_cache:
            self._definir_imagem(self.prof_cache, "normais")
            self.prof_cache = ""

    def _definir_imagem(self, letra: str, pasta: str, nomeNaoDicionario: str = "", sem_shift: bool = False) -> None:
        """Atualiza a aparência de uma ou mais teclas para um caractere."""
        if not letra:
            return

        sequencia = dicionário.get(letra.lower(), [letra.lower()])
        ultima_tecla = None
        for imagem in sequencia:
            ultima_tecla = imagem
            self._keyboard.set_key_image(imagem, pasta, nomeNaoDicionario or imagem)

        if pasta == "brancas" and ultima_tecla is not None:
            self._dedos(letra, ultima_tecla)

        if letra.isupper() and letra.lower() in lr and ultima_tecla is not None and not sem_shift:
            shift = None
            if ultima_tecla.lower() in right_shift:
                shift = "direito"
            elif ultima_tecla.lower() in left_shift:
                shift = "esquerdo"
            if shift:
                shift_key = f"shift_{shift}"
                if pasta == "interrogacao" and nomeNaoDicionario == "pequenas_red":
                    self._keyboard.set_key_image(shift_key, pasta, f"shift_{shift}_vermelho")
                else:
                    self._keyboard.set_key_image(shift_key, pasta, shift_key)

    def _limpar_texto(self, usuario: str = "aluno") -> None:
        prof, aluno = self._professor_texto, self._aluno_texto
        self._atualizando_programaticamente = True
        try:
            if usuario in ("aluno", "ambos"):
                aluno.delete(aluno.get_start_iter(), aluno.get_end_iter())
                self._prev_aluno_len = 0
            if usuario in ("professor", "ambos"):
                prof.delete(prof.get_start_iter(), prof.get_end_iter())
                self.n_word_cache = -1
        finally:
            self._atualizando_programaticamente = False

    def _obter_texto(self, usuario: str) -> str:
        user = self._aluno_texto if usuario == "aluno" else self._professor_texto
        return user.get_text(user.get_start_iter(), user.get_end_iter(), False)

    def _dedos(self, letra: str, imagem: str) -> None:
        """Exibe a indicação do dedo correto na tecla alvo."""
        for idx, conjunto in enumerate(dedos):
            if (imagem and imagem.lower() in conjunto) or letra.lower() in conjunto:
                texto = str(idx % 4 + 1)
                self._mostrar_popup(imagem, texto)
                return
        if letra == " ":
            self._mostrar_popup("espaço", "5")
        else:
            self._esconder_popup()

    def arquivo_escolhido(self, widget: Gtk.FileChooserButton) -> None:
        """Abre um arquivo de texto e inicia o treino linha a linha."""
        filename = widget.get_filename()
        if not filename:
            return
        self._limpar_texto("ambos")
        try:
            with open(filename, "r", encoding="utf-8", errors="replace") as f:
                linhas = [linha.replace("\r\n", "\n") for linha in f.readlines()]
        except OSError:
            return

        if not linhas:
            return

        self.texto_do_arquivo = linhas
        self._total_linhas_arquivo = len(linhas)
        primeira = self.texto_do_arquivo.pop(0)
        self._set_buffer_text(self._professor_texto, primeira)
        self.professor_digitando(self._professor_texto)
        self._atualizar_stats_label()
        self._aluno.grab_focus()

    def remover_arquivo(self, _widget=None) -> None:
        """Remove o arquivo selecionado e limpa os campos."""
        if self._arquivo.get_filename():
            self._arquivo.unselect_file(self._arquivo.get_file())
        self._normalizar_imagem()
        self.texto_do_arquivo = []
        self._total_linhas_arquivo = 0
        self._limpar_texto("ambos")
        self._esconder_popup()
        self._atualizar_stats_label()

    def _mostrar_popup(self, key_name: str, texto: str) -> None:
        self._finger_label.set_text(f"Dedo: {texto}")
        rect = self._keyboard.get_key_rect(key_name)
        if rect is None:
            return
        self._popover_key = key_name
        self._poplabel.set_text(f"dedo: {texto}")
        if self._keyboard.get_realized() and rect.width > 1:
            self._popover.set_pointing_to(rect)
            if not self._popover.get_visible():
                self._popover.show()
        else:
            GLib.idle_add(self._mostrar_popup_realizado)

    def _mostrar_popup_realizado(self) -> bool:
        if self._popover_key and self._keyboard.get_realized():
            rect = self._keyboard.get_key_rect(self._popover_key)
            if rect is not None and rect.width > 1:
                self._popover.set_pointing_to(rect)
                self._popover.show()
        return False

    def _esconder_popup(self) -> None:
        self._popover_key = None
        self._popover.hide()
        self._poplabel.set_text("")
        self._finger_label.set_text("Dedo: —")

    def jogo_alterado(self, widget: Gtk.ComboBoxText) -> None:
        """Alterna entre modo livre e os jogos de treinamento."""
        self.remover_arquivo(None)
        self._keyboard.reset_all()
        self.cache = ""
        self.red_cache = ""
        self.prof_cache = ""
        self.jogo_escolhido = widget.get_active_id() or "0"
        self._caps_lock_ativo = False
        self._sequencia_teclas = ""
        self._prev_aluno_len = 0
        self._progresso_teclas = {}
        self._teclas_dominadas = set()
        self._par_teclas = []
        self._sequencias_par = 0
        self._rotulo_treino.set_text("")
        self._rotulo_treino.set_visible(self.jogo_escolhido == "5")
        self._niveis_botao.set_active_id("0")

        if self.jogo_escolhido == "0":
            self._niveis.set_visible(False)
            self._professor.set_sensitive(True)
            self._area_arquivo.set_sensitive(True)
            self._area_opcoes.set_sensitive(True)
            self._remover_palavra.set_visible(False)
        else:
            self._niveis.set_visible(self.jogo_escolhido != "5")
            self._professor.set_sensitive(False)
            self._area_arquivo.set_sensitive(False)
            self._auto_apagar.set_active(False)
            self._mostrar_maos.set_active(False)
            self._area_opcoes.set_sensitive(self.jogo_escolhido == "2")
            self._remover_palavra.set_visible(self.jogo_escolhido == "2")
            self._rotulo_treino.set_visible(self.jogo_escolhido == "5")
            self._jogo(None)
            self._aluno.grab_focus()

    def _colorir_texto(self, texto_p: str, texto: str) -> None:
        """Destaca em verde a palavra atual que o aluno está digitando."""
        prof = self._professor_texto
        condicoes = [
            bool(texto_p),
            texto.count(" ") <= texto_p.count(" "),
            texto_p.count(" ") > 0,
            texto.count(" ") != self.n_word_cache,
        ]
        if all(condicoes):
            # Destaca a palavra correspondente ao número de espaços digitados
            posicao = texto.count(" ")
            markup = colorir(texto_p, posicao)
            self._atualizando_programaticamente = True
            try:
                prof.set_text("")
                prof.insert_markup(prof.get_end_iter(), markup, -1)
            finally:
                self._atualizando_programaticamente = False
            self.n_word_cache = texto.count(" ")

    def _jogo(self, _widget) -> None:
        self.n_jogos[self.jogo_escolhido]()

    def _jogo1(self) -> None:
        """Jogo 1: Adivinhe a tecla."""
        letra = self._obter_texto("aluno")[-1:]
        self._set_buffer_text(self._aluno_texto, letra)

        if self.cache and letra:
            self._registrar_tentativa(letra == self.cache, 1)

        if letra == self.cache:
            if self.cache and self._niveis_botao.get_active_id() != "0":
                self._definir_imagem(self.cache, "interrogacao", "pequenas_red")
            else:
                self._normalizar_imagem()
            self.cache = choice(jogo1)
            self._definir_imagem(self.cache, "interrogacao", "pequenas")

    def _jogo2(self) -> None:
        """Jogo 2: Digite palavras."""
        self._definir_imagem("backspace", "normais")
        botao_ativo = int(self._niveis_botao.get_active_id() or "0")
        if botao_ativo == 0:
            self._normalizar_imagem()
        elif botao_ativo > 0 and self.cache:
            self._definir_imagem(self.cache, "interrogacao", "pequenas_red")

        prof = self._professor_texto
        texto = self._obter_texto("aluno")
        texto_professor = self._obter_texto("professor")

        if texto_professor:
            if texto_professor.startswith(texto):
                if len(texto) > self._prev_aluno_len:
                    self._registrar_tentativa(True, len(texto) - self._prev_aluno_len)
            elif texto and len(texto) >= self._prev_aluno_len:
                self._registrar_tentativa(False, 1)

        concluiu = self._textos_iguais_jogo_2(texto, texto_professor, prof, self._aluno_texto)
        if concluiu:
            self._prev_aluno_len = 0
        else:
            self._prev_aluno_len = len(self._obter_texto("aluno"))

        if not self._obter_texto("professor") and palavras:
            self._set_buffer_text(self._professor_texto, choice(palavras))
            self.n_word_cache = -1
        self._imagens_jogo_2(prof, self._aluno_texto)

    def _jogo3(self) -> None:
        """Jogo 3: Treinar acentos."""
        letra = self._obter_texto("aluno")[-1:]
        self._set_buffer_text(self._aluno_texto, letra)

        if self.cache and letra:
            self._registrar_tentativa(letra == self.cache, 1)

        if letra == self.cache:
            self._normalizar_imagem()
            self.cache = choice(jogo4)
            botao_ativo = int(self._niveis_botao.get_active_id() or "0")
            if botao_ativo == 0:
                self._definir_imagem(self.cache, "brancas")
            else:
                self._definir_imagem(self.cache, "interrogacao", "pequenas")
            self._set_buffer_text(self._professor_texto, self.cache)

    def _jogo5(self) -> None:
        """Treina quatro sequências aleatórias com duas teclas e troca as dominadas."""
        if len(self._par_teclas) < 2:
            self._atualizar_par_teclas()
        texto = self._obter_texto("aluno")
        anterior = self._prev_aluno_len

        if len(texto) > anterior and self._sequencia_teclas:
            esperado = self._sequencia_teclas[min(anterior, 3)]
            digitado = texto[-1].lower()
            progresso = self._progresso_teclas.setdefault(esperado, [0, 0])
            if digitado == esperado:
                self._registrar_tentativa(True)
                progresso[0] += 1
                if progresso[0] >= ACERTOS_CONSECUTIVOS_PARA_DOMINIO:
                    self._teclas_dominadas.add(esperado)
            else:
                self._registrar_tentativa(False)
                progresso[0] = 0
                progresso[1] += 1

            if digitado != esperado and self._apagar:
                self._set_buffer_text(self._aluno_texto, texto[:-1])
                texto = texto[:-1]
            else:
                self._prev_aluno_len = len(texto)

            if len(texto) >= 4:
                self._normalizar_imagem()
                self._set_buffer_text(self._aluno_texto, "")
                self._prev_aluno_len = 0
                self._sequencias_par = (self._sequencias_par + 1) % 4
                self._atualizar_par_teclas()
                self._gerar_sequencia_par()
        elif len(texto) < anterior:
            self._prev_aluno_len = len(texto)
        elif not self._sequencia_teclas:
            self._gerar_sequencia_par()

        if not self._par_teclas:
            self._normalizar_imagem()
            self._set_buffer_text(self._professor_texto, "")
            self._rotulo_treino.set_text(
                "Parabéns! Você memorizou todos os caracteres do português brasileiro."
            )
            return

        if self._obter_texto("professor") != self._sequencia_teclas:
            self._set_buffer_text(self._professor_texto, self._sequencia_teclas)
        self._normalizar_imagem()
        self._imagens(self._professor_texto, self._aluno_texto)
        par = " + ".join(tecla.upper() for tecla in self._par_teclas)
        self._rotulo_treino.set_text(
            f"Sequência {self._sequencias_par + 1} de 4  ·  teclas: {par}  ·  dominadas: {len(self._teclas_dominadas)}/{len(caracteres_pt_br)}"
        )

    def _atualizar_par_teclas(self) -> None:
        """Conserva teclas em treino e repõe cada tecla dominada por uma nova."""
        candidatos = [letra for letra in caracteres_pt_br if letra not in self._teclas_dominadas]
        par = [letra for letra in self._par_teclas if letra in candidatos]
        while len(par) < min(2, len(candidatos)):
            disponiveis = [letra for letra in candidatos if letra not in par]
            menor_progresso = min(self._progresso_teclas.get(letra, [0, 0])[0] for letra in disponiveis)
            menos_praticadas = [letra for letra in disponiveis if self._progresso_teclas.get(letra, [0, 0])[0] == menor_progresso]
            par.append(choice(menos_praticadas))
        self._par_teclas = par

    def _gerar_sequencia_par(self) -> None:
        if not self._par_teclas:
            self._atualizar_par_teclas()
        if not self._par_teclas:
            self._sequencia_teclas = ""
            return
        sequencia = [choice(self._par_teclas) for _ in range(4)]
        # Cada sequência apresenta as duas teclas do par ao menos uma vez.
        for indice, tecla in enumerate(self._par_teclas):
            if tecla not in sequencia:
                sequencia[indice] = tecla
        shuffle(sequencia)
        self._sequencia_teclas = "".join(sequencia)

    def _nivel_alterado(self, widget: Gtk.ComboBoxText) -> None:
        """Altera o nível de dificuldade dos jogos."""
        nivel = widget.get_active_id() or "0"
        jogo_id = self.jogo_escolhido + nivel
        if jogo_id in ("12", "22"):
            for letra in jogo1:
                self._definir_imagem(letra, "interrogacao", "pequenas_red")
        else:
            self._keyboard.reset_all()

        if self.cache:
            if self.jogo_escolhido == "3" and nivel == "0":
                self._definir_imagem(self.cache, "brancas")
            else:
                self._definir_imagem(self.cache, "interrogacao", "pequenas")
        self._aluno.grab_focus()

    def _remover_palavra_funcao(self, _widget) -> None:
        """Adiciona a palavra atual à lista negativa e sorteia outra."""
        palavra = self._obter_texto("professor").strip()
        if palavra:
            if palavra not in palavras_erradas:
                palavras_erradas.append(palavra)
                with open(palavras_erradas_path, "a", encoding="utf-8") as file:
                    file.write(palavra + "\n")
            if palavra in palavras:
                palavras.remove(palavra)

        self._normalizar_imagem()
        self._set_buffer_text(self._aluno_texto, "")
        self._prev_aluno_len = 0
        if palavras:
            self._set_buffer_text(self._professor_texto, choice(palavras))
        else:
            self._set_buffer_text(self._professor_texto, "")
        self.n_word_cache = -1
        if self.jogo_escolhido == "2":
            self._imagens_jogo_2(self._professor_texto, self._aluno_texto)
        else:
            self.aluno_digitando(self._aluno_texto)
        self._aluno.grab_focus()


def main():
    app = Janela()  # noqa
    Gtk.main()
