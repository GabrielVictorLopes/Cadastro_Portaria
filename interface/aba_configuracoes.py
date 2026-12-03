"""Aba Configurações."""

import os
import tkinter as tk
from tkinter import messagebox, ttk

from nucleo.constantes import (
    ARQ_BANCO, ARQ_CONFIG, FONTE, PASTA_DADOS, VERSAO)
from nucleo.estado import T, config
from nucleo.calculos import opcoes_filtro_situacao
from nucleo.persistencia import registrar_historico, salvar_configuracoes
from interface.base import (
    criar_botao, criar_cartao, criar_lista, criar_quadro, criar_rotulo, criar_texto,
    escrever_texto, mostrar_status)
from interface.janela import aplicar_tema
from interface.atualizacao import atualizar_historico, atualizar_tabela
from interface.tabela import aplicar_colunas_visiveis


# ======================================================================
# INTERFACE: ABA CONFIGURAÇÕES
# ======================================================================
def criar_aba_configuracoes(aba):
    corpo = criar_quadro(aba, "fundo")
    corpo.pack(fill="both", expand=True, padx=2, pady=8)
    cartao, conteudo, _ = criar_cartao(corpo, "Configurações")
    cartao.pack(fill="x")

    T.var_config_tema = tk.StringVar(value=config["tema"].capitalize())
    T.var_config_tempo = tk.StringVar(value=str(config["tempo_max_horas"]))
    T.var_config_alerta = tk.BooleanVar(value=config["alerta_ativo"])
    T.var_config_motivo = tk.BooleanVar(value=config["mostrar_motivo"])
    T.var_config_veiculo = tk.BooleanVar(value=config["mostrar_veiculo"])
    T.var_config_cpf = tk.BooleanVar(value=config["mostrar_cpf"])

    criar_rotulo(conteudo, "Tema:").grid(row=0, column=0, sticky="w", pady=6)
    criar_lista(conteudo, T.var_config_tema, ["Claro", "Escuro"], 12)\
        .grid(row=0, column=1, sticky="w", padx=10)
    criar_rotulo(conteudo, "Tempo máximo de permanência (horas):")\
        .grid(row=1, column=0, sticky="w", pady=6)
    ttk.Spinbox(conteudo, from_=1, to=72, width=6, textvariable=T.var_config_tempo)\
        .grid(row=1, column=1, sticky="w", padx=10)
    ttk.Checkbutton(conteudo, text="Alertar quando a permanência passar do tempo máximo",
                    variable=T.var_config_alerta).grid(row=2, column=0, columnspan=3,
                                                       sticky="w", pady=6)
    criar_rotulo(conteudo, "Colunas opcionais da tabela:")\
        .grid(row=3, column=0, sticky="w", pady=(10, 0))
    ttk.Checkbutton(conteudo, text="Mostrar a coluna Motivo",
                    variable=T.var_config_motivo).grid(row=4, column=0, columnspan=3,
                                                       sticky="w")
    ttk.Checkbutton(conteudo, text="Mostrar a coluna Veículo (placa)",
                    variable=T.var_config_veiculo).grid(row=5, column=0, columnspan=3,
                                                        sticky="w")
    ttk.Checkbutton(conteudo, text="Mostrar a coluna CPF",
                    variable=T.var_config_cpf).grid(row=6, column=0, columnspan=3,
                                                    sticky="w")
    criar_botao(conteudo, "Salvar configurações", salvar_configuracoes_da_tela,
                "verde", 22).grid(row=7, column=0, sticky="w", pady=(14, 0))
    criar_rotulo(conteudo, f"As configurações ficam em {ARQ_CONFIG}, na pasta:\n"
                           f"{PASTA_DADOS}", "card", "suave", (FONTE, 9), justify="left")\
        .grid(row=8, column=0, columnspan=3, sticky="w", pady=(12, 0))


def salvar_configuracoes_da_tela():
    """Valida e aplica as configurações escolhidas."""
    try:
        horas = int(T.var_config_tempo.get())
    except ValueError:
        horas = 0
    if not 1 <= horas <= 72:
        messagebox.showwarning("Tempo máximo inválido",
                               "Informe um número inteiro de horas entre 1 e 72.")
        return

    novas = {"tema": T.var_config_tema.get().lower(), "tempo_max_horas": horas,
             "alerta_ativo": bool(T.var_config_alerta.get()),
             "mostrar_motivo": bool(T.var_config_motivo.get()),
             "mostrar_veiculo": bool(T.var_config_veiculo.get()),
             "mostrar_cpf": bool(T.var_config_cpf.get())}
    alteradas = [f"{chave}: {config[chave]} → {valor}" for chave, valor in novas.items()
                 if config[chave] != valor]
    config.update(novas)
    atualizar_opcoes_situacao()

    if not salvar_configuracoes():
        messagebox.showerror("Erro ao salvar",
                             "Não foi possível gravar o arquivo de configurações. "
                             "As mudanças valem apenas até fechar o programa.")
    else:
        mostrar_status("Configurações salvas.")
        if alteradas:
            registrar_historico("Configuração", "", "Configurações", "; ".join(alteradas))
    aplicar_tema()
    aplicar_colunas_visiveis()
    atualizar_tabela()
    atualizar_historico()


def atualizar_opcoes_situacao():
    """Troca as opções do filtro de situação quando o alerta é ligado/desligado."""
    opcoes = opcoes_filtro_situacao()
    T.lista_situacao.configure(values=opcoes)
    if T.var_filtro_situacao.get() not in opcoes:
        T.var_filtro_situacao.set("Todos")
