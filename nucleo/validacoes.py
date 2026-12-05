"""Validações dos dados digitados (formato e regras semânticas)."""

from datetime import datetime

from nucleo.constantes import (
    ANO_MINIMO, CAMPOS_OBRIGATORIOS, CHAVES_TEXTO, DDDS_VALIDOS, OBRIGATORIOS_POR_TIPO, FORMATO_DATA_HORA, INICIO_FORMULA,
    MAX_COR, MAX_EMPRESA, MAX_MODELO, MAX_NOME, MAX_OBSERVACOES, MOTIVOS,
    PADRAO_NOME, PADRAO_PLACA, ROTULOS, TIPOS)
from nucleo.estado import registros
from nucleo.utilitarios import converter_data, limpar_espacos


# ======================================================================
# VALIDAÇÕES
# ======================================================================
def eh_obrigatorio(campo, tipo):
    """
    True se o campo é obrigatório para o tipo de acesso escolhido.
    Sempre obrigatórios: nome, CPF, telefone, tipo, motivo e entrada.
    Empresa: obrigatória para Entregador, Funcionário e Prestador de serviço.
    Pessoa visitada: obrigatória para Visitante e Entregador.
    """
    return campo in CAMPOS_OBRIGATORIOS or tipo in OBRIGATORIOS_POR_TIPO.get(campo, ())


def validar_nome(nome, rotulo="O nome"):
    """Retorna (True, "") se o nome for válido, ou (False, mensagem)."""
    if nome == "":
        return False, f"{rotulo} não pode ficar vazio."
    if len(nome) < 2:
        return False, f"{rotulo} é muito curto. Digite o nome completo."
    if len(nome) > MAX_NOME:
        return False, f"{rotulo} deve ter no máximo {MAX_NOME} caracteres."
    if not PADRAO_NOME.match(nome):
        return False, (f"{rotulo} não pode conter números ou símbolos.\n"
                       "Exemplos válidos: João Silva, Ana Vitória.")
    return True, ""


def validar_datas(texto_entrada, texto_saida, agora_dt=None):
    """
    Valida a entrada e a saída. Retorna (ok, campo, título, mensagem).
    A entrada é obrigatória; a saída é opcional (vazia = pessoa ainda dentro).
    """
    # --- Verificação de FORMATO (estrutura do texto digitado) ---
    if texto_entrada == "":
        return False, "entrada", "Campo obrigatório", \
            "Informe a data e hora da entrada."

    data_entrada = converter_data(texto_entrada)
    if data_entrada is None:
        return False, "entrada", "Formato inválido", (
            "Entrada em formato inválido.\n"
            "Use dd/mm/aaaa hh:mm  (exemplo: 06/10/2026 09:30)")

    data_saida = None
    if texto_saida != "":
        data_saida = converter_data(texto_saida)
        if data_saida is None:
            return False, "saida", "Formato inválido", (
                "Saída em formato inválido.\n"
                "Use dd/mm/aaaa hh:mm  (exemplo: 06/10/2026 11:20)")

    # ==================================================================
    # ANÁLISE SEMÂNTICA: o formato está correto, mas o SIGNIFICADO das
    # datas também precisa fazer sentido para uma portaria.
    # As comparações abaixo são feitas entre objetos datetime.
    # ==================================================================
    momento_atual = agora_dt or datetime.now()

    # Regra 1: a entrada não pode estar no futuro.
    if data_entrada > momento_atual:
        return False, "entrada", "Erro semântico", (
            "Erro semântico:\nA entrada não pode ser uma data/hora futura.")

    # Regra 2: a data precisa ser plausível (ex.: ano 0001 não faz sentido).
    if data_entrada.year < ANO_MINIMO:
        return False, "entrada", "Erro semântico", (
            f"Erro semântico:\nA entrada não pode ser anterior ao ano {ANO_MINIMO}.")

    if data_saida is not None:
        # Regra 3: a saída (se preenchida) não pode estar no futuro.
        if data_saida > momento_atual:
            return False, "saida", "Erro semântico", (
                "Erro semântico:\nA saída não pode ser uma data/hora futura.")

        # Regra 4: a saída não pode ser anterior à entrada.
        # Observação: entrada IGUAL à saída é permitida (permanência de
        # duração zero, por exemplo alguém que só entregou algo e saiu).
        if data_saida < data_entrada:
            return False, "saida", "Erro semântico", (
                "Erro semântico:\nA saída não pode ser anterior à entrada.")

    return True, "", "", ""


def validar_telefone(texto):
    """Retorna (True, telefone formatado) ou (False, mensagem). Vazio é aceito aqui (a
    obrigatoriedade é conferida em validar_dados)."""
    digitos = "".join(c for c in texto if c.isdigit())
    if digitos == "":
        return True, ""
    if len(digitos) not in (10, 11):
        return False, "O telefone deve ter 10 ou 11 dígitos, com DDD."
    if digitos[:2] not in DDDS_VALIDOS:
        return False, f"O DDD {digitos[:2]} não existe."
    if len(digitos) == 11 and digitos[2] != "9":
        return False, "Telefone com 11 dígitos deve começar com 9 depois do DDD."
    if len(digitos) == 10 and digitos[2] == "9":    # fixo não começa com 9
        return False, "Celular incompleto: são 11 dígitos, com DDD."
    return True, formatar_telefone(digitos)


def formatar_telefone(digitos):
    """'31987654321' -> '(31) 98765-4321'."""
    if len(digitos) <= 2:
        return digitos
    if len(digitos) <= 10:
        return f"({digitos[:2]}) {digitos[2:6]}-{digitos[6:]}".rstrip("-")
    return f"({digitos[:2]}) {digitos[2:7]}-{digitos[7:]}"


def digito_verificador_cpf(digitos, quantidade):
    """
    Calcula um dígito verificador do CPF a partir dos N primeiros dígitos,
    usando o peso decrescente oficial (peso inicial = quantidade + 1).
    """
    soma = 0
    peso = quantidade + 1
    for i in range(quantidade):
        soma += int(digitos[i]) * peso
        peso -= 1
    resto = (soma * 10) % 11
    return resto if resto < 10 else 0


def formatar_cpf(digitos):
    """'12345678901' -> '123.456.789-01'."""
    return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"


def validar_cpf(texto):
    """Retorna (True, cpf formatado) ou (False, mensagem). Vazio é aceito aqui (a
    obrigatoriedade é conferida em validar_dados)."""
    digitos = "".join(c for c in texto if c.isdigit())
    if digitos == "":
        return True, ""
    if len(digitos) != 11:
        return False, "O CPF deve ter 11 dígitos."
    if digitos == digitos[0] * 11:                 # ex.: 111.111.111-11
        return False, "CPF inválido."
    for quantidade in (9, 10):
        if int(digitos[quantidade]) != digito_verificador_cpf(digitos, quantidade):
            return False, "CPF inválido (dígito verificador não confere)."
    return True, formatar_cpf(digitos)


def situacao_digitacao(chave, texto, terminou=False):
    """
    Avalia o CPF ou o telefone enquanto é digitado. Retorna (estado, mensagem),
    com estado "vazio", "incompleto", "erro" ou "ok". Com terminou=True (o
    cursor saiu do campo), um número incompleto passa a ser erro.
    """
    digitos = "".join(c for c in texto if c.isdigit())
    if digitos == "":
        return "vazio", ""
    if chave == "cpf":
        nome, minimo, validar = "CPF", 11, validar_cpf
    else:
        nome, minimo, validar = "Telefone", 10, validar_telefone
        if len(digitos) >= 2 and digitos[:2] not in DDDS_VALIDOS:
            return "erro", f"O DDD {digitos[:2]} não existe."
    if len(digitos) < minimo:
        mensagem = f"Faltam {minimo - len(digitos)} dígito(s)"
        if terminou:
            return "erro", f"{nome} incompleto. {mensagem}"
        return "incompleto", mensagem
    ok, resultado = validar(texto)
    return ("ok", f"{nome} válido") if ok else ("erro", resultado)


def validar_dados(dados, agora_dt=None):
    """
    Valida e normaliza os dados do formulário.
    Retorna (dados_normalizados, None) se estiver tudo certo, ou
    (None, (campo, título, mensagem)) indicando QUAL campo precisa ser corrigido.
    """
    d = {chave: limpar_espacos(dados.get(chave, "")) for chave in CHAVES_TEXTO}

    # Campos obrigatórios (na ordem em que aparecem no formulário)
    for campo in ("nome", "cpf", "telefone", "tipo", "motivo", "empresa", "visitado",
                  "entrada"):
        if d[campo] == "" and eh_obrigatorio(campo, d["tipo"]):
            complemento = f" para o tipo {d['tipo']}" if campo in OBRIGATORIOS_POR_TIPO else ""
            return None, (campo, "Campo obrigatório",
                          f"O campo \"{ROTULOS[campo]}\" é obrigatório{complemento}.")

    # Nome válido
    ok, mensagem = validar_nome(d["nome"])
    if not ok:
        return None, ("nome", "Nome inválido", mensagem)

    # Semântica: o tipo precisa pertencer às categorias permitidas
    if d["tipo"] not in TIPOS:
        return None, ("tipo", "Tipo inválido",
                      "Selecione um tipo de acesso válido: " + ", ".join(TIPOS) + ".")

    # O motivo precisa ser uma das opções da lista
    if d["motivo"] not in MOTIVOS:
        return None, ("motivo", "Motivo inválido", "Selecione um motivo da lista.")

    # Datas: formato + regras semânticas
    ok, campo, titulo, mensagem = validar_datas(d["entrada"], d["saida"], agora_dt)
    if not ok:
        return None, (campo, titulo, mensagem)
    d["entrada"] = converter_data(d["entrada"]).strftime(FORMATO_DATA_HORA)
    if d["saida"] != "":
        d["saida"] = converter_data(d["saida"]).strftime(FORMATO_DATA_HORA)

    # Telefone
    ok, resultado = validar_telefone(d["telefone"])
    if not ok:
        return None, ("telefone", "Telefone inválido", resultado)
    d["telefone"] = resultado

    # CPF
    ok, resultado = validar_cpf(d["cpf"])
    if not ok:
        return None, ("cpf", "CPF inválido", resultado)
    d["cpf"] = resultado

    # Pessoa visitada: mesmas regras de um nome
    if d["visitado"] != "":
        ok, mensagem = validar_nome(d["visitado"], "O nome da pessoa visitada")
        if not ok:
            return None, ("visitado", "Pessoa visitada inválida", mensagem)

    # Placa (opcional)
    d["placa"] = d["placa"].upper().replace("-", "")
    if d["placa"] != "" and not PADRAO_PLACA.match(d["placa"]):
        return None, ("placa", "Placa inválida",
                      "Use o formato ABC1234 ou ABC1D23 (3 letras, 1 número, "
                      "1 letra ou número, 2 números).")

    # Registro de veículo: com placa, modelo e cor são obrigatórios (e vice-versa)
    if d["placa"] != "":
        for campo in ("modelo", "cor"):
            if d[campo] == "":
                return None, (campo, "Campo obrigatório",
                              f"Veículo com placa: o campo \"{ROTULOS[campo]}\" "
                              "é obrigatório.")
    elif d["modelo"] != "" or d["cor"] != "":
        return None, ("placa", "Campo obrigatório",
                      "Informe a placa do veículo (ou apague o modelo e a cor).")

    # Cor do veículo (opcional): só letras
    if d["cor"] != "" and not PADRAO_NOME.match(d["cor"]):
        return None, ("cor", "Cor inválida", "A cor deve conter apenas letras.")

    # Tamanhos máximos
    limites = {"empresa": MAX_EMPRESA, "modelo": MAX_MODELO, "cor": MAX_COR,
               "observacoes": MAX_OBSERVACOES}
    for campo, maximo in limites.items():
        if len(d[campo]) > maximo:
            return None, (campo, "Texto muito longo",
                          f"{ROTULOS[campo]}: máximo de {maximo} caracteres.")

    # Segurança: um texto que começa com '=', '+', '-' ou '@' seria executado
    # como fórmula se o registros.csv fosse aberto no Excel (injeção de CSV).
    for campo in ("empresa", "modelo", "observacoes"):
        if d[campo].startswith(INICIO_FORMULA):
            return None, (campo, "Texto não permitido",
                          f"{ROTULOS[campo]} não pode começar com =, +, - ou @.")

    return d, None


def mesma_pessoa(registro, dados):
    """Mesma pessoa: pelo CPF (quando os dois têm CPF) ou, senão, pelo nome."""
    if registro["cpf"] and dados["cpf"]:
        return registro["cpf"] == dados["cpf"]
    return registro["nome"].casefold() == dados["nome"].casefold()


def entrada_em_aberto(dados, ignorar_id=None):
    """
    Regra: ninguém pode ter uma segunda entrada sem a saída da anterior.
    Se 'dados' é de alguém que ficará DENTRO (sem saída) e a mesma pessoa já
    tem outro registro sem saída, retorna esse registro; senão, None.
    """
    if dados["saida"] != "":
        return None
    for r in registros:
        if r["id"] != ignorar_id and r["saida"] == "" and mesma_pessoa(r, dados):
            return r
    return None


def existe_duplicado(dados, ignorar_id=None):
    """
    Possível duplicidade = mesmo nome + mesmo tipo + mesma entrada.
    (Não bloqueia só pelo nome: a mesma pessoa pode entrar várias vezes.)
    """
    for r in registros:
        if r["id"] == ignorar_id:
            continue
        if (r["nome"].casefold() == dados["nome"].casefold()
                and r["tipo"] == dados["tipo"]
                and r["entrada"] == dados["entrada"]):
            return True
    return False
