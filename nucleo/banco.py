"""
Banco de dados SQLite3 do sistema (dados/portaria.db).

Um único arquivo guarda as tabelas:
- registros: as entradas e saídas da portaria (pessoas e veículos);
- auditoria: as operações CRUD feitas nos cadastros;
- usuarios: os usuários do login (senha com hash, ver nucleo/autenticacao.py);
- encomendas, chaves, ocorrencias e autorizados: os módulos adicionais
  (ver MODULOS em nucleo/constantes.py e nucleo/modulos.py).
"""

import os
import sqlite3

from nucleo.constantes import ARQ_BANCO, ARQ_BANCO_ANTIGO, CHAVES_TEXTO, MODULOS
from nucleo.utilitarios import caminho

# As colunas de texto da tabela registros são as mesmas chaves do formulário
COLUNAS_REGISTRO = ["id"] + CHAVES_TEXTO

ESQUEMA = (
    "CREATE TABLE IF NOT EXISTS registros ("
    "   id INTEGER PRIMARY KEY,"
    + ",".join(f"   {chave} TEXT NOT NULL DEFAULT ''" for chave in CHAVES_TEXTO)
    + ");"
    "CREATE TABLE IF NOT EXISTS auditoria ("
    "   id INTEGER PRIMARY KEY AUTOINCREMENT,"
    "   data_hora TEXT NOT NULL,"
    "   operacao TEXT NOT NULL,"         # Create, Read, Update ou Delete
    "   acao TEXT NOT NULL,"             # Cadastro, Consulta, Edição, Saída, Exclusão
    "   registro_id TEXT NOT NULL DEFAULT '',"
    "   nome TEXT NOT NULL DEFAULT '',"
    "   descricao TEXT NOT NULL DEFAULT '',"
    "   usuario TEXT NOT NULL DEFAULT '');"      # quem fez a ação
    "CREATE TABLE IF NOT EXISTS usuarios ("
    "   id INTEGER PRIMARY KEY AUTOINCREMENT,"
    "   usuario TEXT UNIQUE NOT NULL,"
    "   sal TEXT NOT NULL,"
    "   senha_hash TEXT NOT NULL,"
    "   deve_trocar_senha INTEGER NOT NULL DEFAULT 0);"
)
# Módulos adicionais (encomendas, chaves...): uma tabela cada, gerada a partir
# da lista de campos. AUTOINCREMENT: o ID de um item excluído não volta a ser usado.
for _tabela, _modulo in MODULOS.items():
    ESQUEMA += (f"CREATE TABLE IF NOT EXISTS {_tabela} ("
                "   id INTEGER PRIMARY KEY AUTOINCREMENT,"
                + ",".join(f"   {campo[0]} TEXT NOT NULL DEFAULT ''"
                           for campo in _modulo["campos"])
                + ");")


def conectar():
    """
    Abre o banco, criando as tabelas que faltarem.
    Na versão 3.x só os usuários ficavam em usuarios.db: se esse arquivo
    existir e o novo ainda não, ele é renomeado (os usuários são mantidos).
    """
    arquivo = caminho(ARQ_BANCO)
    antigo = caminho(ARQ_BANCO_ANTIGO)
    if not os.path.exists(arquivo) and os.path.exists(antigo):
        os.replace(antigo, arquivo)
    conexao = sqlite3.connect(arquivo)
    try:
        conexao.executescript(ESQUEMA)
        # Bancos da versão 4.0 não têm a coluna do usuário na auditoria
        colunas = [c[1] for c in conexao.execute("PRAGMA table_info(auditoria)")]
        if "usuario" not in colunas:
            with conexao:
                conexao.execute("ALTER TABLE auditoria "
                                "ADD COLUMN usuario TEXT NOT NULL DEFAULT ''")
    except sqlite3.Error:
        conexao.close()
        raise
    return conexao
