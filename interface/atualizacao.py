"""Atualização da tabela, dos indicadores, dos detalhes e do histórico."""

from datetime import datetime
import tkinter as tk

from nucleo.constantes import COLUNAS_TABELA
from nucleo.estado import S, T, config, registros
from nucleo.utilitarios import (
    buscar_registro, converter_data_simples, converter_hora, formatar_id, formatar_placa)
from nucleo.calculos import (
    calcular_permanencia, calcular_situacao, excedeu_limite, texto_situacao)
from nucleo.persistencia import filtrar_historico, ler_historico, registrar_historico
from nucleo.privacidade import mascarar_cpf, mascarar_telefone
from nucleo.consultas import calcular_indicadores, chave_ordenacao, filtrar_registros
from interface.base import escrever_texto, habilitar, mostrar_status, preencher_tabela
from interface.dashboard import texto_detalhe_dentro


def criterios_atuais():
    """Lê os filtros da tela."""
    return {"texto": T.var_pesquisa.get(), "tipo": T.var_filtro_tipo.get(),
            "situacao": T.var_filtro_situacao.get(),
            "periodo": T.var_filtro_periodo.get(),
            "data_ini": converter_data_simples(T.var_data_ini.get()),
            "data_fim": converter_data_simples(T.var_data_fim.get()),
            "motivo": T.var_filtro_motivo.get(), "empresa": T.var_empresa.get(),
            "hora_ini": converter_hora(T.var_hora_ini.get()),
            "hora_fim": converter_hora(T.var_hora_fim.get()),
            "veiculo": T.var_filtro_veiculo.get()}


# ======================================================================
# ATUALIZAÇÃO DA TABELA, INDICADORES E DETALHES
# ======================================================================
def valores_linha(r, agora_dt):
    """Valores de um registro, na ordem das colunas da tabela."""
    return (formatar_id(r["id"]), r["nome"], mascarar_cpf(r["cpf"]), r["tipo"], r["entrada"],
            r["saida"], calcular_permanencia(r, agora_dt), texto_situacao(r, agora_dt),
            r["motivo"], formatar_placa(r["placa"]))


def tag_linha(r, agora_dt):
    """Cor da linha: alerta (tempo excedido), dentro ou saiu."""
    if excedeu_limite(r, agora_dt):
        return "alerta"
    return "dentro" if r["saida"] == "" else "saiu"


def atualizar_tabela():
    """Redesenha a tabela (filtrada e ordenada) e atualiza tudo que depende dela."""
    selecionados = T.tabela.selection()
    for item in T.tabela.get_children():
        T.tabela.delete(item)

    agora_dt = datetime.now()
    S.dia_tabela = agora_dt.date()
    visiveis = filtrar_registros(registros, criterios_atuais(), S.dia_tabela)
    visiveis.sort(key=lambda r: chave_ordenacao(r, S.coluna_ordenada, agora_dt),
                  reverse=S.ordem_decrescente)
    for r in visiveis:
        T.tabela.insert("", tk.END, iid=str(r["id"]), values=valores_linha(r, agora_dt),
                        tags=(tag_linha(r, agora_dt),))

    # Mantém selecionados os registros que continuam visíveis
    for item in selecionados:
        if T.tabela.exists(item):
            T.tabela.selection_add(item)

    atualizar_mensagem_vazia(len(visiveis))
    atualizar_indicadores()
    atualizar_contagem(len(visiveis))
    atualizar_detalhes()


def atualizar_tempos():
    """A cada minuto: atualiza permanência e alertas SEM redesenhar a tabela inteira."""
    agora_dt = datetime.now()
    if S.dia_tabela != agora_dt.date():   # virou o dia: "Hoje"/"Ontem" mudaram
        atualizar_tabela()
        return
    if T.var_filtro_situacao.get() in ("No prazo", "Excedido"):
        # Com o tempo, quem estava "No prazo" passa a "Excedido": refiltra
        atualizar_tabela()
        return
    for item in T.tabela.get_children():
        r = buscar_registro(int(item))
        if r is None:
            continue
        T.tabela.set(item, "Permanencia", calcular_permanencia(r, agora_dt))
        T.tabela.set(item, "Situacao", texto_situacao(r, agora_dt))
        T.tabela.item(item, tags=(tag_linha(r, agora_dt),))
    atualizar_indicadores()
    atualizar_contagem(len(T.tabela.get_children()))
    atualizar_detalhes()


def atualizar_mensagem_vazia(quantidade_visivel):
    """Mensagem amigável quando a tabela não tem linhas."""
    if quantidade_visivel > 0:
        T.rotulo_vazio.place_forget()
        return
    if registros:
        texto = ("Nenhum registro corresponde à pesquisa ou aos filtros.\n"
                 "Use \"Limpar filtros\" para ver todos os registros.")
    else:
        texto = "Nenhum registro cadastrado ainda.\nClique em \"+ Registrar entrada\" para começar."
    T.rotulo_vazio.configure(text=texto)
    T.rotulo_vazio.place(relx=0.5, rely=0.5, anchor="center")


def atualizar_indicadores():
    """Recalcula os indicadores a partir dos registros."""
    indicadores = calcular_indicadores(registros)
    for chave, variavel in T.var_ind.items():
        variavel.set(str(indicadores[chave]))
    T.var_detalhe_dentro.set(texto_detalhe_dentro(indicadores))


def atualizar_contagem(quantidade_visivel):
    """Texto da barra de status: 'Exibindo X de Y' e quantidade de alertas."""
    agora_dt = datetime.now()
    alertas = sum(1 for r in registros if excedeu_limite(r, agora_dt))
    texto = f"Exibindo {quantidade_visivel} de {len(registros)} registros"
    if alertas:
        texto += f"   •   ⚠ {alertas} acima do tempo máximo ({config['tempo_max_horas']}h)"
    T.rotulo_contagem.configure(text=texto)


def atualizar_detalhes():
    """Mostra no painel lateral os dados do registro selecionado."""
    selecionados = T.tabela.selection()
    atualizar_botoes(selecionados)
    # A barra de rolagem do painel só aparece quando há uma ficha para ler
    if len(selecionados) == 1:
        T.barra_detalhes.pack(side="right", fill="y", before=T.detalhes)
    else:
        T.barra_detalhes.pack_forget()
    if len(selecionados) != 1 or int(selecionados[0]) != S.id_revelado:
        S.id_revelado = None            # mudou a seleção: volta a esconder
    if len(selecionados) == 0:
        escrever_texto(T.detalhes, [("Nenhum registro selecionado.\n\n", "valor"),
                                    ("Clique em uma linha da tabela para ver os "
                                     "detalhes da pessoa.", "suave")])
        return
    if len(selecionados) > 1:
        escrever_texto(T.detalhes, [(f"{len(selecionados)} registros selecionados.\n\n",
                                     "valor"),
                                    ("Selecione apenas um para ver os detalhes.", "suave")])
        return

    r = buscar_registro(int(selecionados[0]))
    if r is None:
        return
    agora_dt = datetime.now()
    revelado = S.id_revelado == r["id"]
    pares = [("ID", formatar_id(r["id"])), ("Nome", r["nome"]), ("CPF", r["cpf"] if revelado else mascarar_cpf(r["cpf"])),
             ("Tipo de acesso", r["tipo"]), ("Entrada", r["entrada"]),
             ("Saída", r["saida"]), ("Permanência", calcular_permanencia(r, agora_dt)),
             ("Situação", calcular_situacao(r).upper()), ("Motivo", r["motivo"]),
             ("Telefone", r["telefone"] if revelado else mascarar_telefone(r["telefone"])),
             ("Empresa", r["empresa"]),
             ("Pessoa visitada", r["visitado"]), ("Placa", formatar_placa(r["placa"])),
             ("Modelo", r["modelo"]), ("Cor", r["cor"]),
             ("Observações", r["observacoes"])]
    partes = []
    if excedeu_limite(r, agora_dt):
        partes.append((f"⚠ Tempo máximo ({config['tempo_max_horas']}h) excedido\n\n",
                       "alerta"))
    for rotulo, valor in pares:
        partes.append((rotulo + ":  ", "chave"))
        partes.append(((valor or "—") + "\n", "valor"))
    escrever_texto(T.detalhes, partes)


def atualizar_botoes(selecionados):
    """Habilita as ações conforme a seleção e atualiza o botão de mostrar dados."""
    if not hasattr(T, "botoes_portaria"):
        return
    um = buscar_registro(int(selecionados[0])) if len(selecionados) == 1 else None
    habilitar(T.botoes_portaria["saida"], um is not None and um["saida"] == "")
    habilitar(T.botoes_portaria["editar"], um is not None)
    habilitar(T.botoes_portaria["excluir"], len(selecionados) > 0)
    habilitar(T.botoes_portaria["revelar"], um is not None)
    revelado = um is not None and S.id_revelado == um["id"]
    T.botoes_portaria["revelar"].configure(
        text="Ocultar CPF e telefone" if revelado else "Mostrar CPF e telefone")


def alternar_dados_pessoais():
    """Mostra ou esconde o CPF e o telefone completos (mostrar é auditado como Read)."""
    selecionados = T.tabela.selection()
    if len(selecionados) != 1:
        return
    numero_id = int(selecionados[0])
    if S.id_revelado == numero_id:
        S.id_revelado = None
    else:
        registro = buscar_registro(numero_id)
        if registro is None:
            return
        S.id_revelado = numero_id
        registrar_historico("Consulta", numero_id, registro["nome"],
                            "CPF e telefone completos exibidos")
        atualizar_historico()
    atualizar_detalhes()


def selecionar_registro(numero_id):
    """Seleciona e mostra um registro na tabela (se ele estiver visível)."""
    item = str(numero_id)
    if T.tabela.exists(item):
        T.tabela.selection_set(item)
        T.tabela.see(item)


def ordenar_por(coluna):
    """Clique no cabeçalho: ordena; clicar de novo inverte a ordem."""
    if coluna == S.coluna_ordenada:
        S.ordem_decrescente = not S.ordem_decrescente
    else:
        S.coluna_ordenada = coluna
        S.ordem_decrescente = False
    atualizar_cabecalhos()
    atualizar_tabela()


def atualizar_cabecalhos():
    """Mostra a seta ▲ (crescente) ou ▼ (decrescente) na coluna ordenada."""
    for nome, titulo, *_ in COLUNAS_TABELA:
        seta = ""
        if nome == S.coluna_ordenada:
            seta = " ▼" if S.ordem_decrescente else " ▲"
        T.tabela.heading(nome, text=titulo + seta)


def eventos_do_historico():
    """Eventos do histórico que atendem aos filtros da aba Auditoria."""
    return filtrar_historico(ler_historico(), T.var_hist_texto.get(),
                            T.var_hist_acao.get(),
                            converter_data_simples(T.var_hist_ini.get()),
                            converter_data_simples(T.var_hist_fim.get()),
                            T.var_hist_sistema.get())


def atualizar_historico():
    """Recarrega o histórico respeitando os filtros da aba."""
    if not hasattr(T, "tabela_historico"):
        return
    eventos = eventos_do_historico()
    preencher_tabela(T.tabela_historico, [(e["data"], e["usuario"], e["operacao"], e["acao"],
                                           e["id"], e["nome"], e["descricao"])
                                          for e in eventos])
    T.rotulo_hist.configure(text=f"{len(eventos)} evento(s) exibido(s)")
    if S.falha_historico:
        S.falha_historico = False
        mostrar_status("Atenção: a última operação não pôde ser gravada na auditoria "
                       "(o banco portaria.db pode estar bloqueado).", "erro")
