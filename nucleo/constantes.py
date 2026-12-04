"""Constantes do sistema: arquivos, listas permitidas, limites, cores e colunas."""

import os
import re
import sys


# ======================================================================
# CONSTANTES
# ======================================================================
VERSAO = "4.1"

# Arquivos
# Pasta dos arquivos de dados: dados/, na pasta do projeto (um nível acima de nucleo/)
# No executável, __file__ aponta para uma pasta temporária (apagada ao fechar):
# os dados precisam ficar ao lado do .exe.
if getattr(sys, "frozen", False):
    PASTA_PROJETO = os.path.dirname(os.path.abspath(sys.executable))
else:
    PASTA_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA_DADOS = os.path.join(PASTA_PROJETO, "dados")
ARQ_BANCO = "portaria.db"       # banco SQLite: registros, auditoria e usuários
ARQ_BANCO_ANTIGO = "usuarios.db"  # versão 3.x: só os usuários (renomeado para ARQ_BANCO)
ARQ_CONFIG = "configuracoes.json"
ARQ_TRAVA = "portaria.lock"     # impede duas cópias do programa abertas ao mesmo tempo
# Arquivos CSV das versões 3.x: importados para o banco na primeira execução
ARQ_REGISTROS = "registros.csv"
ARQ_BACKUP = "registros_backup.csv"
ARQ_HISTORICO = "historico.csv"

FORMATO_DATA_HORA = "%d/%m/%Y %H:%M"          # 06/10/2026 09:30
FORMATO_DATA = "%d/%m/%Y"                     # 06/10/2026
FORMATO_HORA = "%H:%M"                        # 09:30 (filtro por horário)
FORMATO_EVENTO = "%d/%m/%Y %H:%M:%S"          # usado no histórico
ANO_MINIMO = 2000

# Listas permitidas
TIPOS = ["Visitante", "Morador", "Entregador", "Funcionário", "Prestador de serviço"]
MOTIVOS = ["Visita", "Entrega", "Serviço", "Reunião", "Manutenção",
           "Moradia", "Outro"]
FILTRO_TIPOS = ["Todos"] + TIPOS
# DDDs existentes no Brasil (plano de numeração da Anatel)
DDDS_VALIDOS = {
    "11", "12", "13", "14", "15", "16", "17", "18", "19", "21", "22", "24", "27",
    "28", "31", "32", "33", "34", "35", "37", "38", "41", "42", "43", "44", "45",
    "46", "47", "48", "49", "51", "53", "54", "55", "61", "62", "63", "64", "65",
    "66", "67", "68", "69", "71", "73", "74", "75", "77", "79", "81", "82", "83",
    "84", "85", "86", "87", "88", "89", "91", "92", "93", "94", "95", "96", "97",
    "98", "99"}
# Um texto que começa com um destes caracteres vira fórmula ao abrir o CSV no Excel
INICIO_FORMULA = ("=", "+", "-", "@", "\t", "\r")
# Opções do filtro "Situação": com o alerta de tempo máximo ativo, quem está
# dentro é separado em "No prazo" e "Excedido".
FILTRO_SITUACOES = ["Todos", "Dentro", "Saiu"]
FILTRO_SITUACOES_ALERTA = ["Todos", "Dentro", "No prazo", "Excedido", "Saiu"]
FILTRO_MOTIVOS = ["Todos"] + MOTIVOS
PERIODOS = ["Todos", "Hoje", "Ontem", "Últimos 7 dias", "Últimos 30 dias",
            "Período personalizado"]
# Auditoria: só operações CRUD sobre os cadastros (ação -> operação CRUD)
OPERACAO_CRUD = {"Cadastro": "Create", "Consulta": "Read", "Edição": "Update",
                 "Saída": "Update", "Retirada": "Update", "Devolução": "Update",
                 "Resolução": "Update", "Exclusão": "Delete"}
# Eventos auditados que não são CRUD de cadastro
OPERACOES = dict(OPERACAO_CRUD, **{"Login": "Acesso", "Login recusado": "Acesso",
                                   "Exportação": "Exportar", "Configuração": "Configurar"})
ACOES_HISTORICO = list(OPERACOES)
# A Auditoria mostra, por padrão, só o movimento da portaria (sem estas ações
# nem os eventos de usuários do sistema)
ACOES_DO_SISTEMA = ("Consulta", "Login", "Login recusado", "Exportação", "Configuração")
ACOES_MOVIMENTO = [a for a in ACOES_HISTORICO if a not in ACOES_DO_SISTEMA]
FILTRO_VEICULO = ["Todos", "Com veículo", "Sem veículo"]

# Campos do cadastro (chave interna -> rótulo mostrado ao usuário)
# 'cpf' fica por último nas duas listas abaixo: várias partes da persistência
# (migração de formatos antigos, em nucleo/persistencia.py) usam fatias
# posicionais de CHAVES_CSV (ex.: CHAVES_CSV[:4]) que assumem a ordem das
# colunas originais — acrescentar no fim evita quebrar essas posições.
CHAVES_TEXTO = ["nome", "tipo", "motivo", "entrada", "saida", "telefone",
                "empresa", "visitado", "observacoes", "placa", "modelo", "cor",
                "cpf"]
ROTULOS = {
    "id": "ID", "nome": "Nome", "tipo": "Tipo de acesso", "motivo": "Motivo",
    "entrada": "Entrada", "saida": "Saída", "telefone": "Telefone",
    "empresa": "Empresa", "visitado": "Pessoa visitada",
    "observacoes": "Observações", "placa": "Placa", "modelo": "Modelo",
    "cor": "Cor", "cpf": "CPF",
}

# Ordem das colunas no registros.csv (a situação e a permanência NÃO são salvas)
COLUNAS_CSV = [("ID", "id"), ("Nome", "nome"), ("Tipo de acesso", "tipo"),
               ("Entrada", "entrada"), ("Saída", "saida"),
               ("Telefone", "telefone"), ("Empresa", "empresa"),
               ("Pessoa visitada", "visitado"), ("Motivo", "motivo"),
               ("Observações", "observacoes"), ("Placa", "placa"),
               ("Modelo", "modelo"), ("Cor", "cor"), ("CPF", "cpf")]
CABECALHO_CSV = [rotulo for rotulo, _ in COLUNAS_CSV]
CHAVES_CSV = [chave for _, chave in COLUNAS_CSV]
CABECALHO_HISTORICO = ["Data/Hora", "Usuário", "Operação", "Ação", "ID", "Nome",
                       "Descrição"]

# Campos obrigatórios e opcionais do cadastro de pessoas
CAMPOS_OBRIGATORIOS = ("nome", "cpf", "telefone", "tipo", "motivo", "entrada")
# Obrigatórios só para alguns tipos de acesso (nos outros, opcionais)
OBRIGATORIOS_POR_TIPO = {"empresa": ("Entregador", "Funcionário", "Prestador de serviço"),
                         "visitado": ("Visitante", "Entregador")}
# Registro de veículo: placa opcional, mas com placa o modelo e a cor são obrigatórios
CAMPOS_VEICULO = ("placa", "modelo", "cor")

# ---------------------------------------------------------------------
# Módulos adicionais: encomendas, chaves, ocorrências e visitantes autorizados.
# Cada módulo é uma tabela do banco e uma aba com formulário e lista.
# Campos: (chave, rótulo, tipo, obrigatório?, extra)
#   tipo "nome" (só letras), "texto" (extra = tamanho máximo), "cpf",
#   "data_hora" (dd/mm/aaaa hh:mm, não pode ser futura), "data" (dd/mm/aaaa)
#   ou "lista" (extra = opções permitidas).
# "inicio"/"fim": o fim não pode ser anterior ao início; preencher o fim muda
# a situação (ex.: "Aguardando retirada" -> "Retirada").
# "acao": (texto do botão, ação na auditoria, campo perguntado ao usuário ou None).
# ---------------------------------------------------------------------
CHAVES_PORTARIA = ["Salão de festas", "Academia", "Churrasqueira", "Piscina",
                   "Quadra", "Sala de reuniões", "Casa de máquinas", "Portão de serviço"]
TIPOS_OCORRENCIA = ["Barulho", "Dano ao patrimônio", "Acesso negado", "Vazamento",
                    "Objeto perdido/achado", "Veículo mal estacionado", "Outro"]
MODULOS = {
    "encomendas": {
        "titulo": "Encomendas", "singular": "Encomenda", "prefixo": "ENC",
        "campos": [("destinatario", "Destinatário (morador)", "nome", True, None),
                   ("unidade", "Unidade (apto/bloco)", "texto", True, 20),
                   ("remetente", "Remetente / loja", "texto", True, 60),
                   ("transportadora", "Entregue por (empresa)", "texto", False, 60),
                   ("recebida_em", "Recebida em", "data_hora", True, None),
                   ("retirada_em", "Retirada em", "data_hora", False, None),
                   ("retirada_por", "Retirada por", "nome", False, None),
                   ("observacoes", "Observações", "texto", False, 200)],
        "inicio": "recebida_em", "fim": "retirada_em",
        "situacoes": ("Aguardando retirada", "Retirada"),
        "acao": ("Registrar retirada", "Retirada", "retirada_por"),
        "colunas": ["destinatario", "unidade", "remetente", "recebida_em", "retirada_em",
                    "retirada_por"],
        "nome_auditoria": "destinatario",
    },
    "chaves": {
        "titulo": "Chaves", "singular": "Empréstimo de chave", "prefixo": "CHV",
        "campos": [("chave", "Chave", "lista", True, CHAVES_PORTARIA),
                   ("retirada_por", "Retirada por", "nome", True, None),
                   ("unidade", "Unidade (apto/bloco)", "texto", False, 20),
                   ("retirada_em", "Retirada em", "data_hora", True, None),
                   ("devolvida_em", "Devolvida em", "data_hora", False, None),
                   ("observacoes", "Observações", "texto", False, 200)],
        "inicio": "retirada_em", "fim": "devolvida_em",
        "situacoes": ("Emprestada", "Devolvida"),
        "acao": ("Registrar devolução", "Devolução", None),
        # a mesma chave não pode ser emprestada de novo antes de ser devolvida
        "unico_em_aberto": "chave",
        "colunas": ["chave", "retirada_por", "unidade", "retirada_em", "devolvida_em"],
        "nome_auditoria": "retirada_por",
    },
    "ocorrencias": {
        "titulo": "Ocorrências", "singular": "Ocorrência", "prefixo": "OCO",
        "campos": [("data_hora", "Data/hora da ocorrência", "data_hora", True, None),
                   ("tipo", "Tipo de ocorrência", "lista", True, TIPOS_OCORRENCIA),
                   ("unidade", "Unidade (apto/bloco)", "texto", False, 20),
                   ("envolvidos", "Pessoas envolvidas", "texto", False, 100),
                   ("descricao", "Descrição", "texto", True, 300),
                   ("providencia", "Providência tomada", "texto", False, 200),
                   ("resolvida_em", "Resolvida em", "data_hora", False, None)],
        "inicio": "data_hora", "fim": "resolvida_em",
        "situacoes": ("Aberta", "Resolvida"),
        "acao": ("Marcar como resolvida", "Resolução", None),
        "colunas": ["data_hora", "tipo", "unidade", "descricao", "resolvida_em"],
        "nome_auditoria": "tipo",
    },
    "autorizados": {
        "titulo": "Visitantes autorizados", "singular": "Autorização de visitante",
        "prefixo": "AUT",
        "campos": [("nome", "Nome do visitante", "nome", True, None),
                   ("cpf", "CPF do visitante", "cpf", True, None),
                   ("morador", "Morador que autoriza", "nome", True, None),
                   ("unidade", "Unidade (apto/bloco)", "texto", True, 20),
                   ("valido_ate", "Válida até (vazio = sem prazo)", "data", False, None),
                   ("observacoes", "Observações", "texto", False, 200)],
        # situação pela data de validade: "Válida" ou "Vencida"
        "validade": "valido_ate", "situacoes": ("Válida", "Vencida"),
        "acao": None,
        "colunas": ["nome", "cpf", "morador", "unidade", "valido_ate"],
        "nome_auditoria": "nome",
    },
}

# Limites de tamanho
MAX_NOME = 60
MAX_EMPRESA = 60
MAX_MODELO = 30
MAX_COR = 20
MAX_OBSERVACOES = 200

# Expressões regulares
# Nome: só letras (com acentos) separadas por espaço, hífen ou apóstrofo.
PADRAO_NOME = re.compile(r"^[A-Za-zÀ-ÖØ-öø-ÿ]+(?:[ '\-][A-Za-zÀ-ÖØ-öø-ÿ]+)*$")
CARACTERES_INVALIDOS_NOME = re.compile(r"[^A-Za-zÀ-ÖØ-öø-ÿ '\-]")
# Placa: antiga (ABC1234) ou Mercosul (ABC1D23), sem hífen.
PADRAO_PLACA = re.compile(r"^[A-Z]{3}[0-9][A-Z0-9][0-9]{2}$")

# Máscaras de digitação ('#' = um número; os outros símbolos são colocados sozinhos)
MASCARA_DATA_HORA = ("##/##/#### ##:##", 12)
MASCARA_DATA = ("##/##/####", 8)
MASCARA_CPF = ("###.###.###-##", 11)
MASCARA_HORA = ("##:##", 4)

# Configurações padrão (salvas em configuracoes.json)
CONFIG_PADRAO = {
    "tema": "claro",
    "tempo_max_horas": 4,
    "alerta_ativo": True,
    "mostrar_motivo": True,
    "mostrar_veiculo": True,
    "mostrar_cpf": False,
    "proximo_id": 1,
    "exemplos_perguntado": False,
}

TEXTO_SITUACAO = {"Dentro": "● Dentro", "Saiu": "○ Saiu"}
TEXTO_ALERTA = "⚠ Excedido"

# Colunas da tabela principal:
# (identificador, título, largura, largura mínima, alinhamento, estica?)
COLUNAS_TABELA = [
    ("ID",          "ID",             48,  44, "center", False),
    ("Nome",        "Nome",          190, 140, "w",      True),
    ("CPF",         "CPF",           110, 100, "center", False),
    ("Tipo",        "Tipo",          130, 100, "center", False),
    ("Entrada",     "Entrada",       118, 112, "center", False),
    ("Saida",       "Saída",         118, 112, "center", False),
    ("Permanencia", "Permanência",   150, 120, "w",      False),
    ("Situacao",    "Situação",      100,  95, "center", False),
    ("Motivo",      "Motivo",         95,  80, "center", False),
    ("Veiculo",     "Veículo",        85,  75, "center", False),
]

# ---------------------------------------------------------------------
# Temas de cores (claro e escuro)
# ---------------------------------------------------------------------
PALETAS = {
    # Base grafite/pedra com laranja como cor principal
    # (as chaves "azul"/"azul_h" guardam a cor principal do tema)
    "claro": {
        "fundo": "#F5F5F4", "card": "#FFFFFF", "borda": "#E7E5E4",
        "texto": "#1C1917", "suave": "#78716C", "campo": "#FAFAF9",
        "titulo": "#C2410C", "cabecalho": "#1F2328",
        "cabecalho_escuro": "#111317", "cabecalho_texto": "#D6D3D1",
        "selecao": "#FFEDD5", "aba": "#E7E5E4",
        "azul": "#C2410C", "azul_h": "#9A3412",
        "verde": "#15803D", "verde_h": "#166534",
        "vermelho": "#DC2626", "vermelho_h": "#B91C1C",
        "amarelo": "#EAB308", "amarelo_h": "#CA8A04",
        "cinza": "#E7E5E4", "cinza_h": "#D6D3D1",
        "branco": "#FFFFFF", "escuro": "#1C1917",
        "dentro_bg": "#F0FDF4", "dentro_fg": "#166534",
        "saiu_bg": "#FAFAF9", "saiu_fg": "#57534E",
        "alerta_bg": "#FEF2F2", "alerta_fg": "#B91C1C",
    },
    "escuro": {
        "fundo": "#0F1012", "card": "#1A1C1F", "borda": "#2C2F33",
        "texto": "#ECEAE8", "suave": "#A8A29E", "campo": "#222428",
        "titulo": "#FB923C", "cabecalho": "#08090A",
        "cabecalho_escuro": "#1F2226", "cabecalho_texto": "#D6D3D1",
        "selecao": "#7C2D12", "aba": "#222428",
        "azul": "#EA580C", "azul_h": "#C2410C",
        "verde": "#16A34A", "verde_h": "#15803D",
        "vermelho": "#E11D48", "vermelho_h": "#BE123C",
        "amarelo": "#EAB308", "amarelo_h": "#CA8A04",
        "cinza": "#2C2F33", "cinza_h": "#3A3E44",
        "branco": "#FFFFFF", "escuro": "#1C1917",
        "dentro_bg": "#0F2A1A", "dentro_fg": "#86EFAC",
        "saiu_bg": "#1A1C1F", "saiu_fg": "#A8A29E",
        "alerta_bg": "#3B1219", "alerta_fg": "#FDA4AF",
    },
}

# Estilos de botão: (cor de fundo, cor ao passar o mouse, cor do texto)
ESTILOS_BOTAO = {
    "azul": ("azul", "azul_h", "branco"),
    "verde": ("verde", "verde_h", "branco"),
    "vermelho": ("vermelho", "vermelho_h", "branco"),
    "amarelo": ("amarelo", "amarelo_h", "escuro"),
    "cinza": ("cinza", "cinza_h", "texto"),
}

FONTE = "Segoe UI"
