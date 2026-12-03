"""
Visual arredondado: botões, campos de texto, listas e cartões com cantos curvos.

O Tkinter comum só desenha retângulos. Os componentes ttk, porém, aceitam
IMAGENS como fundo e as esticam sem deformar os cantos (a imagem é dividida
em 9 partes: os 4 cantos ficam fixos e o resto estica). As imagens dos cantos
são geradas aqui, pixel a pixel, com a borda suavizada (anti-serrilhado),
usando só tk.PhotoImage — nenhuma biblioteca extra.

Cada imagem é desenhada já "por cima" da cor do fundo onde o componente fica
(cartão ou fundo da janela); por isso há duas variantes de cada estilo:
'Card' e 'Fundo'. Ao trocar o tema, as mesmas imagens são redesenhadas.
"""

import tkinter as tk
from tkinter import ttk

from nucleo.constantes import ESTILOS_BOTAO, FONTE

RAIO = 8                # botões, campos e listas
RAIO_CARTAO = 12        # cartões (áreas com borda)
VARIANTES = {"Card": "card", "Fundo": "fundo"}
# Parte do meio das imagens (a que estica). O ttk estica uma imagem REPETINDO
# esse pedaço: se ele tiver só 2 pixels, um cartão grande precisa de dezenas de
# milhares de cópias a cada redesenho, e a janela fica lenta. Com 64 pixels,
# bastam poucas cópias.
MEIO = 64


# ======================================================================
# DESENHO DAS IMAGENS (retângulo arredondado com borda suavizada)
# ======================================================================
def _rgb(cor):
    cor = cor.lstrip("#")
    return tuple(int(cor[i:i + 2], 16) for i in (0, 2, 4))


def _misturar(c1, c2, quanto):
    """Cor entre c1 e c2 ('quanto' = 0 -> c1, 1 -> c2)."""
    return tuple(round(a + (b - a) * quanto) for a, b in zip(c1, c2))


def _cobertura(distancia):
    """Quanto do pixel fica dentro da forma (0 a 1), pela distância até a borda."""
    return min(max(0.5 - distancia, 0.0), 1.0)


def desenhar_retangulo(imagem, tamanho, raio, preenchimento, fundo, borda=None,
                       largura_borda=0.0):
    """Desenha na imagem (tamanho x tamanho) um retângulo arredondado."""
    fundo, preenchimento = _rgb(fundo), _rgb(preenchimento)
    borda = _rgb(borda) if borda else preenchimento
    metade = tamanho / 2
    linhas = []
    for y in range(tamanho):
        pixels = []
        for x in range(tamanho):
            # distância (com sinal) até a borda do retângulo arredondado
            qx = abs(x + 0.5 - metade) - (metade - raio)
            qy = abs(y + 0.5 - metade) - (metade - raio)
            fora = (max(qx, 0) ** 2 + max(qy, 0) ** 2) ** 0.5
            distancia = fora + min(max(qx, qy), 0) - raio
            cor = _misturar(fundo, borda, _cobertura(distancia))
            if largura_borda:
                cor = _misturar(cor, preenchimento, _cobertura(distancia + largura_borda))
            pixels.append("#%02x%02x%02x" % cor)
        linhas.append("{" + " ".join(pixels) + "}")
    imagem.put(" ".join(linhas), to=(0, 0))


def ampliar_imagem(pequena, grande, tamanho, borda):
    """
    Copia a imagem 'pequena' (tamanho x tamanho) para a 'grande': os cantos
    (borda x borda) são copiados como estão e as faixas do meio são repetidas
    até preencher o espaço (o comando 'copy' do Tk repete a origem sozinho).
    """
    total = grande.width()
    # (início, fim) de cada faixa: canto, meio e canto
    origem = [(0, borda), (borda, tamanho - borda), (tamanho - borda, tamanho)]
    destino = [(0, borda), (borda, total - borda), (total - borda, total)]
    for (oy1, oy2), (dy1, dy2) in zip(origem, destino):
        for (ox1, ox2), (dx1, dx2) in zip(origem, destino):
            grande.tk.call(grande, "copy", pequena, "-from", ox1, oy1, ox2, oy2,
                           "-to", dx1, dy1, dx2, dy2)


# ======================================================================
# ESTILOS ttk ARREDONDADOS
# ======================================================================
def variante(pai, paleta):
    """'Fundo' se o componente fica sobre o fundo da janela; senão 'Card'."""
    try:
        return "Fundo" if pai.cget("bg") == paleta["fundo"] else "Card"
    except tk.TclError:
        return "Card"


def nome_botao(estilo, var):
    return f"{estilo.capitalize()}{var}.TButton"


def aplicar_estilo_arredondado(raiz, paleta):
    """
    Cria (na primeira vez) ou redesenha (ao trocar o tema) as imagens e os
    estilos arredondados desta janela raiz.
    """
    estilo = ttk.Style(raiz)
    if not hasattr(raiz, "_imagens_arredondadas"):
        raiz._imagens_arredondadas = {}
        raiz._elementos_criados = set()
    imagens = raiz._imagens_arredondadas
    criados = raiz._elementos_criados

    def imagem(nome, tamanho, raio, preenchimento, fundo, borda=None, largura_borda=0.0):
        # Desenha pixel a pixel uma imagem pequena (rápido) e depois a amplia,
        # repetindo as faixas do meio (os cantos ficam iguais).
        pequena = tk.PhotoImage(master=raiz, width=tamanho, height=tamanho)
        desenhar_retangulo(pequena, tamanho, raio, preenchimento, fundo, borda,
                           largura_borda)
        if nome not in imagens:
            grande = tamanho - 2 + MEIO
            imagens[nome] = tk.PhotoImage(master=raiz, width=grande, height=grande)
        ampliar_imagem(pequena, imagens[nome], tamanho, raio + 2)
        return imagens[nome]

    def elemento(nome, normal, *estados, borda, folga=2):
        # 'border' marca os cantos que não esticam; 'padding' é a folga interna
        # (sem ela, o tamanho dos cantos viraria espaço vazio dentro do botão).
        if nome not in criados:     # um elemento só pode ser criado uma vez
            # width/height: tamanho mínimo = o da imagem pequena (a grande só
            # existe para o redesenho ficar rápido)
            estilo.element_create(nome, "image", normal, *estados, border=borda,
                                  padding=folga, sticky="nsew",
                                  width=2 * borda + 2, height=2 * borda + 2)
            criados.add(nome)

    tam, tam_cartao = 2 * RAIO + 6, 2 * RAIO_CARTAO + 6
    for var, chave_fundo in VARIANTES.items():
        fundo = paleta[chave_fundo]

        # --- Botões: uma cor para cada estilo, mais escura ao passar o mouse ---
        for nome_estilo, (cor, cor_hover, cor_texto) in ESTILOS_BOTAO.items():
            nome = nome_botao(nome_estilo, var)
            normal = imagem(f"{nome}.n", tam, RAIO, paleta[cor], fundo)
            hover = imagem(f"{nome}.h", tam, RAIO, paleta[cor_hover], fundo)
            apagado = imagem(f"{nome}.d", tam, RAIO, fundo, fundo,
                             paleta["borda"], 1.5)
            elemento(f"{nome}.borda", normal, ("disabled", apagado),
                     ("pressed", hover), ("active", hover),
                     ("focus", hover), borda=RAIO + 2)
            estilo.layout(nome, [(f"{nome}.borda", {"sticky": "nsew", "children": [
                ("Button.padding", {"sticky": "nsew", "children": [
                    ("Button.label", {"sticky": "nsew"})]})]})])
            estilo.configure(nome, foreground=paleta[cor_texto], background=fundo,
                             font=(FONTE, 10, "bold"), padding=(14, 7), anchor="center",
                             relief="flat", borderwidth=0)
            estilo.map(nome, foreground=[("disabled", paleta["suave"])])

        # --- Campos de texto e listas: contorno que fica colorido no foco ---
        campo = imagem(f"Campo{var}.n", tam, RAIO, paleta["campo"], fundo,
                       paleta["borda"], 1.5)
        campo_foco = imagem(f"Campo{var}.f", tam, RAIO, paleta["campo"], fundo,
                            paleta["azul"], 2.2)
        elemento(f"Campo{var}.campo", campo, ("focus", campo_foco), borda=RAIO + 2)
        estilo.layout(f"Campo{var}.TEntry", [(f"Campo{var}.campo", {
            "sticky": "nswe", "children": [("Entry.padding", {"sticky": "nswe", "children": [
                ("Entry.textarea", {"sticky": "nswe"})]})]})])
        estilo.configure(f"Campo{var}.TEntry", padding=(10, 5), foreground=paleta["texto"],
                         insertcolor=paleta["texto"], selectbackground=paleta["selecao"],
                         selectforeground=paleta["texto"], background=fundo)

        elemento(f"Lista{var}.campo", campo, ("focus", campo_foco), borda=RAIO + 2)
        estilo.layout(f"Lista{var}.TCombobox", [(f"Lista{var}.campo", {
            "sticky": "nswe", "children": [
                ("Combobox.downarrow", {"side": "right", "sticky": "ns"}),
                ("Combobox.padding", {"expand": "1", "sticky": "nswe", "children": [
                    ("Combobox.textarea", {"sticky": "nswe"})]})]})])
        estilo.configure(f"Lista{var}.TCombobox", padding=(10, 4), foreground=paleta["texto"],
                         background=paleta["campo"], arrowcolor=paleta["texto"],
                         bordercolor=paleta["campo"], lightcolor=paleta["campo"],
                         darkcolor=paleta["campo"], arrowsize=12)
        estilo.map(f"Lista{var}.TCombobox",
                   foreground=[("readonly", paleta["texto"])],
                   selectbackground=[("readonly", paleta["campo"])],
                   selectforeground=[("readonly", paleta["texto"])],
                   background=[("active", paleta["campo"]), ("readonly", paleta["campo"])])

    # --- Cartões (sempre sobre o fundo da janela) ---
    fundo = paleta["fundo"]
    for nome, cor_borda, largura in (("Cartao", paleta["borda"], 1.2),
                                     ("CartaoEdicao", paleta["amarelo"], 2.4)):
        normal = imagem(f"{nome}.n", tam_cartao, RAIO_CARTAO, paleta["card"], fundo,
                        cor_borda, largura)
        elemento(f"{nome}.borda", normal, borda=RAIO_CARTAO + 2, folga=0)
        estilo.layout(f"{nome}.TFrame", [(f"{nome}.borda", {"sticky": "nsew"})])
        estilo.configure(f"{nome}.TFrame", background=fundo)


def criar_moldura(pai, padding=0, edicao=False):
    """Cartão arredondado (ttk.Frame). Os filhos ficam dentro, com folga nos cantos."""
    return ttk.Frame(pai, style="CartaoEdicao.TFrame" if edicao else "Cartao.TFrame",
                     padding=padding)
