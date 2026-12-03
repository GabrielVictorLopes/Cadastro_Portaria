"""
Abas dos módulos adicionais: Encomendas, Chaves, Ocorrências e Visitantes
autorizados. As quatro são montadas pela mesma função, a partir da
descrição de cada módulo (MODULOS, em nucleo/constantes.py).
"""

import tkinter as tk
from tkinter import messagebox, simpledialog
from types import SimpleNamespace

from nucleo.constantes import (
    FONTE, MASCARA_CPF, MASCARA_DATA, MASCARA_DATA_HORA, MODULOS)
from nucleo.estado import T
from nucleo.utilitarios import agora_texto
from nucleo.modulos import (
    cadastrar_item, codigo, consultar_item, editar_item, em_aberto, excluir_item,
    filtrar_itens, listar, registrar_acao, situacao, validar_item)
from interface.mascaras import aplicar_mascara
from interface.base import (
    cor, criar_botao, criar_campo_texto, criar_cartao, criar_lista, criar_quadro,
    criar_rotulo, criar_tabela_simples, habilitar, mostrar_status, reordenar)
from interface.atualizacao import atualizar_historico
from interface.dashboard import atualizar_pendencias
from nucleo.privacidade import mascarar_cpf

MASCARAS = {"data_hora": MASCARA_DATA_HORA, "data": MASCARA_DATA, "cpf": MASCARA_CPF}
LARGURAS = {"data_hora": 125, "data": 95, "cpf": 115, "nome": 170, "lista": 130}


# ======================================================================
# INTERFACE: ABA DE UM MÓDULO (formulário + lista)
# ======================================================================
def criar_aba_modulo(aba, modulo):
    descricao = MODULOS[modulo]
    m = SimpleNamespace(modulo=modulo, vars={}, campos={}, id_edicao=None, original=None,
                        itens=[], botoes={})
    if not hasattr(T, "modulos"):
        T.modulos = {}
    T.modulos[modulo] = m

    corpo = criar_quadro(aba, "fundo")
    corpo.pack(fill="both", expand=True, padx=2, pady=8)

    # --- Formulário ---
    cartao, conteudo, m.titulo = criar_cartao(corpo, "")
    cartao.pack(fill="x", pady=(0, 8))
    for coluna in range(4):
        conteudo.columnconfigure(coluna, weight=1, uniform=f"form_{modulo}")
    linha, coluna = 0, 0
    for chave, nome_campo, tipo, obrigatorio, extra in descricao["campos"]:
        largura = 2 if tipo == "texto" and extra >= 200 else 1
        if coluna + largura > 4:
            linha, coluna = linha + 2, 0
        m.vars[chave] = tk.StringVar()
        texto = nome_campo + (" *" if obrigatorio else " (opcional)")
        criar_rotulo(conteudo, texto).grid(row=linha, column=coluna, columnspan=largura,
                                          sticky="w", padx=(0, 12))
        if tipo == "lista":
            campo = criar_lista(conteudo, m.vars[chave], extra)
            campo.grid(row=linha + 1, column=coluna, columnspan=largura, sticky="ew",
                       padx=(0, 12), pady=(2, 8))
        else:
            campo = criar_campo_texto(conteudo, m.vars[chave])
            campo.grid(row=linha + 1, column=coluna, columnspan=largura, sticky="ew",
                       padx=(0, 12), pady=(2, 8), ipady=4)
            if tipo in MASCARAS:
                modelo, maximo = MASCARAS[tipo]
                m.vars[chave].trace_add("write", lambda *a, v=m.vars[chave], c=campo,
                                        md=modelo, mx=maximo: aplicar_mascara(v, c, md, mx))
        m.campos[chave] = campo
        coluna += largura

    barra = criar_quadro(conteudo)
    barra.grid(row=linha + 2, column=0, columnspan=4, sticky="ew", pady=(4, 0))
    m.botao_salvar = criar_botao(barra, "Cadastrar", lambda: salvar(modulo), "verde", 16)
    m.botao_salvar.pack(side="left")
    criar_botao(barra, "Novo / Limpar", lambda: limpar(modulo), "cinza", 14)\
        .pack(side="left", padx=8)
    criar_rotulo(barra, "* campo obrigatório", "card", "suave", (FONTE, 8))\
        .pack(side="left", padx=8)

    # --- Lista ---
    cartao, conteudo, _ = criar_cartao(corpo, descricao["titulo"]
                                       if modulo != "chaves" else "Empréstimos de chaves")
    cartao.pack(fill="both", expand=True)
    acoes = criar_quadro(conteudo)
    acoes.pack(fill="x", pady=(0, 8))
    m.var_pesquisa = tk.StringVar()
    m.var_situacao = tk.StringVar(value="Todos")
    criar_rotulo(acoes, "Pesquisar:").pack(side="left")
    criar_campo_texto(acoes, m.var_pesquisa).pack(side="left", fill="x", expand=True,
                                                   ipady=3, padx=(8, 12))
    criar_rotulo(acoes, "Situação:").pack(side="left")
    lista = criar_lista(acoes, m.var_situacao, ["Todos"] + list(descricao["situacoes"]), 19)
    lista.pack(side="left", padx=(6, 12))
    lista.bind("<<ComboboxSelected>>", lambda e: atualizar_modulo(modulo))
    m.botoes["editar"] = criar_botao(acoes, "Editar selecionado",
                                     lambda: editar(modulo), "amarelo", 17)
    m.botoes["editar"].pack(side="left")
    if descricao["acao"]:
        m.botoes["acao"] = criar_botao(acoes, descricao["acao"][0],
                                       lambda: executar_acao(modulo), "azul", 20)
        m.botoes["acao"].pack(side="left", padx=(8, 0))
    m.botoes["excluir"] = criar_botao(acoes, "Excluir selecionado",
                                      lambda: excluir(modulo), "vermelho", 17)
    m.botoes["excluir"].pack(side="left", padx=(8, 0))
    m.var_pesquisa.trace_add("write", lambda *a: atualizar_modulo(modulo))

    tipos = {c[0]: (c[1], c[2], c[4]) for c in descricao["campos"]}
    colunas = [("codigo", "Código", 75, "center")]
    for chave in descricao["colunas"]:
        nome_campo, tipo, extra = tipos[chave]
        titulo = nome_campo.split(" (")[0]
        largura = LARGURAS[tipo] if tipo in LARGURAS else (300 if extra >= 300 else 150)
        largura = max(largura, 8 * len(titulo) + 16)    # o título não fica cortado
        colunas.append((chave, titulo, largura,
                        "w" if tipo in ("nome", "texto") else "center"))
    colunas.append(("situacao", "Situação", 140, "center"))
    quadro, m.tabela = criar_tabela_simples(conteudo, colunas, 10)
    quadro.pack(fill="both", expand=True)
    m.tabela.bind("<Double-1>", lambda e: editar(modulo))
    m.tabela.bind("<<TreeviewSelect>>", lambda e: atualizar_botoes_modulo(modulo))
    m.rotulo_total = criar_rotulo(conteudo, "", "card", "suave", (FONTE, 9))
    m.rotulo_total.pack(anchor="e", pady=(4, 0))

    configurar_tags_modulo(m)
    limpar(modulo)
    atualizar_modulo(modulo)


def configurar_tags_modulo(m):
    """Itens em aberto (ex.: chave emprestada) em destaque; encerrados em cinza."""
    m.tabela.tag_configure("aberto", background=cor("dentro_bg"), foreground=cor("dentro_fg"))
    m.tabela.tag_configure("encerrado", background=cor("saiu_bg"), foreground=cor("saiu_fg"))


def configurar_tags_modulos():
    """Chamado ao trocar de tema."""
    for m in getattr(T, "modulos", {}).values():
        configurar_tags_modulo(m)
        # o título volta à cor padrão com o tema: mantém o amarelo de quem está editando
        m.titulo.configure(fg=cor("amarelo_h" if m.id_edicao is not None else "titulo"))


# ======================================================================
# ATUALIZAÇÃO DA LISTA
# ======================================================================
def atualizar_modulo(modulo):
    """Relê o banco e mostra os itens que atendem à pesquisa e à situação."""
    m = T.modulos[modulo]
    descricao = MODULOS[modulo]
    m.itens = listar(modulo)
    visiveis = filtrar_itens(modulo, m.itens, m.var_pesquisa.get(), m.var_situacao.get())
    selecionados = m.tabela.selection()
    for item_tabela in m.tabela.get_children():
        m.tabela.delete(item_tabela)
    for item in visiveis:
        texto_situacao = situacao(modulo, item)
        tag = "aberto" if texto_situacao == descricao["situacoes"][0] else "encerrado"
        if "validade" in descricao:            # autorização válida não é "pendência"
            tag = "encerrado" if texto_situacao == descricao["situacoes"][1] else ""
        m.tabela.insert("", tk.END, iid=str(item["id"]), tags=(tag,),
                        values=[codigo(modulo, item["id"])]
                        + [mascarar_cpf(item[c]) if c == "cpf" else item[c]
                           for c in descricao["colunas"]] + [texto_situacao])
    # Mantém selecionado o item que continua na lista (ex.: depois de "Registrar retirada")
    for item_tabela in selecionados:
        if m.tabela.exists(item_tabela):
            m.tabela.selection_add(item_tabela)
    reordenar(m.tabela)
    texto = f"Exibindo {len(visiveis)} de {len(m.itens)}"
    if "validade" not in descricao:
        abertos = sum(1 for item in m.itens if em_aberto(modulo, item))
        texto += f"   •   {descricao['situacoes'][0]}: {abertos}"
    m.rotulo_total.configure(text=texto)
    atualizar_botoes_modulo(modulo)
    atualizar_pendencias()


def atualizar_botoes_modulo(modulo):
    """Só habilita os botões que fazem sentido para o item selecionado."""
    m = T.modulos[modulo]
    selecao = m.tabela.selection()
    item = next((i for i in m.itens if selecao and i["id"] == int(selecao[0])), None)
    habilitar(m.botoes["editar"], item is not None)
    habilitar(m.botoes["excluir"], item is not None)
    if "acao" in m.botoes:
        habilitar(m.botoes["acao"], item is not None and em_aberto(modulo, item))


def item_selecionado(modulo, acao):
    """ID do item selecionado na lista (ou None, avisando o usuário)."""
    selecao = T.modulos[modulo].tabela.selection()
    if not selecao:
        messagebox.showwarning("Atenção", f"Selecione um registro na lista para {acao}.")
        return None
    return int(selecao[0])


# ======================================================================
# FLUXO: CADASTRO, EDIÇÃO, AÇÃO E EXCLUSÃO
# ======================================================================
def limpar(modulo):
    """Formulário vazio, em modo de cadastro (início = agora)."""
    m = T.modulos[modulo]
    descricao = MODULOS[modulo]
    m.id_edicao, m.original = None, None
    for variavel in m.vars.values():
        variavel.set("")
    if "inicio" in descricao:
        m.vars[descricao["inicio"]].set(agora_texto())
    m.titulo.configure(text=f"Novo registro: {descricao['singular'].lower()}",
                       fg=cor("titulo"))
    m.botao_salvar.configure(text="Cadastrar")


def editar(modulo):
    """Carrega no formulário o item selecionado (auditoria: Read)."""
    numero_id = item_selecionado(modulo, "editar")
    if numero_id is None:
        return
    ok, item = consultar_item(modulo, numero_id)
    if not ok:
        messagebox.showerror("Erro", item)
        atualizar_modulo(modulo)
        return
    m = T.modulos[modulo]
    for chave, variavel in m.vars.items():
        variavel.set(item[chave])
    m.id_edicao, m.original = numero_id, dict(item)
    m.titulo.configure(text=f"Editando {codigo(modulo, numero_id)}", fg=cor("amarelo_h"))
    m.botao_salvar.configure(text="Salvar alterações")
    atualizar_historico()


def salvar(modulo):
    """Valida e grava (cadastro novo ou edição)."""
    m = T.modulos[modulo]
    dados = {chave: variavel.get() for chave, variavel in m.vars.items()}
    dados, erro = validar_item(modulo, dados, ignorar_id=m.id_edicao, itens=m.itens)
    if erro is not None:
        campo, titulo, mensagem = erro
        if titulo == "Erro semântico":
            messagebox.showerror(titulo, mensagem)
        else:
            messagebox.showwarning(titulo, mensagem)
        m.campos[campo].focus_set()
        return
    if m.id_edicao is None:
        ok, resultado = cadastrar_item(modulo, dados)
    else:
        ok, resultado = editar_item(modulo, m.id_edicao, dados, m.original)
    if not ok:
        messagebox.showerror("Erro ao salvar",
                             "Não foi possível salvar no banco de dados (portaria.db).\n"
                             f"Detalhe: {resultado}")
        return
    novo = m.id_edicao is None
    limpar(modulo)
    atualizar_modulo(modulo)
    atualizar_historico()
    texto = f"{codigo(modulo, resultado['id'])} " + ("cadastrado" if novo else "atualizado")
    if novo:
        messagebox.showinfo(MODULOS[modulo]["titulo"], f"Registro {texto} com sucesso!")
    mostrar_status(f"{MODULOS[modulo]['singular']}: {texto}.")


def executar_acao(modulo):
    """Retirada da encomenda, devolução da chave ou resolução da ocorrência."""
    descricao = MODULOS[modulo]
    texto_botao, acao, campo_extra = descricao["acao"]
    numero_id = item_selecionado(modulo, texto_botao.lower())
    if numero_id is None:
        return
    item = next((i for i in T.modulos[modulo].itens if i["id"] == numero_id), None)
    if item is None:
        return
    if item[descricao["fim"]]:
        messagebox.showinfo(texto_botao, f"{codigo(modulo, numero_id)} já está "
                                         f"{situacao(modulo, item).lower()}.")
        return
    valor = ""
    if campo_extra:
        nome_campo = next(c[1] for c in descricao["campos"] if c[0] == campo_extra)
        valor = simpledialog.askstring(texto_botao, f"{nome_campo}:",
                                       initialvalue=item[descricao["nome_auditoria"]],
                                       parent=T.janela)
        if valor is None:
            return
        if valor.strip() == "":
            messagebox.showwarning(texto_botao, f"Informe \"{nome_campo}\".")
            return
    ok, resultado = registrar_acao(modulo, numero_id, valor.strip())
    if not ok:
        if resultado == "JA_ENCERRADO":       # a lista estava desatualizada
            resultado = f"{codigo(modulo, numero_id)}: {acao.lower()} já registrada."
        messagebox.showerror(texto_botao, resultado)
        atualizar_modulo(modulo)
        return
    sincronizar_formulario(modulo, resultado)
    atualizar_modulo(modulo)
    atualizar_historico()
    mostrar_status(f"{codigo(modulo, numero_id)}: {acao.lower()} registrada às "
                   f"{resultado[descricao['fim']][-5:]}.")


def sincronizar_formulario(modulo, item):
    """
    Se o item que recebeu a ação está aberto no formulário, leva para lá os
    campos que mudaram (o resto do que foi digitado é mantido).
    """
    m = T.modulos[modulo]
    if m.id_edicao != item["id"]:
        return
    for chave, variavel in m.vars.items():
        if item[chave] != m.original[chave]:
            variavel.set(item[chave])
    m.original = dict(item)


def excluir(modulo):
    numero_id = item_selecionado(modulo, "excluir")
    if numero_id is None:
        return
    if not messagebox.askyesno("Confirmar exclusão",
                               f"Excluir o registro {codigo(modulo, numero_id)}?\n"
                               "Esta ação não pode ser desfeita."):
        return
    ok, resultado = excluir_item(modulo, numero_id)
    if not ok:
        messagebox.showerror("Erro ao excluir", resultado)
        return
    if T.modulos[modulo].id_edicao == numero_id:
        limpar(modulo)
    atualizar_modulo(modulo)
    atualizar_historico()
    mostrar_status(f"Registro {codigo(modulo, numero_id)} excluído.")
