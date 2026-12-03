"""Aba Usuários: cadastrar, renomear, redefinir senha e excluir quem acessa o sistema."""

import tkinter as tk
from tkinter import messagebox, simpledialog

from nucleo.autenticacao import (
    SENHA_MINIMA, alterar_senha, cadastrar_usuario, codigo_usuario, excluir_usuario,
    listar_usuarios, redefinir_senha, renomear_usuario)
from nucleo.constantes import FONTE
from nucleo.estado import S, T
from interface.base import (
    criar_botao, criar_campo_texto, criar_cartao, criar_quadro, criar_rotulo,
    criar_tabela_simples, mostrar_status)
from interface.atualizacao import atualizar_historico


# ======================================================================
# INTERFACE: ABA USUÁRIOS
# ======================================================================
def criar_aba_usuarios(aba):
    corpo = criar_quadro(aba, "fundo")
    corpo.pack(fill="both", expand=True, padx=2, pady=8)

    # --- Novo usuário ---
    cartao, conteudo, _ = criar_cartao(corpo, "Cadastrar novo usuário")
    cartao.pack(fill="x", pady=(0, 8))
    T.var_novo_usuario = tk.StringVar()
    T.var_nova_senha = tk.StringVar()
    T.var_confirma_senha = tk.StringVar()
    for coluna in range(3):
        conteudo.columnconfigure(coluna, weight=1, uniform="usuarios")
    campos = [("Nome de usuário * (3 a 30: letras, números, . - _)", T.var_novo_usuario, ""),
              (f"Senha * (mínimo {SENHA_MINIMA} caracteres)", T.var_nova_senha, "•"),
              ("Confirme a senha *", T.var_confirma_senha, "•")]
    for coluna, (texto, variavel, oculto) in enumerate(campos):
        criar_rotulo(conteudo, texto).grid(row=0, column=coluna, sticky="w", padx=(0, 12))
        campo = criar_campo_texto(conteudo, variavel)
        campo.configure(show=oculto)
        campo.grid(row=1, column=coluna, sticky="ew", ipady=4, padx=(0, 12), pady=(2, 8))
        campo.bind("<Return>", lambda e: cadastrar())
    criar_botao(conteudo, "Cadastrar usuário", cadastrar, "verde", 18)\
        .grid(row=2, column=0, sticky="w")

    # --- Lista ---
    cartao, conteudo, _ = criar_cartao(corpo, "Usuários com acesso ao sistema")
    cartao.pack(fill="both", expand=True)
    acoes = criar_quadro(conteudo)
    acoes.pack(fill="x", pady=(0, 8))
    criar_botao(acoes, "Renomear", renomear, "amarelo", 12).pack(side="left")
    criar_botao(acoes, "Redefinir senha", redefinir, "azul", 16).pack(side="left", padx=8)
    criar_botao(acoes, "Excluir", excluir, "vermelho", 10).pack(side="left")
    criar_botao(acoes, "Trocar minha senha", trocar_minha_senha, "cinza", 19)\
        .pack(side="right")
    quadro, T.tabela_usuarios = criar_tabela_simples(
        conteudo, [("codigo", "Código", 90, "center"), ("usuario", "Usuário", 260, "w"),
                   ("situacao", "Situação", 320, "w")], 8)
    quadro.pack(fill="both", expand=True)
    criar_rotulo(conteudo, "Redefinir senha cria uma senha provisória: no próximo login a "
                           "pessoa é obrigada a trocá-la. Ninguém exclui o próprio usuário, "
                           "e o último usuário não pode ser excluído. Todas as alterações "
                           "ficam na aba Auditoria.", "card", "suave", (FONTE, 9),
                 wraplength=1000, justify="left").pack(anchor="w", pady=(6, 0))
    atualizar_usuarios()


def atualizar_usuarios():
    tabela = T.tabela_usuarios
    for item in tabela.get_children():
        tabela.delete(item)
    for u in listar_usuarios():
        situacao = "Deve trocar a senha no próximo login" if u["deve_trocar_senha"] \
            else "Ativo"
        nome = u["usuario"] + ("   (você)" if u["usuario"] == S.usuario else "")
        tabela.insert("", tk.END, iid=u["usuario"],
                      values=(codigo_usuario(u["id"]), nome, situacao))


def usuario_selecionado(acao):
    selecao = T.tabela_usuarios.selection()
    if not selecao:
        messagebox.showwarning("Atenção", f"Selecione um usuário na lista para {acao}.")
        return None
    return selecao[0]


def depois_de_alterar(mensagem):
    atualizar_usuarios()
    atualizar_historico()
    mostrar_status(mensagem)


def pedir_senha_duas_vezes(titulo):
    """Pede uma senha e a confirmação. Retorna a senha ou None (cancelou/diferentes)."""
    senha = simpledialog.askstring(titulo, f"Nova senha (mínimo {SENHA_MINIMA} caracteres):",
                                   show="•", parent=T.janela)
    if senha is None:
        return None
    confirma = simpledialog.askstring(titulo, "Confirme a nova senha:", show="•",
                                      parent=T.janela)
    if confirma is None:
        return None
    if senha != confirma:
        messagebox.showwarning(titulo, "As senhas digitadas não são iguais.")
        return None
    return senha


# ======================================================================
# FLUXO: CADASTRAR, RENOMEAR, REDEFINIR SENHA, EXCLUIR, TROCAR A PRÓPRIA SENHA
# ======================================================================
def cadastrar():
    usuario = T.var_novo_usuario.get().strip()
    if T.var_nova_senha.get() != T.var_confirma_senha.get():
        messagebox.showwarning("Senhas diferentes", "As senhas digitadas não são iguais.")
        return
    ok, mensagem = cadastrar_usuario(usuario, T.var_nova_senha.get(), S.usuario)
    if not ok:
        messagebox.showerror("Não foi possível cadastrar o usuário", mensagem)
        return
    for variavel in (T.var_novo_usuario, T.var_nova_senha, T.var_confirma_senha):
        variavel.set("")
    messagebox.showinfo("Usuário cadastrado", f"O usuário \"{usuario}\" foi cadastrado e "
                                              "já pode entrar no sistema.")
    depois_de_alterar(f"Usuário {usuario} cadastrado.")


def renomear():
    usuario = usuario_selecionado("renomear")
    if usuario is None:
        return
    novo = simpledialog.askstring("Renomear usuário", f"Novo nome para \"{usuario}\":",
                                  initialvalue=usuario, parent=T.janela)
    if novo is None or novo.strip() == usuario:
        return
    ok, mensagem = renomear_usuario(usuario, novo.strip(), S.usuario)
    if not ok:
        messagebox.showerror("Não foi possível renomear", mensagem)
        return
    if usuario == S.usuario:                # renomeou a si mesmo
        S.usuario = novo.strip()
        T.rotulo_usuario.configure(text=f"👤  {S.usuario}")
    depois_de_alterar(f"Usuário {usuario} renomeado para {novo.strip()}.")


def redefinir():
    usuario = usuario_selecionado("redefinir a senha")
    if usuario is None:
        return
    if usuario == S.usuario:
        trocar_minha_senha()
        return
    senha = pedir_senha_duas_vezes(f"Redefinir a senha de {usuario}")
    if senha is None:
        return
    ok, mensagem = redefinir_senha(usuario, senha, S.usuario)
    if not ok:
        messagebox.showerror("Não foi possível redefinir a senha", mensagem)
        return
    messagebox.showinfo("Senha redefinida",
                        f"Senha provisória definida para \"{usuario}\".\n"
                        "No próximo login ele(a) será obrigado(a) a trocá-la.")
    depois_de_alterar(f"Senha de {usuario} redefinida.")


def excluir():
    usuario = usuario_selecionado("excluir")
    if usuario is None:
        return
    if not messagebox.askyesno("Confirmar exclusão",
                               f"Excluir o usuário \"{usuario}\"?\n"
                               "Ele não poderá mais entrar no sistema."):
        return
    ok, mensagem = excluir_usuario(usuario, S.usuario)
    if not ok:
        messagebox.showerror("Não foi possível excluir", mensagem)
        return
    depois_de_alterar(f"Usuário {usuario} excluído.")


def trocar_minha_senha():
    atual = simpledialog.askstring("Trocar minha senha", f"Senha atual de {S.usuario}:",
                                   show="•", parent=T.janela)
    if atual is None:
        return
    senha = pedir_senha_duas_vezes("Trocar minha senha")
    if senha is None:
        return
    ok, mensagem = alterar_senha(S.usuario, atual, senha)
    if not ok:
        messagebox.showerror("Não foi possível trocar a senha", mensagem)
        return
    messagebox.showinfo("Senha alterada", "Sua senha foi alterada com sucesso!")
    depois_de_alterar("Senha alterada.")
