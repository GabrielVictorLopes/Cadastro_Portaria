"""
Prepara o banco de dados (dados/portaria.db) com dados de teste para a
apresentação do sistema.

    python popular_banco.py

- Cria as tabelas, se ainda não existirem.
- APAGA os registros, a auditoria, as encomendas, os empréstimos de chaves,
  as ocorrências e os visitantes autorizados atuais e coloca no lugar ~30
  dias de movimento fictício, com datas relativas a hoje: sempre há pessoas
  no local (algumas acima do tempo máximo), encomendas aguardando retirada,
  chaves emprestadas e ocorrências abertas.
- Os usuários do login são mantidos. Se não existir, cria o usuário de
  demonstração 'porteiro' (senha 'porteiro123').

Feche o sistema antes de rodar. Todos os nomes, CPFs, telefones e placas
são inventados.
"""

import os
import random
import sqlite3
import sys
from datetime import datetime, timedelta

from nucleo.constantes import (
    CHAVES_PORTARIA, FORMATO_DATA, FORMATO_DATA_HORA, FORMATO_EVENTO, MODULOS, OPERACAO_CRUD,
    TIPOS_OCORRENCIA)
from nucleo.estado import S, config, registros
from nucleo.banco import conectar
from nucleo.autenticacao import _inserir_usuario, garantir_usuario_padrao
from nucleo.calculos import calcular_permanencia
from nucleo.modulos import chaves_campos, codigo, em_aberto, listar, validar_item
from nucleo.persistencia import (
    carregar_configuracoes, gravar_registros, obter_trava, salvar_configuracoes)
from nucleo.validacoes import (
    digito_verificador_cpf, entrada_em_aberto, formatar_cpf, validar_dados)

USUARIO_DEMO, SENHA_DEMO = "porteiro", "porteiro123"

NOMES = ["Ana Paula Ribeiro", "Bruno Henrique Costa", "Carla Mendes", "Diego Alves Pereira",
         "Eduarda Lima", "Felipe Augusto Rocha", "Gabriela Nunes", "Henrique Duarte",
         "Isabela Freitas", "João Victor Martins", "Juliana Teixeira", "Lucas Ferreira",
         "Mariana Castro", "Marcos Antônio Silva", "Natália Gomes", "Otávio Barbosa",
         "Patrícia Moreira", "Rafael Cardoso", "Renata Oliveira", "Rodrigo Pires",
         "Sabrina Lopes", "Thiago Monteiro", "Vanessa Araújo", "William Santos",
         "Letícia D'Ávila", "José Carlos Fonseca", "Camila Rezende", "Gustavo Prado"]
MORADORES = ["Fernanda Azevedo", "Ricardo Moura", "Helena Vasconcelos", "Paulo Sérgio Dias",
             "Cláudia Ramos", "André Nogueira"]
FUNCIONARIOS = [("Sebastião Ferreira", "Condomínio Jardim das Flores"),
                ("Maria das Graças", "Limpa Fácil Serviços"),
                ("Antônio Carlos", "Condomínio Jardim das Flores"),
                ("Rosângela Souza", "Limpa Fácil Serviços")]
EMPRESAS_ENTREGA = ["Mercado Livre", "Correios", "iFood", "Amazon", "Shopee", "Loggi", "Rappi"]
EMPRESAS_SERVICO = ["Eletro Minas Manutenção", "Hidráulica Silva", "Vivo Fibra",
                    "Elevadores Atlas", "Jardinagem Verde Vida", "Dedetizadora Lar Seguro"]
CARROS = [("Onix", "Prata"), ("HB20", "Branco"), ("Gol", "Preto"), ("Corolla", "Cinza"),
          ("Strada", "Branco"), ("Kwid", "Vermelho"), ("Compass", "Preto"),
          ("Fiorino", "Branco"), ("Saveiro", "Prata"), ("Creta", "Azul"),
          ("Biz", "Vermelho"), ("CG Titan", "Preto")]
DDDS = ["31", "31", "31", "37", "11", "21", "34"]
OBSERVACOES = {
    "Visitante": ["", "", "Autorizado pelo morador por interfone", "Primeira visita",
                  "Aguardou na recepção", "Acompanhado de uma criança"],
    "Entregador": ["Deixou encomenda na portaria", "Entrega feita ao morador",
                   "Encomenda grande, recebida pelo porteiro"],
    "Morador": ["", "", "Esqueceu o controle do portão"],
    "Funcionário": ["", "", "Plantão no fim de semana"],
    "Prestador de serviço": ["", "Ferramentas conferidas na saída",
                             "Serviço agendado pela síndica"],
}
DURACAO_MIN = {"Visitante": (20, 180), "Entregador": (3, 15), "Morador": (30, 240),
               "Funcionário": (240, 540), "Prestador de serviço": (60, 300)}
PESOS_TIPOS = [("Visitante", 35), ("Entregador", 28), ("Morador", 10), ("Funcionário", 12),
               ("Prestador de serviço", 15)]
UNIDADES = {"Fernanda Azevedo": "Apto 101 - Bloco A", "Ricardo Moura": "Apto 204 - Bloco A",
            "Helena Vasconcelos": "Apto 302 - Bloco B", "Paulo Sérgio Dias": "Apto 403 - Bloco B",
            "Cláudia Ramos": "Apto 501 - Bloco C", "André Nogueira": "Apto 602 - Bloco C"}
LOJAS = ["Mercado Livre", "Amazon", "Shopee", "Magazine Luiza", "Natura", "Americanas"]
TRANSPORTADORAS = ["Correios", "Loggi", "Jadlog", "Total Express", ""]
OCORRENCIAS = {
    "Barulho": ("Som alto após as 22h, reclamação do vizinho de baixo",
                "Morador avisado por interfone"),
    "Dano ao patrimônio": ("Portão da garagem arranhado por veículo",
                           "Síndica informada; imagens das câmeras guardadas"),
    "Acesso negado": ("Pessoa sem autorização tentou entrar dizendo ser parente",
                      "Morador não confirmou; entrada não liberada"),
    "Vazamento": ("Vazamento de água no corredor do 3º andar",
                  "Zelador fechou o registro; manutenção acionada"),
    "Objeto perdido/achado": ("Chave de carro encontrada no hall de entrada",
                              "Guardada na portaria até o dono retirar"),
    "Veículo mal estacionado": ("Carro parado na vaga de visitantes por mais de 24h",
                                "Proprietário notificado"),
    "Outro": ("Lâmpada queimada na escada do Bloco B", "Pedido de troca registrado"),
}


def gerar_cpf():
    """CPF fictício, com dígitos verificadores corretos."""
    digitos = "".join(str(random.randint(0, 9)) for _ in range(9))
    digitos += str(digito_verificador_cpf(digitos, 9))
    digitos += str(digito_verificador_cpf(digitos, 10))
    return formatar_cpf(digitos)


def gerar_telefone():
    return f"({random.choice(DDDS)}) 9{random.randint(8000, 9999)}-{random.randint(1000, 9999)}"


def gerar_placa():
    letras = "ABCDEFGHJKLMNOPQRSTUVWXYZ"
    placa = "".join(random.choice(letras) for _ in range(3)) + str(random.randint(0, 9))
    placa += random.choice(letras) if random.random() < 0.6 else str(random.randint(0, 9))
    return placa + f"{random.randint(0, 99):02d}"


class Pessoas:
    """Cada pessoa fictícia mantém o mesmo CPF e telefone em todas as visitas."""

    def __init__(self):
        self.dados = {}

    def de(self, nome):
        if nome not in self.dados:
            self.dados[nome] = {"cpf": gerar_cpf(), "telefone": gerar_telefone(),
                                "veiculo": None}
        return self.dados[nome]


def novo_registro(pessoas, tipo, entrada, minutos, agora, com_veiculo=False):
    """Dados de uma entrada (minutos=None: a pessoa ainda está no local)."""
    d = {"tipo": tipo, "entrada": entrada.strftime(FORMATO_DATA_HORA), "saida": "",
         "empresa": "", "visitado": "", "placa": "", "modelo": "", "cor": ""}
    if minutos is not None:
        d["saida"] = min(entrada + timedelta(minutes=minutos), agora).strftime(FORMATO_DATA_HORA)
    if tipo == "Visitante":
        d["nome"] = random.choice(NOMES)
        d["visitado"] = random.choice(MORADORES)
        d["motivo"] = random.choice(["Visita", "Visita", "Visita", "Reunião", "Outro"])
    elif tipo == "Entregador":
        d["nome"] = random.choice(NOMES)
        d["empresa"] = random.choice(EMPRESAS_ENTREGA)
        d["visitado"] = random.choice(MORADORES)
        d["motivo"] = "Entrega"
    elif tipo == "Morador":
        d["nome"] = random.choice(MORADORES)
        d["motivo"] = "Moradia"
    elif tipo == "Funcionário":
        d["nome"], d["empresa"] = random.choice(FUNCIONARIOS)
        d["motivo"] = "Serviço"
    else:
        d["nome"], d["empresa"] = random.choice(NOMES), random.choice(EMPRESAS_SERVICO)
        d["motivo"] = random.choice(["Manutenção", "Serviço"])
    pessoa = pessoas.de(d["nome"])
    d["cpf"], d["telefone"] = pessoa["cpf"], pessoa["telefone"]
    # Veículo: moradores sempre; os outros às vezes (sempre o mesmo carro da pessoa)
    if com_veiculo or tipo == "Morador" or random.random() < 0.4:
        if pessoa["veiculo"] is None:
            pessoa["veiculo"] = (gerar_placa(),) + random.choice(CARROS)
        d["placa"], d["modelo"], d["cor"] = pessoa["veiculo"]
    d["observacoes"] = random.choice(OBSERVACOES[tipo])
    return d


def gerar_registros(agora):
    pessoas = Pessoas()
    lista = []
    # Últimos 30 dias: mais movimento nos dias úteis, em horário comercial
    for dias in range(30, 0, -1):
        dia = (agora - timedelta(days=dias)).replace(hour=0, minute=0)
        quantidade = random.randint(3, 6) if dia.weekday() < 5 else random.randint(1, 3)
        for _ in range(quantidade):
            tipo = random.choices([t for t, _ in PESOS_TIPOS], [p for _, p in PESOS_TIPOS])[0]
            entrada = dia + timedelta(hours=random.randint(6, 21), minutes=random.randint(0, 59))
            lista.append(novo_registro(pessoas, tipo, entrada,
                                       random.randint(*DURACAO_MIN[tipo]), agora))
    # Hoje: algumas pessoas já saíram e outras continuam dentro. As entradas
    # são relativas a AGORA (horas atrás), para sempre haver gente dentro,
    # inclusive acima do tempo máximo (alerta "Excedido"). Ninguém fica
    # dentro duas vezes (regra: segunda entrada só depois da saída).
    dentro = set()
    for horas_atras, tipo, minutos in [(9.5, "Funcionário", None), (8, "Entregador", 6),
                                       (7, "Prestador de serviço", None),
                                       (6, "Visitante", 95),
                                       (5, "Entregador", 4), (3.5, "Visitante", None),
                                       (2.5, "Entregador", 7), (1.5, "Visitante", None),
                                       (1, "Morador", 40), (0.6, "Entregador", None),
                                       (0.2, "Visitante", None)]:
        entrada = agora - timedelta(minutes=int(horas_atras * 60))
        while True:
            # quem chegou de carro e ainda está dentro: aparece em "Veículos" no painel
            novo = novo_registro(pessoas, tipo, entrada, minutos, agora,
                                 com_veiculo=minutos is None and horas_atras in (7, 1.5))
            if minutos is not None or novo["nome"] not in dentro:
                break
        if minutos is None:
            dentro.add(novo["nome"])
        lista.append(novo)
    lista.sort(key=lambda d: datetime.strptime(d["entrada"], FORMATO_DATA_HORA))
    return lista


def texto_data(momento):
    return momento.strftime(FORMATO_DATA_HORA)


def momento_aleatorio(agora, dias, hora_ini=7, hora_fim=21):
    dia = (agora - timedelta(days=dias)).replace(hour=0, minute=0)
    return dia + timedelta(hours=random.randint(hora_ini, hora_fim),
                           minutes=random.randint(0, 59))


def gerar_modulos(agora, lista):
    """Encomendas, empréstimos de chaves, ocorrências e visitantes autorizados."""
    itens = {"encomendas": [], "chaves": [], "ocorrencias": [], "autorizados": []}

    # Encomendas: as dos últimos dois dias podem estar aguardando retirada
    for _ in range(32):
        dias = random.randint(0, 30)
        recebida = min(momento_aleatorio(agora, dias, 8, 19), agora - timedelta(minutes=30))
        morador = random.choice(MORADORES)
        item = {"destinatario": morador, "unidade": UNIDADES[morador],
                "remetente": random.choice(LOJAS),
                "transportadora": random.choice(TRANSPORTADORAS),
                "recebida_em": texto_data(recebida), "retirada_em": "", "retirada_por": "",
                "observacoes": random.choice(["", "", "Caixa grande", "Envelope"])}
        retirada = recebida + timedelta(hours=random.randint(1, 30))
        if dias > 1 and retirada < agora:
            item["retirada_em"] = texto_data(retirada)
            item["retirada_por"] = morador
        itens["encomendas"].append(item)

    # Chaves: empréstimos de algumas horas; duas chaves continuam emprestadas hoje
    for dias in range(28, 0, -1):
        if random.random() < 0.6:
            retirada = momento_aleatorio(agora, dias, 8, 18)
            morador = random.choice(MORADORES)
            itens["chaves"].append({
                "chave": random.choice(CHAVES_PORTARIA[:6]), "retirada_por": morador,
                "unidade": UNIDADES[morador], "retirada_em": texto_data(retirada),
                "devolvida_em": texto_data(retirada + timedelta(minutes=random.randint(60, 300))),
                "observacoes": random.choice(["", "", "Evento de aniversário"])})
    for chave, horas in (("Salão de festas", 3), ("Casa de máquinas", 1)):
        quem = random.choice(MORADORES) if chave == "Salão de festas" else "Sebastião Ferreira"
        itens["chaves"].append({
            "chave": chave, "retirada_por": quem, "unidade": UNIDADES.get(quem, ""),
            "retirada_em": texto_data(agora - timedelta(hours=horas)), "devolvida_em": "",
            "observacoes": "Manutenção da bomba" if chave == "Casa de máquinas" else ""})

    # Ocorrências: as mais recentes ainda abertas
    for numero in range(12):
        dias = 28 - numero * 2 - random.randint(0, 1)
        momento = momento_aleatorio(agora, max(dias, 0), 7, 22)
        momento = min(momento, agora - timedelta(minutes=40))
        tipo = random.choice(TIPOS_OCORRENCIA)
        descricao, providencia = OCORRENCIAS[tipo]
        morador = random.choice(MORADORES)
        itens["ocorrencias"].append({
            "data_hora": texto_data(momento), "tipo": tipo, "unidade": UNIDADES[morador],
            "envolvidos": morador if tipo in ("Barulho", "Veículo mal estacionado") else "",
            "descricao": descricao, "providencia": providencia if numero < 9 else "",
            "resolvida_em": texto_data(momento + timedelta(minutes=30)) if numero < 9 else ""})

    # Visitantes autorizados: alguns dos visitantes que já vieram, com o morador
    # que visitaram (uma autorização vencida, para mostrar a situação "Vencida")
    visitantes = {}
    for r in lista:
        if r["tipo"] == "Visitante":
            visitantes[(r["nome"], r["visitado"])] = r["cpf"]
    escolhidos = random.sample(sorted(visitantes), min(9, len(visitantes)))
    for posicao, (nome, morador) in enumerate(escolhidos):
        if posicao == 0:
            validade = (agora - timedelta(days=5)).strftime(FORMATO_DATA)       # vencida
        elif posicao % 3 == 0:
            validade = (agora + timedelta(days=60)).strftime(FORMATO_DATA)
        else:
            validade = ""                                                       # sem prazo
        itens["autorizados"].append({
            "nome": nome, "cpf": visitantes[(nome, morador)], "morador": morador,
            "unidade": UNIDADES[morador], "valido_ate": validade,
            "observacoes": random.choice(["", "Familiar", "Diarista", "Amigo da família"])})

    for modulo, lista_itens in itens.items():
        inicio = MODULOS[modulo].get("inicio")
        if inicio:
            lista_itens.sort(key=lambda i: datetime.strptime(i[inicio], FORMATO_DATA_HORA))
    return itens


def auditoria_modulos(itens, agora):
    """Create para cada item e Update quando houve retirada/devolução/resolução."""
    eventos = []
    for modulo, lista_itens in itens.items():
        descricao = MODULOS[modulo]
        nome_campo = descricao["nome_auditoria"]
        for item in lista_itens:
            inicio = descricao.get("inicio")
            momento = (datetime.strptime(item[inicio], FORMATO_DATA_HORA) if inicio
                       else agora - timedelta(days=random.randint(5, 40)))
            quando = momento + timedelta(seconds=random.randint(20, 90))
            eventos.append((quando.strftime(FORMATO_EVENTO), "Create", "Cadastro",
                            codigo(modulo, item["id"]), item[nome_campo],
                            f"[{descricao['singular']}] Registro criado"))
            if descricao.get("fim") and item[descricao["fim"]]:
                acao = descricao["acao"][1]
                fim = datetime.strptime(item[descricao["fim"]], FORMATO_DATA_HORA)
                quando = fim + timedelta(seconds=random.randint(5, 50))
                eventos.append((quando.strftime(FORMATO_EVENTO), "Update", acao,
                                codigo(modulo, item["id"]), item[nome_campo],
                                f"[{descricao['singular']}] {acao} registrada em "
                                f"{item[descricao['fim']]}"))
    return eventos


def evento(momento, acao, registro, descricao):
    """Linha da auditoria (alguns segundos depois do momento da operação)."""
    quando = momento + timedelta(seconds=random.randint(5, 50))
    return (quando.strftime(FORMATO_EVENTO), OPERACAO_CRUD[acao], acao, str(registro["id"]),
            registro["nome"], descricao)


def gerar_auditoria(lista, id_excluidos=None):
    """Create/Update (saída) para cada registro, e algumas consultas e edições."""
    eventos = []
    for r in lista:
        entrada = datetime.strptime(r["entrada"], FORMATO_DATA_HORA)
        eventos.append(evento(entrada, "Cadastro", r,
                              f"Entrada registrada ({r['tipo']}) em {r['entrada']}"))
        if random.random() < 0.15:
            eventos.append(evento(entrada + timedelta(minutes=random.randint(2, 15)),
                                  "Consulta", r, "Registro aberto para consulta/edição"))
        if random.random() < 0.06:
            eventos.append(evento(entrada + timedelta(minutes=random.randint(16, 25)),
                                  "Edição", r, "Campos alterados: Observações"))
        if r["saida"]:
            eventos.append(evento(datetime.strptime(r["saida"], FORMATO_DATA_HORA), "Saída", r,
                                  f"Saída registrada em {r['saida']} "
                                  f"(permanência {calcular_permanencia(r)})"))
    # Dois cadastros feitos em duplicidade e depois excluídos (operação Delete).
    # Os IDs deles não voltam a ser usados.
    base = id_excluidos or len(lista) + 1
    for numero_id, original in ((base, lista[len(lista) // 3]),
                                (base + 1, lista[2 * len(lista) // 3])):
        r = dict(original, id=numero_id)
        entrada = datetime.strptime(r["entrada"], FORMATO_DATA_HORA)
        eventos.append(evento(entrada + timedelta(minutes=1), "Cadastro", r,
                              f"Entrada registrada ({r['tipo']}) em {r['entrada']}"))
        eventos.append(evento(entrada + timedelta(minutes=3), "Exclusão", r,
                              f"Registro excluído ({r['tipo']}, entrada {r['entrada']})"))
    eventos.sort(key=lambda e: datetime.strptime(e[0], FORMATO_EVENTO))
    return eventos


def sistema_vazio():
    """True se não há nenhum registro nem item nos módulos."""
    return not registros and not any(listar(modulo) for modulo in MODULOS)


def carregar_exemplos():
    """
    Acrescenta os dados fictícios a um sistema vazio, sem apagar a auditoria e
    sem criar usuários. IDs já usados (itens excluídos) não voltam a ser usados.
    Retorna (ok, erro).
    """
    if S.leitura_falhou or not sistema_vazio():
        return False, "Os exemplos só podem ser carregados com o sistema vazio."
    random.seed(2026)
    agora = datetime.now().replace(second=0, microsecond=0)
    lista = gerar_registros(agora)
    primeiro = S.proximo_id
    for numero_id, dados in enumerate(lista, start=primeiro):
        validos, erro = validar_dados(dados, agora + timedelta(minutes=1))
        if erro is not None:
            return False, erro
        validos["id"] = numero_id
        registros.append(validos)
    ok, erro = gravar_registros()
    if not ok:
        registros.clear()
        return False, erro

    itens = gerar_modulos(agora, registros)
    try:
        conexao = conectar()
        try:
            with conexao:
                for modulo, lista_itens in itens.items():
                    usado = conexao.execute(
                        "SELECT seq FROM sqlite_sequence WHERE name = ?", (modulo,)).fetchone()
                    chaves = ["id"] + chaves_campos(modulo)
                    for numero_id, item in enumerate(lista_itens, (usado[0] if usado else 0) + 1):
                        validos, erro = validar_item(
                            modulo, item, agora_dt=agora + timedelta(minutes=1), itens=[])
                        if erro is not None:
                            raise ValueError(erro)
                        item.update(validos, id=numero_id)
                        conexao.execute(
                            f"INSERT INTO {modulo} ({', '.join(chaves)}) "
                            f"VALUES ({', '.join('?' * len(chaves))})",
                            [item[c] for c in chaves])
                eventos = (gerar_auditoria(registros, primeiro + len(registros))
                           + auditoria_modulos(itens, agora))
                conexao.executemany(
                    "INSERT INTO auditoria (data_hora, operacao, acao, registro_id, nome, "
                    "descricao, usuario) VALUES (?, ?, ?, ?, ?, ?, 'exemplo')",
                    sorted(eventos, key=lambda e: datetime.strptime(e[0], FORMATO_EVENTO)))
        finally:
            conexao.close()
    except (sqlite3.Error, OSError, ValueError) as erro:
        registros.clear()
        gravar_registros()
        return False, str(erro)

    S.proximo_id = primeiro + len(registros) + 2        # + os 2 registros excluídos
    config["proximo_id"] = S.proximo_id
    salvar_configuracoes()
    return True, None


def main():
    if not obter_trava():
        sys.exit("O sistema está aberto. Feche-o antes de popular o banco.")
    if "--sim" not in sys.argv:
        resposta = input("Isto APAGA todos os dados atuais do banco (registros, auditoria e "
                         "módulos) e coloca dados de teste no lugar.\nOs usuários do login "
                         "são mantidos. Continuar? (s/n) ")
        if resposta.strip().lower() not in ("s", "sim"):
            sys.exit("Nada foi alterado.")

    random.seed(2026)
    carregar_configuracoes()
    agora = datetime.now().replace(second=0, microsecond=0)
    lista = gerar_registros(agora)

    registros.clear()
    for numero_id, dados in enumerate(lista, start=1):
        validos, erro = validar_dados(dados, agora + timedelta(minutes=1))
        if erro is not None:
            sys.exit(f"Dado de teste inválido ({erro}): {dados}")
        if entrada_em_aberto(validos) is not None:
            sys.exit(f"Dado de teste inválido: {validos['nome']} ficaria dentro duas vezes")
        validos["id"] = numero_id
        registros.append(validos)

    ok, erro = garantir_usuario_padrao()
    if not ok:
        sys.exit(f"Não foi possível abrir o banco: {erro}")
    ok, erro = gravar_registros()
    if not ok:
        sys.exit(f"Não foi possível gravar os registros: {erro}")

    itens = gerar_modulos(agora, registros)
    for modulo, lista_itens in itens.items():
        for numero_id, dados in enumerate(lista_itens, start=1):
            validos, erro = validar_item(modulo, dados, agora_dt=agora + timedelta(minutes=1),
                                         itens=[])
            if erro is not None:
                sys.exit(f"Dado de teste inválido em {modulo} ({erro}): {dados}")
            dados.update(validos, id=numero_id)

    conexao = conectar()
    try:
        with conexao:
            conexao.execute("DELETE FROM auditoria")
            conexao.executemany(
                "INSERT INTO auditoria (data_hora, operacao, acao, registro_id, nome, "
                "descricao) VALUES (?, ?, ?, ?, ?, ?)",
                sorted(gerar_auditoria(registros) + auditoria_modulos(itens, agora),
                       key=lambda e: datetime.strptime(e[0], FORMATO_EVENTO)))
            for modulo, lista_itens in itens.items():
                chaves = ["id"] + chaves_campos(modulo)
                conexao.execute(f"DELETE FROM {modulo}")
                conexao.execute("DELETE FROM sqlite_sequence WHERE name = ?", (modulo,))
                conexao.executemany(
                    f"INSERT INTO {modulo} ({', '.join(chaves)}) "
                    f"VALUES ({', '.join('?' * len(chaves))})",
                    [[item[c] for c in chaves] for item in lista_itens])
        conexao.execute("UPDATE auditoria SET usuario = ?", (USUARIO_DEMO,))
        existe = conexao.execute("SELECT 1 FROM usuarios WHERE usuario = ?",
                                 (USUARIO_DEMO,)).fetchone()
        if existe is None:
            _inserir_usuario(conexao, USUARIO_DEMO, SENHA_DEMO)
        usuarios = [u for (u,) in conexao.execute("SELECT usuario FROM usuarios ORDER BY id")]
        (total_auditoria,) = conexao.execute("SELECT COUNT(*) FROM auditoria").fetchone()
    finally:
        conexao.close()

    S.proximo_id = len(registros) + 3          # + os 2 registros excluídos
    config["proximo_id"] = S.proximo_id
    salvar_configuracoes()

    no_local = sum(1 for r in registros if r["saida"] == "")
    com_veiculo = sum(1 for r in registros if r["placa"])
    print(f"Banco: {os.path.join('dados', 'portaria.db')}")
    print(f"{len(registros)} registros ({no_local} pessoas dentro agora, "
          f"{com_veiculo} com veículo)")
    for modulo, lista_itens in itens.items():
        abertos = sum(1 for item in lista_itens if em_aberto(modulo, item))
        print(f"{MODULOS[modulo]['titulo']}: {len(lista_itens)} "
              f"({MODULOS[modulo]['situacoes'][0]}: {abertos})")
    print(f"{total_auditoria} eventos na auditoria")
    print(f"Usuários do login: {', '.join(usuarios)}"
          + (f"  (demonstração: {USUARIO_DEMO} / {SENHA_DEMO})" if existe is None else ""))


if __name__ == "__main__":
    main()
