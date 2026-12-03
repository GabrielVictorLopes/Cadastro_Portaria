"""Máscara de dados pessoais (CPF e telefone) para listas, painel e exportação."""


def _mascarar_digitos(texto, visiveis):
    """Troca por '*' os números cujas posições não estão em 'visiveis' (mantém a pontuação)."""
    total = sum(1 for c in texto if c.isdigit())
    posicao, saida = 0, []
    for c in texto:
        if c.isdigit():
            saida.append(c if visiveis(posicao, total) else "*")
            posicao += 1
        else:
            saida.append(c)
    return "".join(saida)


def mascarar_cpf(cpf):
    """'529.982.247-25' -> '***.982.247-**'."""
    return _mascarar_digitos(cpf, lambda i, total: total == 11 and 3 <= i <= 8)


def mascarar_telefone(telefone):
    """'(31) 98765-4321' -> '(31) *****-4321' (ficam o DDD e os 4 últimos)."""
    return _mascarar_digitos(telefone, lambda i, total: total >= 10 and (i < 2 or i >= total - 4))


def descrever_alteracao(chave, rotulo, antes, depois, limite=40):
    """'Empresa: "Loja A" → "Loja B"', com CPF e telefone mascarados."""
    def mostrar(valor):
        if chave == "cpf":
            valor = mascarar_cpf(valor)
        elif chave == "telefone":
            valor = mascarar_telefone(valor)
        if len(valor) > limite:
            valor = valor[:limite - 1] + "…"
        return f"\"{valor}\"" if valor else "vazio"
    return f"{rotulo}: {mostrar(antes)} → {mostrar(depois)}"
