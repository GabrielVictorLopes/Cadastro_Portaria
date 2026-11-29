"""Painel de indicadores (dashboard)."""

import tkinter as tk

from nucleo.constantes import FONTE
from nucleo.estado import T
from interface.arredondado import criar_moldura
from interface.base import criar_quadro, criar_rotulo


# ======================================================================
# INTERFACE: DASHBOARD (indicadores)
# ======================================================================
# (indicador, rótulo, cor do número): um cartão para cada
CARTOES_INDICADORES = [
    ("total", "TOTAL", "azul"),
    ("dentro", "DENTRO AGORA", "verde"),
    ("saiu", "SAÍRAM", "texto"),
    ("entradas_hoje", "ENTRADAS HOJE", "azul"),
    ("veiculos", "VEÍCULOS DENTRO", "verde"),
]
# Quem está dentro agora, por tipo (linha pequena sob "DENTRO AGORA")
DETALHE_DENTRO = [("visitantes", "visitante", "visitantes"),
                  ("moradores", "morador", "moradores"),
                  ("funcionarios", "funcionário", "funcionários"),
                  ("prestadores", "prestador", "prestadores"),
                  ("entregadores", "entregador", "entregadores")]


def criar_dashboard(pai):
    """Indicadores no topo: cinco cartões lado a lado, do mesmo tamanho."""
    T.var_ind = {chave: tk.StringVar(value="0") for chave, _, _ in CARTOES_INDICADORES}
    T.var_detalhe_dentro = tk.StringVar(value="")
    faixa = criar_quadro(pai, "fundo")
    faixa.pack(fill="x", pady=(0, 10))

    for coluna, (chave, rotulo, cor_numero) in enumerate(CARTOES_INDICADORES):
        faixa.columnconfigure(coluna, weight=1, uniform="indicadores")
        cartao = criar_moldura(faixa)
        cartao.grid(row=0, column=coluna, sticky="nsew", padx=(0 if coluna == 0 else 10, 0))
        criar_rotulo(cartao, rotulo, "card", "suave",
                     (FONTE, 8, "bold")).pack(anchor="w", padx=14, pady=(10, 0))
        criar_rotulo(cartao, "", "card", cor_numero, (FONTE, 20, "bold"),
                     textvariable=T.var_ind[chave]).pack(anchor="w", padx=14)
        detalhe = T.var_detalhe_dentro if chave == "dentro" else None
        rotulo_detalhe = criar_rotulo(cartao, "", "card", "suave", (FONTE, 8),
                                      textvariable=detalhe, justify="left")
        rotulo_detalhe.pack(anchor="w", padx=14, pady=(0, 10))
        # Com muitos tipos dentro, o texto quebra a linha em vez de ser cortado
        cartao.bind("<Configure>", lambda e, r=rotulo_detalhe:
                    r.configure(wraplength=max(e.width - 28, 50)))


def texto_detalhe_dentro(indicadores):
    """'3 visitantes · 1 funcionário' (só os tipos com alguém dentro)."""
    partes = [f"{indicadores[chave]} {singular if indicadores[chave] == 1 else plural}"
              for chave, singular, plural in DETALHE_DENTRO if indicadores[chave]]
    return " · ".join(partes) if partes else "ninguém dentro"
