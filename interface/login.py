"""Tela de login, mostrada antes da janela principal (autenticação em SQLite3)."""

import os
import tkinter as tk
from tkinter import messagebox, ttk

from nucleo.constantes import FONTE, PALETAS
from nucleo.estado import config
from nucleo.autenticacao import (
    SENHA_MINIMA, alterar_senha, criar_usuario, verificar_login)
from interface.arredondado import aplicar_estilo_arredondado, nome_botao

PASTA_IMAGENS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "imagens")
ARQ_LOGO = os.path.join(PASTA_IMAGENS, "logo.png")
ARQ_LOGO_GRANDE = os.path.join(PASTA_IMAGENS, "logo_grande.png")


def entrada(pai, variavel, var, oculto=False, tamanho=11):
    """Campo de texto arredondado ('var' = 'Card' ou 'Fundo': a cor por trás dele)."""
    return ttk.Entry(pai, textvariable=variavel, show="•" if oculto else "",
                     font=(FONTE, tamanho), style=f"Campo{var}.TEntry")


def botao(pai, texto, comando, estilo, var, largura):
    """Botão arredondado (estilo = verde, azul, cinza...)."""
    return ttk.Button(pai, text=texto, command=comando, width=largura, cursor="hand2",
                      style=nome_botao(estilo, var))


def pedir_nova_senha(pai, usuario, senha_atual):
    """
    Pede uma nova senha (obrigatório no primeiro login com o usuário padrão
    ou com uma senha provisória). A nova senha precisa ser diferente da atual:
    senão a senha padrão (ou a provisória) continuaria valendo.
    Bloqueia até o usuário trocar a senha ou fechar a janela.
    Retorna True se a senha foi trocada com sucesso.
    """
    paleta = PALETAS[config["tema"]]
    resultado = {"ok": False}

    topo = tk.Toplevel(pai)
    topo.title("Troca de senha obrigatória")
    topo.configure(bg=paleta["fundo"])
    topo.resizable(False, False)
    topo.transient(pai)
    largura, altura = 360, 320
    pai.update_idletasks()
    x = pai.winfo_x() + (pai.winfo_width() - largura) // 2
    y = pai.winfo_y() + (pai.winfo_height() - altura) // 2
    topo.geometry(f"{largura}x{altura}+{max(x, 0)}+{max(y, 0)}")

    # Vale para o 1º acesso (senha padrão) e para a senha provisória (redefinida)
    tk.Label(topo, text="Defina uma nova senha", font=(FONTE, 14, "bold"),
            bg=paleta["fundo"], fg=paleta["texto"]).pack(pady=(22, 4))
    tk.Label(topo, text="A senha atual é provisória. Por segurança,\n"
                        "defina uma nova senha para continuar.",
            font=(FONTE, 9), bg=paleta["fundo"], fg=paleta["suave"],
            justify="center").pack(pady=(0, 18))

    var_nova = tk.StringVar()
    var_confirma = tk.StringVar()

    tk.Label(topo, text=f"Nova senha (mínimo {SENHA_MINIMA} caracteres)", font=(FONTE, 9),
            bg=paleta["fundo"], fg=paleta["suave"]).pack(anchor="w", padx=30)
    campo_nova = entrada(topo, var_nova, "Fundo", oculto=True)
    campo_nova.pack(fill="x", padx=30, ipady=3, pady=(2, 10))

    tk.Label(topo, text="Confirme a nova senha", font=(FONTE, 9), bg=paleta["fundo"],
            fg=paleta["suave"]).pack(anchor="w", padx=30)
    campo_confirma = entrada(topo, var_confirma, "Fundo", oculto=True)
    campo_confirma.pack(fill="x", padx=30, ipady=3, pady=(2, 18))

    def confirmar(evento=None):
        nova = var_nova.get()
        if len(nova) < SENHA_MINIMA:
            messagebox.showwarning(
                "Senha muito curta",
                f"A nova senha deve ter pelo menos {SENHA_MINIMA} caracteres.",
                parent=topo)
            return
        if nova != var_confirma.get():
            messagebox.showwarning("Senhas diferentes",
                                   "As senhas digitadas não são iguais.", parent=topo)
            return
        # alterar_senha confere a senha atual, recusa repetir a mesma senha e audita
        ok, mensagem = alterar_senha(usuario, senha_atual, nova)
        if not ok:
            messagebox.showerror("Não foi possível trocar a senha", mensagem, parent=topo)
            return
        resultado["ok"] = True
        topo.destroy()

    botao(topo, "Confirmar", confirmar, "verde", "Fundo", 14).pack()

    topo.bind("<Return>", confirmar)
    topo.protocol("WM_DELETE_WINDOW", topo.destroy)
    topo.wait_visibility()
    topo.grab_set()
    campo_nova.focus_set()
    pai.wait_window(topo)
    return resultado["ok"]


def criar_campo(pai, paleta, fundo, texto, variavel, oculto=False):
    """Rótulo + campo de texto no estilo da tela de login. Retorna o campo."""
    tk.Label(pai, text=texto, font=(FONTE, 9), bg=fundo,
            fg=paleta["suave"]).pack(anchor="w", padx=30)
    campo = entrada(pai, variavel, "Fundo" if fundo == paleta["fundo"] else "Card", oculto)
    campo.pack(fill="x", padx=30, ipady=2, pady=(2, 8))
    return campo


def pedir_novo_usuario(pai):
    """
    Janela para criar um novo usuário a partir da tela de login.
    A criação precisa da autorização (usuário e senha) de alguém já cadastrado.
    Retorna o nome do usuário criado, ou None se a janela foi fechada.
    """
    paleta = PALETAS[config["tema"]]
    resultado = {"usuario": None}

    topo = tk.Toplevel(pai)
    topo.title("Criar novo usuário")
    topo.configure(bg=paleta["fundo"])
    topo.resizable(False, False)
    topo.transient(pai)
    largura, altura = 380, 560
    pai.update_idletasks()
    x = pai.winfo_x() + (pai.winfo_width() - largura) // 2
    y = pai.winfo_y() + (pai.winfo_height() - altura) // 2
    topo.geometry(f"{largura}x{altura}+{max(x, 0)}+{max(y, 0)}")

    tk.Label(topo, text="Novo usuário", font=(FONTE, 14, "bold"), bg=paleta["fundo"],
            fg=paleta["texto"]).pack(pady=(18, 10))

    var_usuario = tk.StringVar()
    var_senha = tk.StringVar()
    var_confirma = tk.StringVar()
    var_autorizador = tk.StringVar()
    var_senha_autorizador = tk.StringVar()

    campo_usuario = criar_campo(topo, paleta, paleta["fundo"],
                                "Nome de usuário (3 a 30 letras, números, . - _)",
                                var_usuario)
    criar_campo(topo, paleta, paleta["fundo"],
                f"Senha (mínimo {SENHA_MINIMA} caracteres)", var_senha, oculto=True)
    criar_campo(topo, paleta, paleta["fundo"], "Confirme a senha", var_confirma,
                oculto=True)

    tk.Frame(topo, bg=paleta["borda"], height=1).pack(fill="x", padx=30, pady=(6, 8))
    tk.Label(topo, text="Autorização de um usuário já cadastrado",
            font=(FONTE, 10, "bold"), bg=paleta["fundo"],
            fg=paleta["texto"]).pack(anchor="w", padx=30, pady=(0, 6))
    criar_campo(topo, paleta, paleta["fundo"], "Usuário", var_autorizador)
    criar_campo(topo, paleta, paleta["fundo"], "Senha", var_senha_autorizador,
                oculto=True)

    def confirmar(evento=None):
        usuario = var_usuario.get().strip()
        if var_senha.get() != var_confirma.get():
            messagebox.showwarning("Senhas diferentes",
                                   "As senhas digitadas não são iguais.", parent=topo)
            return
        if var_autorizador.get().strip() == "" or var_senha_autorizador.get() == "":
            messagebox.showwarning(
                "Autorização obrigatória",
                "Informe o usuário e a senha de alguém já cadastrado\n"
                "para autorizar a criação.", parent=topo)
            return
        ok, mensagem = criar_usuario(usuario, var_senha.get(),
                                     var_autorizador.get().strip(),
                                     var_senha_autorizador.get())
        if not ok:
            messagebox.showerror("Não foi possível criar o usuário", mensagem,
                                 parent=topo)
            var_senha_autorizador.set("")
            return
        messagebox.showinfo("Usuário criado",
                            f"O usuário \"{usuario}\" foi criado.\n"
                            "Agora é só entrar com ele.", parent=topo)
        resultado["usuario"] = usuario
        topo.destroy()

    barra = tk.Frame(topo, bg=paleta["fundo"])
    barra.pack(pady=(8, 0))
    botao(barra, "Criar usuário", confirmar, "verde", "Fundo", 13).pack(side="left", padx=4)
    botao(barra, "Cancelar", topo.destroy, "cinza", "Fundo", 9).pack(side="left", padx=4)

    topo.bind("<Return>", confirmar)
    topo.bind("<Escape>", lambda evento: topo.destroy())
    topo.protocol("WM_DELETE_WINDOW", topo.destroy)
    topo.wait_visibility()
    topo.grab_set()
    campo_usuario.focus_set()
    pai.wait_window(topo)
    return resultado["usuario"]


def pedir_troca_senha(pai, usuario_inicial=""):
    """
    Janela para o próprio usuário trocar a senha (precisa da senha atual).
    Retorna o nome do usuário se a senha foi trocada, ou None.
    """
    paleta = PALETAS[config["tema"]]
    resultado = {"usuario": None}

    topo = tk.Toplevel(pai)
    topo.title("Trocar senha")
    topo.configure(bg=paleta["fundo"])
    topo.resizable(False, False)
    topo.transient(pai)
    largura, altura = 380, 430
    pai.update_idletasks()
    x = pai.winfo_x() + (pai.winfo_width() - largura) // 2
    y = pai.winfo_y() + (pai.winfo_height() - altura) // 2
    topo.geometry(f"{largura}x{altura}+{max(x, 0)}+{max(y, 0)}")

    tk.Label(topo, text="Trocar senha", font=(FONTE, 14, "bold"), bg=paleta["fundo"],
            fg=paleta["texto"]).pack(pady=(18, 10))
    var_usuario = tk.StringVar(value=usuario_inicial)
    var_atual = tk.StringVar()
    var_nova = tk.StringVar()
    var_confirma = tk.StringVar()
    campo_usuario = criar_campo(topo, paleta, paleta["fundo"], "Usuário", var_usuario)
    campo_atual = criar_campo(topo, paleta, paleta["fundo"], "Senha atual", var_atual,
                              oculto=True)
    criar_campo(topo, paleta, paleta["fundo"], f"Nova senha (mínimo {SENHA_MINIMA} caracteres)",
                var_nova, oculto=True)
    criar_campo(topo, paleta, paleta["fundo"], "Confirme a nova senha", var_confirma,
                oculto=True)

    def confirmar(evento=None):
        usuario = var_usuario.get().strip()
        if usuario == "" or var_atual.get() == "":
            messagebox.showwarning("Campos obrigatórios",
                                   "Informe o usuário e a senha atual.", parent=topo)
            return
        if var_nova.get() != var_confirma.get():
            messagebox.showwarning("Senhas diferentes",
                                   "As senhas novas digitadas não são iguais.", parent=topo)
            return
        ok, mensagem = alterar_senha(usuario, var_atual.get(), var_nova.get())
        if not ok:
            messagebox.showerror("Não foi possível trocar a senha", mensagem, parent=topo)
            return
        messagebox.showinfo("Senha alterada", "Senha alterada com sucesso!\n"
                                              "Use a nova senha para entrar.", parent=topo)
        resultado["usuario"] = usuario
        topo.destroy()

    barra = tk.Frame(topo, bg=paleta["fundo"])
    barra.pack(pady=(8, 0))
    botao(barra, "Trocar senha", confirmar, "verde", "Fundo", 13).pack(side="left", padx=4)
    botao(barra, "Cancelar", topo.destroy, "cinza", "Fundo", 9).pack(side="left", padx=4)

    topo.bind("<Return>", confirmar)
    topo.bind("<Escape>", lambda evento: topo.destroy())
    topo.protocol("WM_DELETE_WINDOW", topo.destroy)
    topo.wait_visibility()
    topo.grab_set()
    (campo_atual if usuario_inicial else campo_usuario).focus_set()
    pai.wait_window(topo)
    return resultado["usuario"]


def carregar_imagem(janela, arquivo):
    """Carrega um PNG (tk.PhotoImage). Retorna None se o arquivo não puder ser lido."""
    try:
        return tk.PhotoImage(master=janela, file=arquivo)
    except tk.TclError:
        return None


def mostrar_login():
    """
    Mostra a tela de login e bloqueia até o usuário entrar ou fechar a janela.
    Retorna o nome do usuário que entrou, ou None se a janela foi fechada.
    """
    paleta = PALETAS[config["tema"]]
    resultado = {"usuario": None}

    janela = tk.Tk()
    janela.title("Sistema de Portaria - Login")
    janela.configure(bg=paleta["card"])
    janela.resizable(False, False)
    largura, altura = 760, 470
    x = (janela.winfo_screenwidth() - largura) // 2
    y = (janela.winfo_screenheight() - altura) // 2
    janela.geometry(f"{largura}x{altura}+{x}+{y}")
    ttk.Style(janela).theme_use("clam")
    aplicar_estilo_arredondado(janela, paleta)      # botões e campos arredondados

    # --- Painel da esquerda: logo e identificação do sistema ---
    lateral = tk.Frame(janela, bg=paleta["cabecalho"], width=300)
    lateral.pack(side="left", fill="y")
    lateral.pack_propagate(False)
    tk.Frame(lateral, bg=paleta["azul"], height=5).pack(fill="x", side="top")
    logo = carregar_imagem(janela, ARQ_LOGO_GRANDE)
    if logo is not None:
        rotulo_logo = tk.Label(lateral, image=logo, bg=paleta["cabecalho"])
        rotulo_logo.image = logo        # mantém a referência (senão a imagem some)
    else:                               # sem o arquivo: cadeado em texto no lugar
        rotulo_logo = tk.Label(lateral, text="🔒", font=(FONTE, 48), bg=paleta["cabecalho"],
                               fg=paleta["azul"])
    rotulo_logo.pack(pady=(70, 18))
    tk.Label(lateral, text="Sistema de Portaria", font=(FONTE, 18, "bold"),
            bg=paleta["cabecalho"], fg="#FFFFFF").pack()
    tk.Label(lateral, text="Acesso restrito", font=(FONTE, 10), bg=paleta["cabecalho"],
            fg=paleta["cabecalho_texto"]).pack(pady=(2, 0))
    tk.Label(lateral, text="Controle de entrada e saída de pessoas,\nveículos, "
                           "encomendas e chaves", font=(FONTE, 9), justify="center",
            bg=paleta["cabecalho"], fg=paleta["cabecalho_texto"]).pack(side="bottom",
                                                                     pady=(0, 24))

    # --- Painel da direita: formulário de acesso ---
    area = tk.Frame(janela, bg=paleta["card"])
    area.pack(side="left", fill="both", expand=True, padx=44)
    tk.Label(area, text="Entrar no sistema", font=(FONTE, 17, "bold"), bg=paleta["card"],
            fg=paleta["texto"]).pack(anchor="w", pady=(42, 0))
    tk.Label(area, text="Informe seu usuário e senha para continuar.", font=(FONTE, 9),
            bg=paleta["card"], fg=paleta["suave"]).pack(anchor="w", pady=(2, 18))

    var_usuario = tk.StringVar()
    var_senha = tk.StringVar()
    var_mostrar = tk.BooleanVar(value=False)

    def campo(texto, variavel, oculto=False):
        tk.Label(area, text=texto, font=(FONTE, 9, "bold"), bg=paleta["card"],
                fg=paleta["suave"]).pack(anchor="w")
        caixa = entrada(area, variavel, "Card", oculto, tamanho=12)
        caixa.pack(fill="x", ipady=4, pady=(3, 10))
        return caixa

    campo_usuario = campo("👤  Usuário", var_usuario)
    campo_senha = campo("🔑  Senha", var_senha, oculto=True)

    def alternar_mostrar():
        campo_senha.configure(show="" if var_mostrar.get() else "•")

    tk.Checkbutton(area, text="Mostrar senha", variable=var_mostrar,
                  command=alternar_mostrar, font=(FONTE, 9), bg=paleta["card"],
                  fg=paleta["suave"], activebackground=paleta["card"],
                  activeforeground=paleta["texto"], selectcolor=paleta["campo"],
                  highlightthickness=0, bd=0, cursor="hand2").pack(anchor="w", pady=(0, 14))

    def limpar():
        var_usuario.set("")
        var_senha.set("")
        campo_usuario.focus_set()

    def entrar(evento=None):
        usuario = var_usuario.get().strip()
        senha = var_senha.get()
        if usuario == "" or senha == "":
            messagebox.showwarning("Campos obrigatórios", "Informe usuário e senha.",
                                   parent=janela)
            return
        ok, erro, deve_trocar_senha = verificar_login(usuario, senha)
        if erro:
            messagebox.showerror(
                "Erro ao acessar o banco de usuários",
                "Não foi possível verificar o login.\n\n"
                f"Detalhe: {erro}", parent=janela)
            return
        if not ok:
            messagebox.showerror("Acesso negado", "Usuário ou senha inválidos.",
                                 parent=janela)
            campo_senha.delete(0, tk.END)
            campo_senha.focus_set()
            return
        if deve_trocar_senha and not pedir_nova_senha(janela, usuario, senha):
            return          # cancelou a troca: continua na tela de login
        resultado["usuario"] = usuario
        janela.destroy()

    def abrir_criacao_usuario():
        novo = pedir_novo_usuario(janela)
        if novo:
            var_usuario.set(novo)
            var_senha.set("")
            campo_senha.focus_set()

    def abrir_troca_senha():
        usuario = pedir_troca_senha(janela, var_usuario.get().strip())
        if usuario:
            var_usuario.set(usuario)
            var_senha.set("")
            campo_senha.focus_set()

    barra = tk.Frame(area, bg=paleta["card"])
    barra.pack(fill="x")
    botao(barra, "Entrar", entrar, "verde", "Card", 14).pack(side="left")
    botao(barra, "Limpar", limpar, "cinza", "Card", 10).pack(side="left", padx=8)

    tk.Frame(area, bg=paleta["borda"], height=1).pack(fill="x", pady=(20, 10))
    tk.Label(area, text="Usuários do sistema", font=(FONTE, 9, "bold"), bg=paleta["card"],
            fg=paleta["suave"]).pack(anchor="w", pady=(0, 6))
    contas = tk.Frame(area, bg=paleta["card"])
    contas.pack(fill="x")
    botao(contas, "＋ Criar novo usuário", abrir_criacao_usuario, "azul", "Card", 19)\
        .pack(side="left")
    botao(contas, "Trocar senha", abrir_troca_senha, "cinza", "Card", 13)\
        .pack(side="left", padx=8)

    janela.bind("<Return>", entrar)
    campo_usuario.focus_set()
    janela.mainloop()
    return resultado["usuario"]
