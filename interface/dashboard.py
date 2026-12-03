"""Painel de indicadores (dashboard)."""

import tkinter as tk

from nucleo.constantes import FONTE
from nucleo.estado import T
from interface.arredondado import criar_moldura
from interface.base import criar_quadro, criar_rotulo, ir_para_aba
from nucleo.modulos import em_aberto, listar


# ======================================================================
# INTERFACE: DASHBOARD (indicadores)
# ======================================================================
# (indicador, rótulo, cor do número): um cartão para cada
CARTOES_INDICADORES = [
    ("dentro", "DENTRO AGORA", "verde"),
    ("entradas_hoje", "ENTRADAS HOJE", "azul"),
    ("veiculos", "VEÍCULOS", "verde"),
]
# Pendências dos módulos: (módulo, rótulo, legenda)
CARTOES_PENDENCIAS = [("encomendas", "ENCOMENDAS", "aguardando retirada"),
                      ("chaves", "CHAVES", "emprestadas"),
                      ("ocorrencias", "OCORRÊNCIAS", "abertas")]
# Quem está dentro agora, por tipo (linha pequena sob "DENTRO AGORA")
DETALHE_DENTRO = [("visitantes", "visitante", "visitantes"),
                  ("moradores", "morador", "moradores"),
                  ("funcionarios", "funcionário", "funcionários"),
                  ("prestadores", "prestador", "prestadores"),
                  ("entregadores", "entregador", "entregadores")]


def criar_dashboard(pai):
    """Indicadores no topo: cartões lado a lado, do mesmo tamanho."""
    T.var_ind = {chave: tk.StringVar(value="0") for chave, _, _ in CARTOES_INDICADORES}
    T.var_detalhe_dentro = tk.StringVar(value="")
    faixa = criar_quadro(pai, "fundo")
    faixa.pack(fill="x", pady=(0, 10))

    for coluna, (chave, rotulo, cor_numero) in enumerate(CARTOES_INDICADORES):
        faixa.columnconfigure(coluna, weight=1, uniform="indicadores")
        cartao = criar_moldura(faixa)
        cartao.grid(row=0, column=coluna, sticky="nsew", padx=(0 if coluna == 0 else 10, 0))
        criar_rotulo(cartao, rotulo, "card", "suave",
                     (FONTE, 8, "bold")).pack(anchor="w", padx=10, pady=(10, 0))
        criar_rotulo(cartao, "", "card", cor_numero, (FONTE, 24, "bold"),
                     textvariable=T.var_ind[chave]).pack(anchor="w", padx=10)
        detalhe = T.var_detalhe_dentro if chave == "dentro" else None
        rotulo_detalhe = criar_rotulo(cartao, "", "card", "suave", (FONTE, 8),
                                      textvariable=detalhe, justify="left")
        rotulo_detalhe.pack(anchor="w", padx=10, pady=(0, 10))
        # Com muitos tipos dentro, o texto quebra a linha em vez de ser cortado
        cartao.bind("<Configure>", lambda e, r=rotulo_detalhe:
                    r.configure(wraplength=max(e.width - 20, 50)))
    criar_pendencias(faixa, len(CARTOES_INDICADORES))


def criar_pendencias(faixa, primeira_coluna):
    """Cartões do que está pendente nos módulos; um clique abre a aba."""
    T.var_pendencias = {}
    for coluna, (modulo, rotulo, legenda) in enumerate(CARTOES_PENDENCIAS, primeira_coluna):
        faixa.columnconfigure(coluna, weight=1, uniform="indicadores")
        cartao = criar_moldura(faixa)
        cartao.grid(row=0, column=coluna, sticky="nsew", padx=(10, 0))
        T.var_pendencias[modulo] = tk.StringVar(value="0")
        partes = [
            criar_rotulo(cartao, rotulo, "card", "suave", (FONTE, 8, "bold")),
            criar_rotulo(cartao, "", "card", "azul", (FONTE, 24, "bold"),
                         textvariable=T.var_pendencias[modulo]),
            criar_rotulo(cartao, legenda, "card", "suave", (FONTE, 8))]
        for parte, margem in zip(partes, ((10, 0), 0, (0, 10))):
            parte.pack(anchor="w", padx=10, pady=margem)
        for parte in partes + [cartao]:
            parte.configure(cursor="hand2")
            parte.bind("<Button-1>", lambda e, m=modulo: ir_para_aba(m))
    atualizar_pendencias()


def atualizar_pendencias():
    """Conta o que está em aberto em cada módulo com cartão no painel."""
    for modulo, variavel in getattr(T, "var_pendencias", {}).items():
        variavel.set(str(sum(1 for item in listar(modulo) if em_aberto(modulo, item))))


def texto_detalhe_dentro(indicadores):
    """'3 visitantes · 1 funcionário' (só os tipos com alguém dentro)."""
    partes = [f"{indicadores[chave]} {singular if indicadores[chave] == 1 else plural}"
              for chave, singular, plural in DETALHE_DENTRO if indicadores[chave]]
    return " · ".join(partes) if partes else "ninguém dentro"
