"""
Autenticação de usuários (login do sistema).

Os usuários ficam na tabela 'usuarios' do banco SQLite3 (dados/portaria.db),
com a senha guardada só como hash salgado, nunca em texto puro.
"""

import hashlib
import os
import re
import sqlite3

from nucleo.banco import conectar
from nucleo.persistencia import registrar_historico

USUARIO_PADRAO = "admin"
SENHA_PADRAO = "admin123"      # só funciona uma vez: a troca é obrigatória no 1º login
ITERACOES_HASH = 600_000       # recomendação OWASP (2023) para PBKDF2-HMAC-SHA256
SENHA_MINIMA = 6
# Nome de usuário: 3 a 30 letras sem acento, números, ponto, hífen ou sublinhado.
PADRAO_USUARIO = re.compile(r"^[A-Za-z0-9._-]{3,30}$")


def _conectar():
    """Abre o banco (a tabela de usuários é criada em nucleo/banco.py)."""
    return conectar()


def gerar_hash(senha, sal_hex):
    """
    Deriva um hash da senha com PBKDF2-HMAC-SHA256 (só biblioteca padrão).
    Nunca se guarda a senha em texto puro no banco.
    """
    return hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"),
                               bytes.fromhex(sal_hex), ITERACOES_HASH).hex()


def _inserir_usuario(conexao, usuario, senha, deve_trocar_senha=0):
    """Insere um usuário novo com um sal aleatório. Retorna (True, '') ou (False, mensagem)."""
    sal_hex = os.urandom(16).hex()
    try:
        conexao.execute(
            "INSERT INTO usuarios (usuario, sal, senha_hash, deve_trocar_senha) "
            "VALUES (?, ?, ?, ?)",
            (usuario, sal_hex, gerar_hash(senha, sal_hex), int(deve_trocar_senha)))
        conexao.commit()
        return True, ""
    except sqlite3.IntegrityError:
        return False, "Já existe um usuário com esse nome."


def garantir_usuario_padrao():
    """
    Na primeira execução (banco vazio), cria o usuário padrão admin/admin123
    já marcado para TROCAR A SENHA no primeiro login (deve_trocar_senha=1):
    a senha padrão nunca fica valendo como acesso permanente.
    Retorna (True, '') ou (False, mensagem de erro) — nunca lança exceção
    (o mesmo princípio de nucleo/persistencia.py: problema de arquivo vira aviso,
    não uma tela travada).
    """
    try:
        conexao = _conectar()
    except (sqlite3.Error, OSError) as erro:
        return False, str(erro)
    try:
        (total,) = conexao.execute("SELECT COUNT(*) FROM usuarios").fetchone()
        if total == 0:
            _inserir_usuario(conexao, USUARIO_PADRAO, SENHA_PADRAO, deve_trocar_senha=1)
        return True, ""
    except sqlite3.Error as erro:
        return False, str(erro)
    finally:
        conexao.close()


def nome_canonico(usuario):
    """O nome como está cadastrado ('Joao' -> 'joao'); se não existir, o próprio texto."""
    nomes = [u["usuario"] for u in listar_usuarios()]
    if usuario in nomes:
        return usuario
    return next((n for n in nomes if n.casefold() == usuario.casefold()), usuario)


def autenticar(usuario, senha):
    """
    Login feito na tela: confere a senha e grava na auditoria. Retorna
    (ok, erro, deve_trocar_senha, nome cadastrado).
    """
    nome = nome_canonico(usuario)
    ok, erro, deve_trocar_senha = verificar_login(nome, senha)
    if not erro:
        # Nome inexistente não é gravado: alguém pode ter digitado a senha no campo errado
        item = buscar_usuario(nome)
        registrar_historico(
            "Login" if ok else "Login recusado",
            codigo_usuario(item["id"]) if item else "",
            nome if item else "(usuário inexistente)",
            "Entrada no sistema" if ok else "Usuário ou senha incorretos",
            usuario=nome if ok else "")
    return ok, erro, deve_trocar_senha, nome


def verificar_login(usuario, senha):
    """
    Confere o usuário e a senha. Retorna (ok, erro, deve_trocar_senha):
    - ok: True se o usuário existe e a senha confere;
    - erro: mensagem se o banco não pôde ser consultado (nesse caso ok é False);
    - deve_trocar_senha: True se ESTE login exige trocar a senha antes de
      continuar (só é relevante quando ok é True).
    """
    try:
        conexao = _conectar()
    except (sqlite3.Error, OSError) as erro:
        return False, str(erro), False
    try:
        linha = conexao.execute(
            "SELECT sal, senha_hash, deve_trocar_senha FROM usuarios WHERE usuario = ?",
            (nome_canonico(usuario),)).fetchone()
    except sqlite3.Error as erro:
        return False, str(erro), False
    finally:
        conexao.close()
    if linha is None:
        return False, "", False
    sal_hex, hash_guardado, deve_trocar_senha = linha
    if gerar_hash(senha, sal_hex) != hash_guardado:
        return False, "", False
    return True, "", bool(deve_trocar_senha)


def trocar_senha(usuario, senha_nova):
    """
    Define uma nova senha para o usuário e desliga a exigência de troca.
    Retorna (True, '') ou (False, mensagem de erro).
    """
    try:
        conexao = _conectar()
    except (sqlite3.Error, OSError) as erro:
        return False, str(erro)
    sal_hex = os.urandom(16).hex()
    try:
        conexao.execute(
            "UPDATE usuarios SET sal = ?, senha_hash = ?, deve_trocar_senha = 0 "
            "WHERE usuario = ?",
            (sal_hex, gerar_hash(senha_nova, sal_hex), usuario))
        conexao.commit()
        return True, ""
    except sqlite3.Error as erro:
        return False, str(erro)
    finally:
        conexao.close()


# ======================================================================
# GERENCIAMENTO DE USUÁRIOS (cadastro, troca de senha, renomear, excluir)
# Toda alteração é auditada (CRUD) com o código USR-001, USR-002...
# ======================================================================
def codigo_usuario(numero_id):
    return f"USR-{numero_id:03d}"


def validar_usuario_e_senha(usuario, senha):
    """Retorna a mensagem de erro, ou '' se o nome de usuário e a senha são válidos."""
    if not PADRAO_USUARIO.match(usuario):
        return ("O nome de usuário deve ter de 3 a 30 caracteres: letras "
                "sem acento, números, ponto, hífen ou sublinhado.")
    return validar_senha_nova(senha)


def validar_senha_nova(senha, rotulo="A senha"):
    """Retorna a mensagem de erro, ou '' se a senha pode ser usada."""
    if len(senha) < SENHA_MINIMA:
        return f"{rotulo} deve ter pelo menos {SENHA_MINIMA} caracteres."
    if senha == SENHA_PADRAO:
        return f"{rotulo} não pode ser a senha padrão do sistema."
    return ""


def listar_usuarios():
    """[{'id', 'usuario', 'deve_trocar_senha'}] em ordem de cadastro. Erro de banco -> []."""
    try:
        conexao = _conectar()
        try:
            linhas = conexao.execute(
                "SELECT id, usuario, deve_trocar_senha FROM usuarios ORDER BY id").fetchall()
        finally:
            conexao.close()
    except (sqlite3.Error, OSError):
        return []
    return [{"id": i, "usuario": u, "deve_trocar_senha": bool(t)} for i, u, t in linhas]


def buscar_usuario(usuario):
    for item in listar_usuarios():
        if item["usuario"] == usuario:
            return item
    return None


def _executar(sql, parametros):
    """Executa uma alteração no banco. Retorna (True, '') ou (False, mensagem)."""
    try:
        conexao = _conectar()
        try:
            with conexao:
                conexao.execute(sql, parametros)
        finally:
            conexao.close()
        return True, ""
    except (sqlite3.Error, OSError) as erro:
        return False, f"Não foi possível salvar no banco de usuários.\n\nDetalhe: {erro}"


def _nome_em_uso(usuario, ignorar_id=None):
    """'Admin' e 'admin' seriam confundidos no login: a comparação ignora maiúsculas."""
    return any(u["usuario"].casefold() == usuario.casefold() and u["id"] != ignorar_id
               for u in listar_usuarios())


def cadastrar_usuario(usuario, senha, por, autor=None):
    """
    Cria um usuário. 'por' é quem fez o cadastro (usuário logado, ou quem
    autorizou na tela de login). Retorna (True, '') ou (False, mensagem).
    """
    mensagem = validar_usuario_e_senha(usuario, senha)
    if mensagem:
        return False, mensagem
    if _nome_em_uso(usuario):
        return False, "Já existe um usuário com esse nome."
    try:
        conexao = _conectar()
    except (sqlite3.Error, OSError) as erro:
        return False, f"Não foi possível abrir o banco de usuários.\n\nDetalhe: {erro}"
    try:
        ok, mensagem = _inserir_usuario(conexao, usuario, senha)
    except sqlite3.Error as erro:
        return False, f"Não foi possível salvar o novo usuário.\n\nDetalhe: {erro}"
    finally:
        conexao.close()
    if ok:
        novo = buscar_usuario(usuario)
        registrar_historico("Cadastro", codigo_usuario(novo["id"]) if novo else "", usuario,
                            f"Usuário do sistema criado (por {por})",
                            usuario=por if autor is None else autor)
    return ok, mensagem


def criar_usuario(usuario, senha, autorizador, senha_autorizador):
    """
    Cria um novo usuário a partir da tela de login.
    A criação precisa ser AUTORIZADA por um usuário já cadastrado (usuário e
    senha dele): sem isso, qualquer pessoa na frente do computador poderia
    criar uma conta e entrar no sistema.
    Retorna (True, '') ou (False, mensagem).
    """
    mensagem = validar_usuario_e_senha(usuario, senha)
    if mensagem:
        return False, mensagem
    ok, erro, deve_trocar_senha = verificar_login(autorizador, senha_autorizador)
    if erro:
        return False, f"Não foi possível consultar o banco de usuários.\n\nDetalhe: {erro}"
    if not ok:
        return False, "Usuário ou senha de quem autoriza estão incorretos."
    if deve_trocar_senha:
        # A senha padrão é pública (está na documentação): não pode autorizar nada.
        return False, ("O usuário que autoriza ainda usa a senha padrão. Entre com "
                       "ele e troque a senha antes de criar outros usuários.")
    autorizador = nome_canonico(autorizador)
    return cadastrar_usuario(usuario, senha, f"autorizado por {autorizador}", autorizador)


def alterar_senha(usuario, senha_atual, senha_nova):
    """O próprio usuário troca a sua senha (precisa informar a senha atual)."""
    usuario = nome_canonico(usuario)
    ok, erro, _ = verificar_login(usuario, senha_atual)
    if erro:
        return False, f"Não foi possível consultar o banco de usuários.\n\nDetalhe: {erro}"
    if not ok:
        return False, "Usuário ou senha atual incorretos."
    mensagem = validar_senha_nova(senha_nova, "A nova senha")
    if mensagem:
        return False, mensagem
    if senha_nova == senha_atual:
        return False, "A nova senha deve ser diferente da atual."
    ok, erro = trocar_senha(usuario, senha_nova)
    if not ok:
        return False, f"Não foi possível salvar a nova senha.\n\nDetalhe: {erro}"
    item = buscar_usuario(usuario)
    registrar_historico("Edição", codigo_usuario(item["id"]) if item else "", usuario,
                        "Senha alterada pelo próprio usuário", usuario=usuario)
    return True, ""


def redefinir_senha(usuario, senha_nova, por):
    """
    Outro usuário (logado) define uma senha provisória: no próximo login a
    pessoa é obrigada a trocá-la, então quem redefiniu não fica sabendo a senha final.
    """
    item = buscar_usuario(usuario)
    if item is None:
        return False, "Este usuário não existe mais."
    mensagem = validar_senha_nova(senha_nova)
    if mensagem:
        return False, mensagem
    sal_hex = os.urandom(16).hex()
    ok, mensagem = _executar(
        "UPDATE usuarios SET sal = ?, senha_hash = ?, deve_trocar_senha = 1 WHERE id = ?",
        (sal_hex, gerar_hash(senha_nova, sal_hex), item["id"]))
    if ok:
        registrar_historico("Edição", codigo_usuario(item["id"]), usuario,
                            f"Senha redefinida por {por} (troca obrigatória no próximo login)", usuario=por)
    return ok, mensagem


def renomear_usuario(usuario, novo_nome, por):
    item = buscar_usuario(usuario)
    if item is None:
        return False, "Este usuário não existe mais."
    if not PADRAO_USUARIO.match(novo_nome):
        return False, ("O nome de usuário deve ter de 3 a 30 caracteres: letras "
                       "sem acento, números, ponto, hífen ou sublinhado.")
    if _nome_em_uso(novo_nome, ignorar_id=item["id"]):
        return False, "Já existe um usuário com esse nome."
    ok, mensagem = _executar("UPDATE usuarios SET usuario = ? WHERE id = ?",
                             (novo_nome, item["id"]))
    if ok:
        registrar_historico("Edição", codigo_usuario(item["id"]), novo_nome,
                            f"Usuário renomeado de {usuario} para {novo_nome} (por {por})", usuario=por)
    return ok, mensagem


def excluir_usuario(usuario, por):
    """Exclui um usuário. Ninguém exclui a si mesmo, e o último usuário não pode sair."""
    item = buscar_usuario(usuario)
    if item is None:
        return False, "Este usuário não existe mais."
    if usuario == por:
        return False, "Você não pode excluir o usuário com que está conectado."
    if len(listar_usuarios()) <= 1:
        return False, "O último usuário do sistema não pode ser excluído."
    ok, mensagem = _executar("DELETE FROM usuarios WHERE id = ?", (item["id"],))
    if ok:
        registrar_historico("Exclusão", codigo_usuario(item["id"]), usuario,
                            f"Usuário do sistema excluído (por {por})", usuario=por)
    return ok, mensagem
