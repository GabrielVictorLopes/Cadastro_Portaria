"""
Módulos adicionais da portaria: encomendas, chaves, ocorrências e visitantes
autorizados (lógica, sem interface).

Os quatro funcionam da mesma forma, a partir da descrição em MODULOS
(nucleo/constantes.py): cada um é uma tabela do banco, com cadastro,
consulta, edição e exclusão auditados (CRUD). Funções que alteram dados
retornam (ok, resultado).
"""

import sqlite3
from datetime import date, datetime

from nucleo.constantes import (
    ANO_MINIMO, FORMATO_DATA, FORMATO_DATA_HORA, INICIO_FORMULA, MODULOS)
from nucleo.banco import conectar
from nucleo.persistencia import registrar_historico
from nucleo.privacidade import descrever_alteracao
from nucleo.utilitarios import (
    agora_texto, converter_data, converter_data_simples, limpar_espacos, remover_acentos)
from nucleo.validacoes import validar_cpf, validar_nome


# ======================================================================
# DESCRIÇÃO DOS MÓDULOS
# ======================================================================
def chaves_campos(modulo):
    """Chaves dos campos do módulo, na ordem do formulário."""
    return [campo[0] for campo in MODULOS[modulo]["campos"]]


def rotulo(modulo, chave):
    for campo in MODULOS[modulo]["campos"]:
        if campo[0] == chave:
            return campo[1]
    return chave


def codigo(modulo, numero_id):
    """Código mostrado na tela e na auditoria: ('encomendas', 3) -> 'ENC-003'."""
    return f"{MODULOS[modulo]['prefixo']}-{numero_id:03d}"


def situacao(modulo, item, hoje=None):
    """
    Situação calculada (nunca gravada):
    - módulos com início/fim: sem fim -> 1ª situação (ex.: 'Emprestada'),
      com fim -> 2ª (ex.: 'Devolvida');
    - visitantes autorizados: 'Válida' ou 'Vencida' pela data de validade.
    """
    descricao = MODULOS[modulo]
    aberta, encerrada = descricao["situacoes"]
    if "validade" in descricao:
        validade = converter_data_simples(item[descricao["validade"]])
        vencida = validade is not None and validade < (hoje or date.today())
        return encerrada if vencida else aberta
    return encerrada if item[descricao["fim"]] else aberta


def em_aberto(modulo, item, hoje=None):
    """True se o item ainda pede atenção (encomenda não retirada, chave emprestada...)."""
    return situacao(modulo, item, hoje) == MODULOS[modulo]["situacoes"][0]


# ======================================================================
# VALIDAÇÃO
# ======================================================================
def validar_campo(chave, nome_campo, tipo, extra, valor, agora_dt):
    """Confere um campo preenchido. Retorna (valor normalizado, None) ou (None, mensagem)."""
    if tipo == "nome":
        ok, mensagem = validar_nome(valor, f"O campo \"{nome_campo}\"")
        return (valor, None) if ok else (None, mensagem)
    if tipo == "cpf":
        ok, resultado = validar_cpf(valor)
        return (resultado, None) if ok else (None, resultado)
    if tipo == "lista":
        if valor not in extra:
            return None, f"Selecione uma opção válida em \"{nome_campo}\"."
        return valor, None
    if tipo == "data":
        data = converter_data_simples(valor)
        if data is None:
            return None, f"\"{nome_campo}\": data inválida. Use dd/mm/aaaa."
        return data.strftime(FORMATO_DATA), None
    if tipo == "data_hora":
        data = converter_data(valor)
        if data is None:
            return None, (f"\"{nome_campo}\": formato inválido.\n"
                          "Use dd/mm/aaaa hh:mm (exemplo: 06/10/2026 11:20).")
        if data > agora_dt:
            return None, f"Erro semântico:\n\"{nome_campo}\" não pode ser uma data futura."
        if data.year < ANO_MINIMO:
            return None, (f"Erro semântico:\n\"{nome_campo}\" não pode ser anterior "
                          f"ao ano {ANO_MINIMO}.")
        return data.strftime(FORMATO_DATA_HORA), None
    # texto livre
    if len(valor) > extra:
        return None, f"\"{nome_campo}\": máximo de {extra} caracteres."
    if valor.startswith(INICIO_FORMULA):
        return None, f"\"{nome_campo}\" não pode começar com =, +, - ou @."
    return valor, None


def validar_item(modulo, dados, ignorar_id=None, agora_dt=None, itens=None):
    """
    Valida e normaliza os dados do formulário de um módulo.
    Retorna (dados, None) ou (None, (campo, título, mensagem)).
    'itens' (opcional) evita reler o banco na regra de item único em aberto.
    """
    descricao = MODULOS[modulo]
    agora_dt = agora_dt or datetime.now()
    d = {chave: limpar_espacos(dados.get(chave, "")) for chave in chaves_campos(modulo)}

    for chave, nome_campo, tipo, obrigatorio, extra in descricao["campos"]:
        if d[chave] == "":
            if obrigatorio:
                return None, (chave, "Campo obrigatório",
                              f"O campo \"{nome_campo}\" é obrigatório.")
            continue
        valor, mensagem = validar_campo(chave, nome_campo, tipo, extra, d[chave], agora_dt)
        if mensagem is not None:
            titulo = "Erro semântico" if mensagem.startswith("Erro semântico") \
                else "Campo inválido"
            return None, (chave, titulo, mensagem)
        d[chave] = valor

    # O fim (retirada, devolução, resolução) não pode ser antes do início
    if "fim" in descricao and d[descricao["fim"]]:
        inicio = converter_data(d[descricao["inicio"]])
        fim = converter_data(d[descricao["fim"]])
        if fim < inicio:
            return None, (descricao["fim"], "Erro semântico",
                          f"Erro semântico:\n\"{rotulo(modulo, descricao['fim'])}\" não "
                          f"pode ser anterior a \"{rotulo(modulo, descricao['inicio'])}\".")

    # Ex.: a mesma chave não pode ser emprestada duas vezes sem ser devolvida
    unico = descricao.get("unico_em_aberto")
    if unico and not d[descricao["fim"]]:
        for item in (listar(modulo) if itens is None else itens):
            if item["id"] != ignorar_id and item[unico] == d[unico] \
                    and em_aberto(modulo, item):
                return None, (unico, "Já em aberto",
                              f"\"{d[unico]}\" já está {situacao(modulo, item).lower()} "
                              f"({codigo(modulo, item['id'])}). Use \"{descricao['acao'][0]}\" "
                              "nesse registro antes.")
    return d, None


# ======================================================================
# CRUD NO BANCO (cada operação é auditada)
# ======================================================================
def listar(modulo):
    """Todos os itens do módulo, do mais novo ao mais antigo. Erro de banco -> []."""
    colunas = ["id"] + chaves_campos(modulo)
    try:
        conexao = conectar()
        try:
            linhas = conexao.execute(
                f"SELECT {', '.join(colunas)} FROM {modulo} ORDER BY id DESC").fetchall()
        finally:
            conexao.close()
    except (sqlite3.Error, OSError):
        return []
    return [dict(zip(colunas, linha)) for linha in linhas]


def buscar_item(modulo, numero_id):
    for item in listar(modulo):
        if item["id"] == numero_id:
            return item
    return None


def auditar(modulo, acao, item, descricao):
    nome = item[MODULOS[modulo]["nome_auditoria"]]
    registrar_historico(acao, codigo(modulo, item["id"]), nome,
                        f"[{MODULOS[modulo]['singular']}] {descricao}")


def cadastrar_item(modulo, dados):
    """Grava um item novo (dados já validados). Retorna (ok, item ou erro)."""
    chaves = chaves_campos(modulo)
    try:
        conexao = conectar()
        try:
            with conexao:
                cursor = conexao.execute(
                    f"INSERT INTO {modulo} ({', '.join(chaves)}) "
                    f"VALUES ({', '.join('?' * len(chaves))})", [dados[c] for c in chaves])
            novo = dict(dados, id=cursor.lastrowid)
        finally:
            conexao.close()
    except (sqlite3.Error, OSError) as erro:
        return False, str(erro)
    auditar(modulo, "Cadastro", novo, "Registro criado")
    return True, novo


def consultar_item(modulo, numero_id):
    """Abre um item para ver/editar (o R do CRUD): só grava na auditoria."""
    item = buscar_item(modulo, numero_id)
    if item is None:
        return False, "Este registro não existe mais."
    auditar(modulo, "Consulta", item, "Registro aberto para consulta/edição")
    return True, item


def editar_item(modulo, numero_id, dados, original=None):
    """
    Atualiza um item existente (dados já validados). 'original' é o item como
    foi carregado no formulário: se ele mudou no banco depois disso (ex.: foi
    registrada a retirada), nada é gravado, para não apagar a mudança.
    """
    antigo = buscar_item(modulo, numero_id)
    if antigo is None:
        return False, "Este registro não existe mais."
    chaves = chaves_campos(modulo)
    if original is not None and any(original[c] != antigo[c] for c in chaves):
        return False, ("Este registro mudou depois que foi aberto. "
                       "Abra-o de novo para editar.")
    alterados = [descrever_alteracao(c, rotulo(modulo, c), antigo[c], dados[c])
                 for c in chaves if antigo[c] != dados[c]]
    try:
        conexao = conectar()
        try:
            with conexao:
                conexao.execute(
                    f"UPDATE {modulo} SET {', '.join(f'{c} = ?' for c in chaves)} "
                    "WHERE id = ?", [dados[c] for c in chaves] + [numero_id])
        finally:
            conexao.close()
    except (sqlite3.Error, OSError) as erro:
        return False, str(erro)
    item = dict(dados, id=numero_id)
    auditar(modulo, "Edição", item, ("Campos alterados: " + "; ".join(alterados))
            if alterados else "Nenhum campo foi alterado")
    return True, item


def excluir_item(modulo, numero_id):
    item = buscar_item(modulo, numero_id)
    if item is None:
        return False, "Este registro não existe mais."
    try:
        conexao = conectar()
        try:
            with conexao:
                conexao.execute(f"DELETE FROM {modulo} WHERE id = ?", (numero_id,))
        finally:
            conexao.close()
    except (sqlite3.Error, OSError) as erro:
        return False, str(erro)
    auditar(modulo, "Exclusão", item, "Registro excluído")
    return True, item


def registrar_acao(modulo, numero_id, valor_extra="", agora=None):
    """
    Botão de ação do módulo (retirada da encomenda, devolução da chave,
    resolução da ocorrência): grava a data/hora atual no campo de fim.
    Retorna (False, "JA_ENCERRADO") se isso já foi feito.
    """
    descricao = MODULOS[modulo]
    _, acao, campo_extra = descricao["acao"]
    item = buscar_item(modulo, numero_id)
    if item is None:
        return False, "Este registro não existe mais."
    if item[descricao["fim"]]:
        return False, "JA_ENCERRADO"
    dados = dict(item)
    dados[descricao["fim"]] = agora or agora_texto()
    if campo_extra:
        dados[campo_extra] = valor_extra
    dados, erro = validar_item(modulo, dados, ignorar_id=numero_id)
    if erro is not None:
        return False, erro[2]
    chaves = chaves_campos(modulo)
    try:
        conexao = conectar()
        try:
            with conexao:
                conexao.execute(
                    f"UPDATE {modulo} SET {', '.join(f'{c} = ?' for c in chaves)} "
                    "WHERE id = ?", [dados[c] for c in chaves] + [numero_id])
        finally:
            conexao.close()
    except (sqlite3.Error, OSError) as erro:
        return False, str(erro)
    item = dict(dados, id=numero_id)
    complemento = f" (por {valor_extra})" if campo_extra and valor_extra else ""
    auditar(modulo, acao, item, f"{acao} registrada em {dados[descricao['fim']]}{complemento}")
    return True, item


# ======================================================================
# PESQUISA E INTEGRAÇÃO COM O CADASTRO DE ENTRADAS
# ======================================================================
def filtrar_itens(modulo, itens, texto="", situacao_escolhida="Todos", hoje=None):
    """Pesquisa (sem maiúsculas/acentos) em todos os campos e filtra pela situação."""
    texto = remover_acentos(texto.strip())
    resultado = []
    for item in itens:
        if situacao_escolhida != "Todos" and situacao(modulo, item, hoje) != situacao_escolhida:
            continue
        if texto:
            campos = [codigo(modulo, item["id"])] + [item[c] for c in chaves_campos(modulo)]
            if not any(texto in remover_acentos(str(c)) for c in campos):
                continue
        resultado.append(item)
    return resultado


def buscar_autorizacao(cpf, morador, hoje=None, itens=None):
    """
    Procura uma autorização VÁLIDA para o visitante (pelo CPF) visitar o
    morador informado. Retorna o item da autorização ou None.
    """
    if not cpf or not morador:
        return None
    for item in (listar("autorizados") if itens is None else itens):
        if item["cpf"] == cpf \
                and remover_acentos(item["morador"]) == remover_acentos(morador) \
                and situacao("autorizados", item, hoje) == "Válida":
            return item
    return None
