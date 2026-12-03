"""Leitura e gravação dos dados: configurações (JSON), registros e auditoria (SQLite)."""

import csv
import json
import os
import sqlite3
from datetime import datetime

if os.name == "nt":
    import msvcrt
else:
    import fcntl

from nucleo.constantes import (
    ACOES_DO_SISTEMA, ARQ_BANCO, ARQ_CONFIG, ARQ_HISTORICO, ARQ_REGISTROS, ARQ_TRAVA, CHAVES_CSV,
    CONFIG_PADRAO, FORMATO_DATA_HORA, FORMATO_EVENTO, OPERACAO_CRUD, OPERACOES, PALETAS, TIPOS)
from nucleo.banco import COLUNAS_REGISTRO, conectar
from nucleo.estado import S, config, registros
from nucleo.utilitarios import (
    CHAVES_CABECALHO, TIPOS_NORMALIZADOS, caminho, converter_data, remover_acentos)


# ======================================================================
# TRAVA: UMA CÓPIA DO PROGRAMA POR VEZ
# Duas cópias abertas gravariam o arquivo inteiro uma por cima da outra.
# A trava é do sistema operacional: some sozinha se o programa fechar
# ou travar, então nunca fica "presa".
# ======================================================================
def obter_trava():
    """Trava dados/portaria.lock. Retorna False se outra cópia já está aberta."""
    try:
        arquivo = open(caminho(ARQ_TRAVA), "a+")
    except OSError:
        return True             # sem como criar a trava: não impede o uso
    try:
        if os.name == "nt":
            arquivo.seek(0)
            msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(arquivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        arquivo.close()
        return False
    S.trava = arquivo           # mantido aberto até o programa fechar
    return True


# ======================================================================
# PERSISTÊNCIA: CONFIGURAÇÕES
# ======================================================================
def carregar_configuracoes():
    """Lê configuracoes.json. Se não existir ou estiver inválido, usa o padrão."""
    config.clear()
    config.update(CONFIG_PADRAO)
    try:
        with open(caminho(ARQ_CONFIG), encoding="utf-8") as f:
            lido = json.load(f)
    except (OSError, ValueError):
        return
    if not isinstance(lido, dict):
        return
    for chave, padrao in CONFIG_PADRAO.items():
        if chave not in lido:
            continue
        valor = lido[chave]
        # bool é subclasse de int: true/false não podem valer como número (e vice-versa)
        if isinstance(valor, type(padrao)) and \
                isinstance(valor, bool) == isinstance(padrao, bool):
            config[chave] = valor
    if config["tema"] not in PALETAS:
        config["tema"] = "claro"
    if not 1 <= config["tempo_max_horas"] <= 72:
        config["tempo_max_horas"] = CONFIG_PADRAO["tempo_max_horas"]


def salvar_configuracoes():
    """Grava configuracoes.json (arquivo temporário + substituição). True se ok."""
    arquivo = caminho(ARQ_CONFIG)
    temporario = arquivo + ".tmp"
    try:
        with open(temporario, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        os.replace(temporario, arquivo)
        return True
    except OSError:
        return False


ERRO_SEM_LEITURA = ("Os registros não puderam ser lidos quando o sistema abriu. Para não "
                    "apagar dados, nada será gravado: feche o sistema e abra de novo.")


# ======================================================================
# PERSISTÊNCIA: REGISTROS (banco SQLite)
# ======================================================================
def gravar_registros():
    """
    Grava a lista 'registros' na tabela 'registros' em uma única transação:
    ou tudo é salvo, ou nada muda no banco. Retorna (ok, mensagem_de_erro).
    """
    # A gravação substitui a tabela inteira: sem ter lido o banco antes, a lista
    # na memória está incompleta e gravá-la apagaria os registros antigos.
    if S.leitura_falhou:
        return False, ERRO_SEM_LEITURA
    try:
        conexao = conectar()
    except (sqlite3.Error, OSError) as erro:
        return False, str(erro)
    try:
        with conexao:           # confirma no fim; desfaz tudo se algo falhar
            conexao.execute("DELETE FROM registros")
            conexao.executemany(
                f"INSERT INTO registros ({', '.join(COLUNAS_REGISTRO)}) "
                f"VALUES ({', '.join('?' * len(COLUNAS_REGISTRO))})",
                [[r[chave] for chave in COLUNAS_REGISTRO] for r in registros])
        return True, ""
    except sqlite3.Error as erro:
        return False, str(erro)
    finally:
        conexao.close()


def carregar_registros():
    """
    Carrega a tabela 'registros' do banco para a lista 'registros'.
    Na primeira execução depois da versão 3.x, importa os arquivos CSV antigos
    (registros.csv e historico.csv) para o banco.
    Nunca fecha o programa: problemas viram avisos.
    Retorna uma lista de avisos (textos) para mostrar ao usuário.
    """
    registros.clear()
    S.leitura_falhou = False
    avisos = importar_historico_csv()
    # A auditoria também guarda os IDs já usados: mesmo que configuracoes.json
    # se perca, um ID de registro excluído não volta a ser usado.
    S.proximo_id = max(1, config["proximo_id"], maior_id_historico() + 1)
    try:
        conexao = conectar()
        try:
            linhas = conexao.execute(
                f"SELECT {', '.join(COLUNAS_REGISTRO)} FROM registros ORDER BY id"
            ).fetchall()
        finally:
            conexao.close()
    except (sqlite3.Error, OSError) as erro:
        S.leitura_falhou = True
        return avisos + [f"Não foi possível ler o banco de dados ({ARQ_BANCO}).\n"
                         f"{ERRO_SEM_LEITURA}\nDetalhe: {erro}"]
    for linha in linhas:
        registros.append(dict(zip(COLUNAS_REGISTRO, linha)))

    if not registros and os.path.exists(caminho(ARQ_REGISTROS)):
        avisos += importar_registros_csv()

    S.proximo_id = max(max((r["id"] for r in registros), default=0) + 1, S.proximo_id)
    config["proximo_id"] = S.proximo_id
    return avisos


# ======================================================================
# IMPORTAÇÃO DOS ARQUIVOS CSV DA VERSÃO 3.x
# ======================================================================
def guardar_arquivo_importado(nome):
    """Renomeia um CSV já importado para <nome>_importado_AAAAMMDD_HHMMSS.csv."""
    base = (os.path.splitext(nome)[0] + "_importado_"
            + datetime.now().strftime("%Y%m%d_%H%M%S"))
    destino = caminho(base + ".csv")
    numero = 2
    while os.path.exists(destino):
        destino = caminho(f"{base}_{numero}.csv")
        numero += 1
    os.replace(caminho(nome), destino)
    return os.path.basename(destino)


def ler_linhas_csv(arquivo):
    """Lê um CSV e devolve [(número da linha, [células])], ignorando linhas vazias."""
    for codificacao in ("utf-8-sig", "cp1252"):
        try:
            with open(arquivo, newline="", encoding=codificacao) as f:
                leitor = csv.reader(f, delimiter=";")
                linhas = []
                for linha in leitor:
                    if any(c.strip() for c in linha):
                        linhas.append((leitor.line_num, [c.strip() for c in linha]))
                return linhas
        except UnicodeDecodeError:
            continue
    raise ValueError("codificação do arquivo não reconhecida")


def montar_dados_da_linha(chaves, valores):
    """Cria o dicionário de um registro a partir de uma linha do CSV."""
    dados = {chave: "" for chave in CHAVES_CSV}
    for chave, valor in zip(chaves, valores):
        if chave is not None:
            dados[chave] = valor
    return dados


def validar_dados_csv(dados):
    """Confere uma linha do CSV. Retorna o motivo do erro ou '' se estiver ok."""
    if dados["nome"] == "":
        return "nome vazio"
    if dados["tipo"] not in TIPOS:
        return f"tipo de acesso inválido ({dados['tipo']})"
    entrada = converter_data(dados["entrada"])
    if entrada is None:
        return f"data de entrada inválida ({dados['entrada']})"
    if dados["saida"] != "":
        saida = converter_data(dados["saida"])
        if saida is None:
            return f"data de saída inválida ({dados['saida']})"
        if saida < entrada:
            return "saída anterior à entrada"
    return ""


def ler_registros_csv(arquivo):
    """
    Lê um registros.csv de qualquer versão anterior. Retorna (lista, avisos).
    - Preserva os IDs do arquivo (IDs repetidos ou inválidos recebem novo ID).
    - Entende formatos antigos (sem cabeçalho / sem ID / sem os novos campos).
    - Linhas inválidas são ignoradas e viram avisos.
    """
    lista, avisos = [], []
    linhas = ler_linhas_csv(arquivo)
    chaves_cabecalho = None
    if linhas and linhas[0][1][0].casefold() == "id":
        chaves_cabecalho = [CHAVES_CABECALHO.get(remover_acentos(c))
                            for c in linhas[0][1]]
        # Colunas de cabeçalho vazias (ex.: ';' extras deixados pelo Excel) não contam
        if any(chave is None and celula != ""
               for chave, celula in zip(chaves_cabecalho, linhas[0][1])):
            avisos.append("O arquivo tem colunas desconhecidas, que não foram importadas.")
        linhas = linhas[1:]

    sem_id = []                 # registros que receberão um ID novo
    ids_usados = set()
    for numero_linha, l in linhas:
        if chaves_cabecalho is not None:
            dados = montar_dados_da_linha(chaves_cabecalho, l)
        elif len(l) >= 5 and l[0].isdigit():
            dados = montar_dados_da_linha(CHAVES_CSV, l)          # com ID
        elif len(l) == 4 and l[2] in TIPOS:
            dados = montar_dados_da_linha(CHAVES_CSV[:4], l)      # ID sem saída
        elif len(l) == 4:
            dados = montar_dados_da_linha(CHAVES_CSV[1:5], l)     # formato antigo
        else:
            avisos.append(f"Linha {numero_linha}: dados incompletos (ignorada).")
            continue

        # Tipo digitado sem acento ou com outras maiúsculas ('funcionario') é corrigido
        dados["tipo"] = TIPOS_NORMALIZADOS.get(remover_acentos(dados["tipo"]), dados["tipo"])
        erro = validar_dados_csv(dados)
        if erro != "":
            avisos.append(f"Linha {numero_linha}: {erro} (ignorada).")
            continue
        # Padroniza as datas (ex.: '6/1/2026 9:30' -> '06/01/2026 09:30')
        for chave in ("entrada", "saida"):
            if dados[chave] != "":
                dados[chave] = converter_data(dados[chave]).strftime(FORMATO_DATA_HORA)

        texto_id = dados.get("id", "")
        if texto_id.isdigit() and int(texto_id) > 0 and int(texto_id) not in ids_usados:
            dados["id"] = int(texto_id)
            ids_usados.add(dados["id"])
            lista.append(dados)
        else:
            if texto_id != "":
                avisos.append(f"Linha {numero_linha}: ID inválido ou repetido "
                              "(um novo ID foi gerado).")
            sem_id.append(dados)

    proximo = max(max(ids_usados, default=0) + 1, S.proximo_id)
    for dados in sem_id:
        dados["id"] = proximo
        proximo += 1
        lista.append(dados)
    lista.sort(key=lambda r: r["id"])
    return lista, avisos


def importar_registros_csv():
    """
    Importa o registros.csv da versão 3.x para o banco (só quando o banco
    ainda não tem registros). O arquivo original é guardado, nunca apagado.
    Retorna a lista de avisos.
    """
    try:
        lista, avisos = ler_registros_csv(caminho(ARQ_REGISTROS))
    except (OSError, csv.Error, ValueError) as erro:
        return [f"Não foi possível importar o arquivo {ARQ_REGISTROS} ({erro}). "
                "O arquivo não foi alterado."]
    registros[:] = lista
    ok, erro = gravar_registros()
    if not ok:
        registros.clear()
        return avisos + [f"Não foi possível importar {ARQ_REGISTROS} para o banco "
                         f"({erro}). O arquivo não foi alterado."]
    try:
        copia = guardar_arquivo_importado(ARQ_REGISTROS)
    except OSError:
        copia = ARQ_REGISTROS
    return avisos + [f"{len(lista)} registro(s) do arquivo {ARQ_REGISTROS} (versão "
                     f"anterior) foram importados para o banco de dados. O arquivo "
                     f"original foi guardado como {copia}."]


def importar_historico_csv():
    """
    Importa o historico.csv da versão 3.x para a tabela de auditoria (só
    quando ela ainda está vazia). Só as operações CRUD são importadas.
    Retorna a lista de avisos.
    """
    if not os.path.exists(caminho(ARQ_HISTORICO)):
        return []
    try:
        conexao = conectar()
    except (sqlite3.Error, OSError):
        return []
    try:
        (total,) = conexao.execute("SELECT COUNT(*) FROM auditoria").fetchone()
        if total > 0:
            return []
        linhas = ler_linhas_csv(caminho(ARQ_HISTORICO))
        eventos = [(l[0], OPERACAO_CRUD[l[1]], l[1], l[2], l[3], l[4])
                   for _, l in linhas if len(l) >= 5 and l[1] in OPERACAO_CRUD]
        with conexao:
            conexao.executemany(
                "INSERT INTO auditoria (data_hora, operacao, acao, registro_id, nome, "
                "descricao) VALUES (?, ?, ?, ?, ?, ?)", eventos)
    except (sqlite3.Error, OSError, csv.Error, ValueError) as erro:
        return [f"Não foi possível importar o arquivo {ARQ_HISTORICO} ({erro})."]
    finally:
        conexao.close()
    try:
        guardar_arquivo_importado(ARQ_HISTORICO)
    except OSError:
        pass
    return []


# ======================================================================
# PERSISTÊNCIA: AUDITORIA (operações CRUD, acessos, exportações e configurações)
# ======================================================================
def registrar_historico(acao, numero_id, nome, descricao, usuario=None):
    """
    Grava uma linha na tabela de auditoria. Retorna True se gravou.
    'acao' é uma das chaves de OPERACOES; a operação correspondente
    (Create, Read, Update, Delete, Acesso...) é gravada junto. 'usuario' é quem
    fez a ação (se não for informado, o usuário conectado).
    """
    try:
        conexao = conectar()
        try:
            with conexao:
                conexao.execute(
                    "INSERT INTO auditoria (data_hora, operacao, acao, registro_id, nome, "
                    "descricao, usuario) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (datetime.now().strftime(FORMATO_EVENTO), OPERACOES[acao], acao,
                     str(numero_id), nome, descricao,
                     S.usuario if usuario is None else usuario))
        finally:
            conexao.close()
        return True
    except (sqlite3.Error, OSError):
        S.falha_historico = True        # a interface avisa o usuário
        return False


def ler_historico():
    """Lê a auditoria. Retorna lista de dicionários, do evento mais novo ao mais antigo."""
    try:
        conexao = conectar()
        try:
            linhas = conexao.execute(
                "SELECT data_hora, operacao, acao, registro_id, nome, descricao, usuario "
                "FROM auditoria ORDER BY id DESC").fetchall()
        finally:
            conexao.close()
    except (sqlite3.Error, OSError):
        return []
    return [{"data": l[0], "operacao": l[1], "acao": l[2], "id": l[3], "nome": l[4],
             "descricao": l[5], "usuario": l[6]} for l in linhas]


def maior_id_historico():
    """Maior ID de registro citado na auditoria (0 se não houver)."""
    ids = [int(e["id"]) for e in ler_historico() if e["id"].isdigit()]
    return max(ids, default=0)


def eh_evento_do_sistema(evento):
    """Consultas, acessos, exportações, configurações e alterações de usuários."""
    return evento["acao"] in ACOES_DO_SISTEMA or evento["id"].startswith("USR-")


def filtrar_historico(eventos, texto="", acao="Todas", data_ini=None, data_fim=None,
                      mostrar_sistema=True):
    """Filtra eventos do histórico por texto, tipo de ação e período."""
    texto = remover_acentos(texto.strip())
    resultado = []
    for e in eventos:
        if not mostrar_sistema and eh_evento_do_sistema(e):
            continue
        if acao != "Todas" and e["acao"] != acao:
            continue
        if texto != "":
            campos = (e["nome"], e["descricao"], e["id"], e["acao"], e["operacao"],
                      e.get("usuario", ""))
            if not any(texto in remover_acentos(c) for c in campos):
                continue
        if data_ini is not None or data_fim is not None:
            try:
                dia = datetime.strptime(e["data"], FORMATO_EVENTO).date()
            except ValueError:
                continue
            if data_ini is not None and dia < data_ini:
                continue
            if data_fim is not None and dia > data_fim:
                continue
        resultado.append(e)
    return resultado
