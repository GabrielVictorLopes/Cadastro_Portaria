"""Montagem da interface e inicialização do programa."""

import sys
import tkinter as tk
import traceback
from tkinter import messagebox

from nucleo.estado import S, T, config
from nucleo.autenticacao import garantir_usuario_padrao
from nucleo.persistencia import (
    carregar_configuracoes, carregar_registros, obter_trava, salvar_configuracoes)
from popular_banco import carregar_exemplos, sistema_vazio
from interface.aba_modulo import atualizar_modulo
from interface.dashboard import atualizar_pendencias
from interface.login import mostrar_login
from interface.janela import (
    aplicar_tema, atualizar_relogio, criar_barra_status, criar_cabecalho,
    criar_janela)
from interface.formulario import criar_janela_formulario, limpar_formulario
from interface.atualizacao import (
    atualizar_cabecalhos, atualizar_historico, atualizar_tabela)
from interface.tabela import criar_menu_contexto
from interface.navegacao import configurar_atalhos, criar_abas


# ======================================================================
# FECHAMENTO E INICIALIZAÇÃO
# ======================================================================


def mostrar_avisos_carregamento(avisos):
    """Mostra, de forma amigável, os avisos encontrados ao carregar os dados."""
    detalhes = avisos[:8]
    if len(avisos) > 8:
        detalhes.append(f"... e mais {len(avisos) - 8} aviso(s).")
    messagebox.showwarning("Atenção ao carregar os registros",
                           "\n\n".join(detalhes))


def criar_interface():
    """Monta a tela inteira."""
    criar_janela()
    criar_cabecalho()
    criar_barra_status()
    criar_abas()
    criar_janela_formulario()
    criar_menu_contexto()
    aplicar_tema()


def mostrar_erro_inesperado(tipo, valor, rastro):
    """
    Erro não previsto em um botão ou atalho: em vez de falhar em silêncio
    (o que acontece ao abrir sem terminal), avisa o usuário. Os dados já
    salvos não são afetados.
    """
    if sys.stderr is not None:          # no executável não há terminal
        traceback.print_exception(tipo, valor, rastro, file=sys.stderr)
    messagebox.showerror("Erro inesperado",
                         "Ocorreu um erro inesperado nesta ação.\n"
                         "Os dados já salvos não foram afetados.\n\n"
                         f"Detalhe: {tipo.__name__}: {valor}")


def avisar_ja_aberto():
    """Mostra o aviso de que outra cópia do programa já está aberta."""
    raiz = tk.Tk()
    raiz.withdraw()
    messagebox.showerror("Cadastro de Portaria",
                         "O sistema já está aberto em outra janela.\n\n"
                         "Use a janela que já está aberta: duas cópias abertas "
                         "ao mesmo tempo apagariam as alterações uma da outra.",
                         parent=raiz)
    raiz.destroy()


def avisar_erro_login(detalhe):
    """Mostra o aviso de que o banco de usuários (login) não pôde ser acessado."""
    raiz = tk.Tk()
    raiz.withdraw()
    messagebox.showerror("Cadastro de Portaria",
                         "Não foi possível acessar o banco de usuários "
                         "(dados/portaria.db).\n\n"
                         f"Detalhe: {detalhe}", parent=raiz)
    raiz.destroy()


def oferecer_exemplos():
    """
    Com o sistema vazio, pergunta (uma única vez) se deve cadastrar dados
    fictícios para demonstração.
    """
    if config["exemplos_perguntado"] or S.leitura_falhou or not sistema_vazio():
        return
    resposta = messagebox.askyesno(
        "Dados de exemplo",
        "O sistema está vazio.\n\nDeseja cadastrar dados de exemplo (fictícios) em "
        "Portaria, Encomendas, Chaves, Ocorrências e Autorizados?",
        parent=T.janela)
    config["exemplos_perguntado"] = True
    salvar_configuracoes()
    if not resposta:
        return
    ok, erro = carregar_exemplos()
    if not ok:
        messagebox.showerror("Dados de exemplo",
                             f"Não foi possível carregar os exemplos.\n\nDetalhe: {erro}",
                             parent=T.janela)
        return
    atualizar_tabela()
    atualizar_historico()
    for modulo in T.modulos:
        atualizar_modulo(modulo)
    atualizar_pendencias()


def iniciar():
    if not obter_trava():
        avisar_ja_aberto()
        return
    carregar_configuracoes()
    ok, erro = garantir_usuario_padrao()
    if not ok:
        avisar_erro_login(erro)
        return
    usuario = mostrar_login()
    if not usuario:
        return
    S.usuario = usuario
    criar_interface()
    T.janela.report_callback_exception = mostrar_erro_inesperado
    avisos = carregar_registros()
    limpar_formulario()
    atualizar_cabecalhos()
    atualizar_tabela()
    atualizar_historico()
    configurar_atalhos()
    atualizar_relogio()
    if avisos:
        mostrar_avisos_carregamento(avisos)
    else:
        oferecer_exemplos()
    T.janela.mainloop()
