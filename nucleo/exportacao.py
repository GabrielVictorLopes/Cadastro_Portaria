"""Preparação e gravação das exportações em CSV."""

import csv
import os

from nucleo.constantes import (
    ARQ_BACKUP, ARQ_BANCO, ARQ_BANCO_ANTIGO, ARQ_CONFIG, ARQ_HISTORICO, ARQ_REGISTROS,
    ARQ_TRAVA, CABECALHO_HISTORICO, INICIO_FORMULA, PASTA_DADOS)
from nucleo.utilitarios import formatar_placa
from nucleo.privacidade import mascarar_cpf, mascarar_telefone
from nucleo.calculos import calcular_permanencia, calcular_situacao, excedeu_limite


# ======================================================================
# EXPORTAÇÃO
# ======================================================================
def proteger_excel(valor):
    """Evita que o Excel interprete um texto como fórmula (=, +, -, @)."""
    texto = str(valor)
    if texto.startswith(INICIO_FORMULA):
        return "'" + texto
    return texto


def eh_arquivo_do_sistema(destino):
    """
    True se o destino é um arquivo de dados do sistema (banco, configurações,
    trava, temporários ou arquivos da versão anterior e suas cópias). No
    Windows a comparação ignora maiúsculas/minúsculas ('REGISTROS.CSV' é o
    mesmo arquivo).
    """
    pasta, nome = os.path.split(os.path.normcase(os.path.abspath(destino)))
    if pasta != os.path.normcase(os.path.abspath(PASTA_DADOS)):
        return False
    nome = nome.casefold()      # Windows e macOS: 'REGISTROS.CSV' é o mesmo arquivo
    protegidos = {n.casefold() for n in
                  (ARQ_REGISTROS, ARQ_BACKUP, ARQ_HISTORICO, ARQ_CONFIG, ARQ_TRAVA, ARQ_BANCO,
                   ARQ_BANCO_ANTIGO)}
    return (nome in protegidos or nome.endswith((".tmp", "-journal"))
            or nome.startswith("registros_original_")
            or "_importado_" in nome)


def situacao_exportada(registro, agora_dt=None):
    """Situação como aparece na tela, sem os símbolos: 'Dentro', 'Excedido' ou 'Saiu'."""
    if excedeu_limite(registro, agora_dt):
        return "Excedido"
    return calcular_situacao(registro)


def exportar_csv(arquivo, cabecalho, linhas):
    """
    Grava um CSV compatível com Excel (separador ';' e acentos preservados).
    Nunca mexe no arquivo principal. Retorna (ok, mensagem_de_erro).
    """
    try:
        with open(arquivo, "w", newline="", encoding="utf-8-sig") as f:
            escritor = csv.writer(f, delimiter=";")
            escritor.writerow(cabecalho)
            for linha in linhas:
                escritor.writerow([proteger_excel(c) for c in linha])
        return True, ""
    except OSError as erro:
        return False, str(erro)


def linhas_exportacao_registros(lista, agora_dt=None, completo=False):
    """
    Cabeçalho e linhas para exportar registros (inclui situação e permanência).
    CPF e telefone saem mascarados, a não ser que 'completo' seja pedido.
    """
    cpf = str if completo else mascarar_cpf
    telefone = str if completo else mascarar_telefone
    cabecalho = ["ID", "Nome", "Tipo de acesso", "Entrada", "Saída", "Permanência",
                 "Situação", "Motivo", "Telefone", "Empresa", "Pessoa visitada",
                 "Placa", "Modelo", "Cor", "CPF", "Observações"]
    linhas = [[r["id"], r["nome"], r["tipo"], r["entrada"], r["saida"],
               calcular_permanencia(r, agora_dt), situacao_exportada(r, agora_dt),
               r["motivo"], telefone(r["telefone"]), r["empresa"], r["visitado"],
               formatar_placa(r["placa"]), r["modelo"], r["cor"], cpf(r["cpf"]),
               r["observacoes"]] for r in lista]
    return cabecalho, linhas


def linhas_exportacao_historico(eventos):
    """Auditoria das operações CRUD."""
    linhas = [[e["data"], e.get("usuario", ""), e["operacao"], e["acao"], e["id"], e["nome"],
               e["descricao"]]
              for e in eventos]
    return list(CABECALHO_HISTORICO), linhas
