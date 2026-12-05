"""
Testes automatizados do núcleo (sem interface gráfica).

Execute na pasta do projeto:
    python -m unittest discover -s testes -t . -v

Os testes de arquivos usam uma pasta temporária: a pasta dados/ real
nunca é lida nem alterada.
"""

import os
import shutil
import sqlite3
import tempfile
import unittest
from datetime import date, datetime, time
from unittest import mock

from nucleo.constantes import CONFIG_PADRAO
from nucleo.estado import S, config, registros
from nucleo import (
    autenticacao, banco, calculos, consultas, exportacao, modulos, operacoes, persistencia,
    privacidade, validacoes)

AGORA = datetime(2026, 10, 29, 18, 0)
HOJE = AGORA.date()


def registro(**campos):
    """Registro completo e válido (todos os obrigatórios), sobrescrito por 'campos'."""
    base = {"id": 1, "nome": "Ana Lima", "tipo": "Visitante", "motivo": "Visita",
            "entrada": "29/10/2026 10:00", "saida": "", "telefone": "(31) 3333-4444",
            "empresa": "", "visitado": "Carla Mendes", "observacoes": "", "placa": "",
            "modelo": "", "cor": "", "cpf": "111.444.777-35"}
    base.update(campos)
    return base


def dados_formulario(**campos):
    dados = registro(**campos)
    del dados["id"]
    return dados


class BaseTeste(unittest.TestCase):
    """Zera o estado compartilhado antes de cada teste."""

    def setUp(self):
        registros.clear()
        config.clear()
        config.update(CONFIG_PADRAO)
        S.proximo_id = 1
        S.falha_historico = False


class BaseArquivos(BaseTeste):
    """Redireciona a pasta de dados para uma pasta temporária."""

    def setUp(self):
        super().setUp()
        self.pasta = tempfile.mkdtemp()
        for alvo in ("nucleo.utilitarios.PASTA_DADOS", "nucleo.exportacao.PASTA_DADOS"):
            patch = mock.patch(alvo, self.pasta)
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(shutil.rmtree, self.pasta, ignore_errors=True)

    def arquivo(self, nome):
        return os.path.join(self.pasta, nome)

    def escrever(self, nome, texto, codificacao="utf-8-sig"):
        with open(self.arquivo(nome), "w", encoding=codificacao, newline="") as f:
            f.write(texto)

    def ler(self, nome):
        with open(self.arquivo(nome), encoding="utf-8-sig") as f:
            return f.read()


# ======================================================================
# VALIDAÇÕES
# ======================================================================
class TesteValidacaoDatas(BaseTeste):
    def test_entrada_futura_recusada(self):
        self.assertFalse(validacoes.validar_datas("30/10/2026 08:00", "", AGORA)[0])

    def test_entrada_antes_de_2000_recusada(self):
        self.assertFalse(validacoes.validar_datas("31/12/1999 10:00", "", AGORA)[0])

    def test_saida_futura_recusada(self):
        ok, campo, _, _ = validacoes.validar_datas("29/10/2026 08:00", "30/10/2026 08:00", AGORA)
        self.assertEqual((ok, campo), (False, "saida"))

    def test_saida_antes_da_entrada_recusada(self):
        ok, campo, _, _ = validacoes.validar_datas("29/10/2026 10:00", "29/10/2026 09:59", AGORA)
        self.assertEqual((ok, campo), (False, "saida"))

    def test_saida_igual_a_entrada_aceita(self):
        self.assertTrue(validacoes.validar_datas("29/10/2026 10:00", "29/10/2026 10:00", AGORA)[0])

    def test_data_inexistente_recusada(self):
        self.assertFalse(validacoes.validar_datas("30/02/2026 10:00", "", AGORA)[0])

    def test_entrada_obrigatoria(self):
        self.assertEqual(validacoes.validar_datas("", "", AGORA)[1], "entrada")


class TesteValidacaoCampos(BaseTeste):
    def validar(self, **campos):
        return validacoes.validar_dados(dados_formulario(**campos), AGORA)

    def test_normalizacao(self):
        dados, erro = self.validar(nome=" Ana   Souza ", entrada="1/10/2026 9:05",
                                   placa="abc-1234", modelo="Gol", cor="Prata",
                                   telefone="31987654321")
        self.assertIsNone(erro)
        self.assertEqual(dados["nome"], "Ana Souza")
        self.assertEqual(dados["entrada"], "01/10/2026 09:05")
        self.assertEqual(dados["placa"], "ABC1234")
        self.assertEqual(dados["telefone"], "(31) 98765-4321")

    def test_nomes(self):
        self.assertEqual(self.validar(nome="")[1][0], "nome")
        self.assertEqual(self.validar(nome="A")[1][0], "nome")
        self.assertEqual(self.validar(nome="Ana2")[1][0], "nome")
        self.assertEqual(self.validar(nome="A" * 61)[1][0], "nome")
        self.assertIsNone(self.validar(nome="Ana D'Ávila-Souza")[1])

    def test_tipo_e_motivo(self):
        self.assertEqual(self.validar(tipo="Gerente")[1][0], "tipo")
        self.assertEqual(self.validar(motivo="Passeio")[1][0], "motivo")
        self.assertEqual(self.validar(motivo="")[1][0], "motivo")       # obrigatório

    def test_situacao_durante_a_digitacao(self):
        casos = [("cpf", "", "vazio"), ("cpf", "129.059", "incompleto"),
                 ("cpf", "129.059.516-05", "ok"), ("cpf", "129.059.516-06", "erro"),
                 ("telefone", "(3", "incompleto"), ("telefone", "(23) 9", "erro"),
                 ("telefone", "(37) 9881-9991", "erro"),
                 ("telefone", "(37) 99881-9991", "ok"),
                 ("telefone", "(31) 3333-4444", "ok")]
        for chave, texto, esperado in casos:
            with self.subTest(texto=texto):
                self.assertEqual(validacoes.situacao_digitacao(chave, texto)[0], esperado)
        self.assertEqual(validacoes.situacao_digitacao("cpf", "129", True)[0], "erro")

    def test_telefone(self):
        self.assertEqual(validacoes.validar_telefone("3133334444"), (True, "(31) 3333-4444"))
        self.assertEqual(validacoes.validar_telefone(""), (True, ""))
        self.assertFalse(validacoes.validar_telefone("319876543")[0])      # 9 dígitos
        self.assertFalse(validacoes.validar_telefone("31887654321")[0])    # celular sem 9
        self.assertFalse(validacoes.validar_telefone("0198765432")[0])     # DDD 01
        self.assertFalse(validacoes.validar_telefone("23987654321")[0])    # DDD 23 não existe

    def test_placa_e_cor(self):
        veiculo = {"modelo": "Onix", "cor": "Prata"}
        self.assertIsNone(self.validar(placa="ABC1D23", **veiculo)[1])
        self.assertEqual(self.validar(placa="AB12345", **veiculo)[1][0], "placa")
        self.assertEqual(self.validar(placa="ABC1234", modelo="Gol", cor="Azul2")[1][0],
                         "cor")

    def test_campos_sempre_obrigatorios(self):
        for campo in ("nome", "cpf", "telefone", "motivo", "entrada"):
            with self.subTest(campo=campo):
                self.assertEqual(self.validar(**{campo: ""})[1][0], campo)
        self.assertEqual(self.validar(tipo="")[1][0], "tipo")

    def test_obrigatorios_conforme_o_tipo(self):
        # Empresa: obrigatória para Entregador e Funcionário
        self.assertEqual(self.validar(tipo="Entregador", empresa="")[1][0], "empresa")
        self.assertEqual(self.validar(tipo="Funcionário", empresa="", visitado="")[1][0],
                         "empresa")
        self.assertIsNone(self.validar(tipo="Funcionário", empresa="Limpa Fácil",
                                       visitado="")[1])
        # Pessoa visitada: obrigatória para Visitante e Entregador
        self.assertEqual(self.validar(visitado="")[1][0], "visitado")
        self.assertEqual(self.validar(tipo="Entregador", empresa="Correios",
                                      visitado="")[1][0], "visitado")
        # Morador: nem empresa nem pessoa visitada
        self.assertIsNone(self.validar(tipo="Morador", motivo="Moradia", visitado="")[1])
        self.assertTrue(validacoes.eh_obrigatorio("empresa", "Entregador"))
        self.assertFalse(validacoes.eh_obrigatorio("empresa", "Visitante"))
        self.assertFalse(validacoes.eh_obrigatorio("saida", "Visitante"))

    def test_registro_de_veiculo(self):
        """Placa opcional; com placa, modelo e cor são obrigatórios (e vice-versa)."""
        self.assertIsNone(self.validar()[1])                            # sem veículo
        self.assertEqual(self.validar(placa="ABC1234")[1][0], "modelo")
        self.assertEqual(self.validar(placa="ABC1234", modelo="Gol")[1][0], "cor")
        self.assertEqual(self.validar(modelo="Gol", cor="Preto")[1][0], "placa")

    def test_cpf(self):
        # CPF válido (dígitos verificadores corretos), em vários formatos de entrada
        self.assertEqual(validacoes.validar_cpf("111.444.777-35"),
                         (True, "111.444.777-35"))
        self.assertEqual(validacoes.validar_cpf("11144477735"), (True, "111.444.777-35"))
        self.assertEqual(validacoes.validar_cpf(""), (True, ""))
        self.assertFalse(validacoes.validar_cpf("111.444.777-30")[0])     # dígito errado
        self.assertFalse(validacoes.validar_cpf("111.444.777")[0])       # incompleto
        self.assertFalse(validacoes.validar_cpf("111.111.111-11")[0])    # todos iguais
        dados, erro = self.validar(cpf="111.444.777-35")
        self.assertIsNone(erro)
        self.assertEqual(dados["cpf"], "111.444.777-35")
        self.assertEqual(self.validar(cpf="123.456.789-00")[1][0], "cpf")

    def test_limites_de_tamanho(self):
        self.assertEqual(self.validar(empresa="x" * 61)[1][0], "empresa")
        self.assertEqual(self.validar(placa="ABC1234", modelo="x" * 31, cor="Azul")[1][0],
                         "modelo")
        self.assertEqual(self.validar(observacoes="x" * 201)[1][0], "observacoes")

    def test_texto_que_vira_formula_recusado(self):
        for valor in ("=HYPERLINK(\"http://x\")", "+1", "-2", "@SOMA(A1)"):
            with self.subTest(valor=valor):
                self.assertEqual(self.validar(observacoes=valor)[1][0], "observacoes")
        self.assertEqual(self.validar(empresa="=1+1")[1][0], "empresa")
        self.assertIsNone(self.validar(observacoes="Entrega - caixa grande")[1])

    def test_segunda_entrada_sem_saida_bloqueada(self):
        registros.append(registro(id=1, nome="Ana Lima", cpf="111.444.777-35"))
        # mesma pessoa (mesmo CPF), ainda dentro: bloqueia
        self.assertEqual(validacoes.entrada_em_aberto(registro(nome="Ana L Lima"))["id"], 1)
        # editando o próprio registro: permitido
        self.assertIsNone(validacoes.entrada_em_aberto(registro(), ignorar_id=1))
        # outra pessoa, ou entrada já com saída (registro retroativo): permitido
        self.assertIsNone(validacoes.entrada_em_aberto(registro(cpf="529.982.247-25")))
        self.assertIsNone(validacoes.entrada_em_aberto(registro(saida="29/10/2026 11:00")))
        # depois que a primeira entrada tem saída, uma nova entrada é aceita
        registros[0]["saida"] = "29/10/2026 11:00"
        self.assertIsNone(validacoes.entrada_em_aberto(registro()))
        # registro antigo sem CPF: compara pelo nome
        registros.append(registro(id=2, nome="Bia Souza", cpf=""))
        self.assertEqual(validacoes.entrada_em_aberto(registro(nome="BIA SOUZA"))["id"], 2)

    def test_duplicidade(self):
        registros.append(registro(id=1, nome="Ana Lima"))
        self.assertTrue(validacoes.existe_duplicado(registro(nome="ANA LIMA")))
        self.assertFalse(validacoes.existe_duplicado(registro(nome="Ana Lima"), ignorar_id=1))
        self.assertFalse(validacoes.existe_duplicado(registro(entrada="29/10/2026 10:01")))


# ======================================================================
# CÁLCULOS
# ======================================================================
class TesteCalculos(BaseTeste):
    def test_permanencia(self):
        self.assertEqual(calculos.calcular_permanencia(
            registro(entrada="29/10/2026 09:30", saida="29/10/2026 11:05")), "01h 35min")
        self.assertEqual(calculos.calcular_permanencia(registro(entrada="29/10/2026 14:00"),
                                                       AGORA), "Em andamento — 04h 00min")
        self.assertEqual(calculos.calcular_permanencia(registro(entrada="29/10/2026 19:00"),
                                                       AGORA), "Em andamento")

    def test_alerta_compara_minutos_inteiros(self):
        dentro = registro(entrada="29/10/2026 14:00")
        self.assertFalse(calculos.excedeu_limite(dentro, AGORA))
        self.assertFalse(calculos.excedeu_limite(dentro, AGORA.replace(second=59)))
        self.assertTrue(calculos.excedeu_limite(registro(entrada="29/10/2026 13:59"), AGORA))

    def test_alerta_desligado_e_quem_saiu(self):
        antigo = registro(entrada="29/10/2026 08:00")
        config["alerta_ativo"] = False
        self.assertFalse(calculos.excedeu_limite(antigo, AGORA))
        config["alerta_ativo"] = True
        self.assertTrue(calculos.excedeu_limite(antigo, AGORA))
        self.assertFalse(calculos.excedeu_limite(registro(entrada="29/10/2026 08:00",
                                                          saida="29/10/2026 17:00"), AGORA))

    def test_filtro_de_situacao(self):
        excedido = registro(entrada="29/10/2026 08:00")
        no_prazo = registro(entrada="29/10/2026 17:00")
        self.assertTrue(calculos.situacao_confere(excedido, "Dentro", AGORA))
        self.assertTrue(calculos.situacao_confere(excedido, "Excedido", AGORA))
        self.assertFalse(calculos.situacao_confere(excedido, "No prazo", AGORA))
        self.assertTrue(calculos.situacao_confere(no_prazo, "No prazo", AGORA))


# ======================================================================
# CONSULTAS
# ======================================================================
class TesteConsultas(BaseTeste):
    def setUp(self):
        super().setUp()
        self.lista = [
            registro(id=7, nome="João Silva", telefone="(31) 98765-4321", placa="ABC1234",
                     modelo="Gol", cor="Prata", observacoes="segredo"),
            registro(id=8, nome="Maria", tipo="Entregador", empresa="Rápido Express",
                     motivo="Entrega", entrada="28/10/2026 10:00", saida="28/10/2026 11:00"),
            registro(id=9, nome="Paulo", entrada="19/10/2026 10:00", saida="19/10/2026 11:00"),
        ]

    def ids(self, **criterios):
        c = consultas.criterios_padrao()
        c.update(criterios)
        return [r["id"] for r in consultas.filtrar_registros(self.lista, c, HOJE)]

    def test_pesquisa(self):
        self.assertEqual(self.ids(texto="joao"), [7])
        self.assertEqual(self.ids(texto="007"), [7])
        self.assertEqual(self.ids(texto="98765"), [7])
        self.assertEqual(self.ids(texto="abc-1234"), [7])
        self.assertEqual(self.ids(texto="segredo"), [])        # observações não entram

    def test_filtros_combinados(self):
        self.assertEqual(self.ids(tipo="Entregador", situacao="Saiu"), [8])
        self.assertEqual(self.ids(motivo="Entrega", empresa="rapido"), [8])

    def test_periodos(self):
        self.assertEqual(self.ids(periodo="Hoje"), [7])
        self.assertEqual(self.ids(periodo="Ontem"), [8])
        self.assertEqual(self.ids(periodo="Últimos 7 dias"), [7, 8])
        self.assertEqual(self.ids(periodo="Período personalizado",
                                  data_ini=date(2026, 10, 19), data_fim=None), [7, 8, 9])
        self.assertEqual(consultas.intervalo_periodo("Últimos 7 dias", HOJE),
                         (date(2026, 10, 23), HOJE))

    def test_filtro_por_horario_de_entrada(self):
        self.lista.append(registro(id=10, entrada="27/10/2026 23:30"))
        self.lista.append(registro(id=11, entrada="27/10/2026 07:15"))
        self.assertEqual(self.ids(hora_ini=time(10, 0), hora_fim=time(10, 0)), [7, 8, 9])
        self.assertEqual(self.ids(hora_ini=time(7, 0), hora_fim=time(9, 59)), [11])
        self.assertEqual(self.ids(hora_ini=time(23, 0)), [10])
        self.assertEqual(self.ids(hora_fim=time(8, 0)), [11])
        # 22:00 até 06:00 atravessa a meia-noite
        self.assertEqual(self.ids(hora_ini=time(22, 0), hora_fim=time(6, 0)), [10])

    def test_filtro_por_empresa_e_veiculo(self):
        self.assertEqual(self.ids(empresa="EXPRESS"), [8])
        self.assertEqual(self.ids(veiculo="Com veículo"), [7])
        self.assertEqual(self.ids(veiculo="Sem veículo"), [8, 9])

    def test_indicadores(self):
        self.lista.append(registro(id=10, tipo="Funcionário"))
        ind = consultas.calcular_indicadores(self.lista, HOJE)
        self.assertEqual((ind["total"], ind["dentro"], ind["saiu"]), (4, 2, 2))
        self.assertEqual((ind["entradas_hoje"], ind["visitantes"], ind["funcionarios"]),
                         (2, 1, 1))
        self.assertEqual(ind["veiculos"], 1)          # João (placa ABC1234) está no local

    def test_indicadores_dentro_por_tipo_somam_o_total_dentro(self):
        """A linha 'quem está dentro' do painel conta todos os tipos (inclusive entregador)."""
        for numero, tipo in enumerate(["Entregador", "Morador", "Prestador de serviço"], 20):
            self.lista.append(registro(id=numero, tipo=tipo))
        ind = consultas.calcular_indicadores(self.lista, HOJE)
        por_tipo = ("visitantes", "funcionarios", "prestadores", "moradores", "entregadores")
        self.assertEqual(ind["entregadores"], 1)
        self.assertEqual(sum(ind[chave] for chave in por_tipo), ind["dentro"])

    def test_ordenacao_por_entrada_e_cronologica(self):
        ordem = sorted(self.lista, key=lambda r: consultas.chave_ordenacao(r, "Entrada"))
        self.assertEqual([r["id"] for r in ordem], [9, 8, 7])


# ======================================================================
# EXPORTAÇÃO
# ======================================================================
class TesteExportacao(BaseArquivos):
    def test_protecao_de_formula(self):
        self.assertEqual(exportacao.proteger_excel("=1+1"), "'=1+1")
        self.assertEqual(exportacao.proteger_excel("Texto"), "Texto")
        self.assertEqual(exportacao.proteger_excel(5), "5")

    def test_arquivos_do_sistema_protegidos(self):
        for nome in ("portaria.db", "portaria.db-journal", "registros.csv", "REGISTROS.CSV",
                     "historico.csv", "configuracoes.json", "registros_backup.csv",
                     "registros_original_1.csv", "registros_importado_20261129_1000.csv",
                     "registros.csv.tmp", "portaria.lock", "usuarios.db"):
            with self.subTest(nome=nome):
                self.assertTrue(exportacao.eh_arquivo_do_sistema(self.arquivo(nome)))
        self.assertFalse(exportacao.eh_arquivo_do_sistema(self.arquivo("relatorio.csv")))

    def test_situacao_exportada_igual_a_tela(self):
        _, linhas = exportacao.linhas_exportacao_registros(
            [registro(entrada="29/10/2026 08:00"), registro(entrada="29/10/2026 17:00"),
             registro(saida="29/10/2026 11:00")], AGORA)
        self.assertEqual([l[6] for l in linhas], ["Excedido", "Dentro", "Saiu"])

    def test_gravacao_do_csv(self):
        destino = self.arquivo("saida.csv")
        ok, _ = exportacao.exportar_csv(destino, ["A", "B"], [["=x", "ção"]])
        self.assertTrue(ok)
        self.assertEqual(self.ler("saida.csv").splitlines(), ["A;B", "'=x;ção"])


# ======================================================================
# PERSISTÊNCIA E OPERAÇÕES
# ======================================================================
class TestePersistencia(BaseArquivos):
    CABECALHO = ("ID;Nome;Tipo de acesso;Entrada;Saída;Telefone;Empresa;"
                 "Pessoa visitada;Motivo;Observações;Placa;Modelo;Cor\n")

    def cadastrar(self, **campos):
        ok, novo = operacoes.operacao_cadastrar(dados_formulario(**campos))
        self.assertTrue(ok)
        return novo

    def recarregar(self):
        registros.clear()
        return persistencia.carregar_registros()

    def importados(self, prefixo):
        return [n for n in os.listdir(self.pasta) if n.startswith(prefixo + "_importado_")]

    def test_cadastro_grava_no_banco_e_recarrega(self):
        novo = self.cadastrar(nome="Ana Lima", placa="ABC1234", modelo="Gol", cor="Prata")
        self.assertEqual(novo["id"], 1)
        self.assertTrue(os.path.exists(self.arquivo("portaria.db")))
        self.assertEqual(self.recarregar(), [])
        self.assertEqual((registros[0]["nome"], registros[0]["placa"]), ("Ana Lima", "ABC1234"))
        evento = persistencia.ler_historico()[0]
        self.assertEqual((evento["operacao"], evento["acao"]), ("Create", "Cadastro"))

    def test_cpf_persiste_apos_recarregar(self):
        self.cadastrar(nome="Ana Lima", cpf="529.982.247-25")
        self.recarregar()
        self.assertEqual(registros[0]["cpf"], "529.982.247-25")

    def test_csv_antigo_e_importado_para_o_banco(self):
        """Um registros.csv da versão 3.x (sem CPF) é importado e guardado, não apagado."""
        self.escrever("registros.csv", self.CABECALHO +
                      "1;Ana Lima;Visitante;01/10/2026 09:00;;;;;;;;;\n")
        avisos = self.recarregar()
        self.assertEqual(registros[0]["cpf"], "")
        self.assertIn("importados para o banco", " ".join(avisos))
        self.assertFalse(os.path.exists(self.arquivo("registros.csv")))
        self.assertEqual(len(self.importados("registros")), 1)
        # Na próxima execução os dados vêm do banco (sem importar de novo)
        self.assertEqual(self.recarregar(), [])
        self.assertEqual(registros[0]["nome"], "Ana Lima")

    def test_csv_nao_e_reimportado_com_banco_preenchido(self):
        self.cadastrar(nome="Ana Lima")
        self.escrever("registros.csv", self.CABECALHO +
                      "9;Outra Pessoa;Visitante;01/10/2026 09:00;;;;;;;;;\n")
        self.recarregar()
        self.assertEqual([r["nome"] for r in registros], ["Ana Lima"])

    def test_falha_ao_gravar_desfaz_na_memoria(self):
        self.cadastrar(nome="Ana Lima")
        with mock.patch("nucleo.persistencia.conectar",
                        side_effect=sqlite3.OperationalError("bloqueado")):
            ok, erro = operacoes.operacao_cadastrar(dados_formulario(nome="Outra Pessoa"))
        self.assertFalse(ok)
        self.assertEqual(len(registros), 1)
        self.assertEqual(S.proximo_id, 2)
        self.recarregar()
        self.assertEqual(len(registros), 1)          # o banco continua como estava

    def test_registrar_saida(self):
        novo = self.cadastrar(entrada="29/10/2026 10:00")
        ok, _ = operacoes.operacao_registrar_saida(novo["id"], "29/10/2026 09:00")
        self.assertFalse(ok)                                  # antes da entrada
        self.assertTrue(operacoes.operacao_registrar_saida(novo["id"], "29/10/2026 11:00")[0])
        self.assertEqual(operacoes.operacao_registrar_saida(novo["id"], "29/10/2026 12:00"),
                         (False, "JA_TEM_SAIDA"))
        self.recarregar()
        self.assertEqual(registros[0]["saida"], "29/10/2026 11:00")
        self.assertEqual(persistencia.ler_historico()[0]["operacao"], "Update")

    def test_auditoria_registra_as_quatro_operacoes_crud(self):
        novo = self.cadastrar()
        operacoes.operacao_consultar(novo["id"])
        operacoes.operacao_editar(novo["id"], dados_formulario(empresa="Loja X"))
        operacoes.operacao_excluir([novo["id"]])
        eventos = list(reversed(persistencia.ler_historico()))
        self.assertEqual([e["operacao"] for e in eventos],
                         ["Create", "Read", "Update", "Delete"])
        self.assertEqual([e["acao"] for e in eventos],
                         ["Cadastro", "Consulta", "Edição", "Exclusão"])
        self.assertIn("Campos alterados: Empresa", eventos[2]["descricao"])

    def test_historico_csv_antigo_importado_so_com_crud(self):
        self.escrever("historico.csv",
                      "Data/Hora;Ação;ID;Nome;Descrição\n"
                      "01/10/2026 09:00:00;Cadastro;1;Ana Lima;Entrada registrada\n"
                      "01/10/2026 09:05:00;Exportação;;;Todos os registros\n"
                      "01/10/2026 09:06:00;Configuração;;;Tema alterado\n")
        self.recarregar()
        eventos = persistencia.ler_historico()
        self.assertEqual([(e["operacao"], e["acao"]) for e in eventos],
                         [("Create", "Cadastro")])
        self.assertEqual(len(self.importados("historico")), 1)

    def test_id_nao_reaproveitado_mesmo_sem_configuracoes(self):
        self.cadastrar()
        segundo = self.cadastrar()
        operacoes.operacao_excluir([segundo["id"]])
        os.remove(self.arquivo("configuracoes.json"))
        persistencia.carregar_configuracoes()
        self.recarregar()
        self.assertEqual(self.cadastrar()["id"], 3)

    def test_tipo_sem_acento_e_corrigido_na_importacao(self):
        self.escrever("registros.csv", self.CABECALHO +
                      "1;Ana Lima;funcionario;01/10/2026 09:00;;;;;;;;;\n")
        self.recarregar()
        self.assertEqual(registros[0]["tipo"], "Funcionário")

    def test_linha_invalida_ignorada_e_original_preservado(self):
        self.escrever("registros.csv", self.CABECALHO +
                      "1;Ana Lima;Gerente;01/10/2026 09:00;;;;;;;;;\n"
                      "2;Bia Souza;Visitante;01/10/2026 09:00;;;;;;;;;\n")
        avisos = self.recarregar()
        self.assertEqual([r["id"] for r in registros], [2])
        self.assertTrue(any("Linha 2" in a for a in avisos))
        self.assertEqual(len(self.importados("registros")), 1)

    def test_importacao_de_formato_antigo(self):
        self.escrever("registros.csv", "Ana Lima;Visitante;1/10/2026 9:00;01/10/2026 10:00\n",
                      "cp1252")
        self.recarregar()
        self.assertEqual(registros[0]["id"], 1)
        self.assertEqual(registros[0]["entrada"], "01/10/2026 09:00")

    def test_ids_repetidos_recebem_novo_id(self):
        linha = "5;Ana Lima;Visitante;01/10/2026 09:00;;;;;;;;;\n"
        self.escrever("registros.csv", self.CABECALHO + linha + linha)
        self.recarregar()
        self.assertEqual(sorted(r["id"] for r in registros), [5, 6])

    def test_banco_antigo_de_usuarios_e_aproveitado(self):
        """O usuarios.db da versão 3.x vira o portaria.db, sem perder os usuários."""
        conexao = sqlite3.connect(self.arquivo("usuarios.db"))
        conexao.execute("CREATE TABLE usuarios (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                        "usuario TEXT UNIQUE NOT NULL, sal TEXT NOT NULL, "
                        "senha_hash TEXT NOT NULL, deve_trocar_senha INTEGER NOT NULL "
                        "DEFAULT 0)")
        conexao.execute("INSERT INTO usuarios (usuario, sal, senha_hash) "
                        "VALUES ('porteiro', 'aa', 'bb')")
        conexao.commit()
        conexao.close()
        self.recarregar()
        self.assertFalse(os.path.exists(self.arquivo("usuarios.db")))
        conexao = sqlite3.connect(self.arquivo("portaria.db"))
        self.addCleanup(conexao.close)
        self.assertEqual(conexao.execute("SELECT usuario FROM usuarios").fetchall(),
                         [("porteiro",)])

    def test_configuracao_invalida_usa_padrao(self):
        self.escrever("configuracoes.json",
                      '{"tema": "roxo", "tempo_max_horas": 500, "alerta_ativo": "sim"}')
        persistencia.carregar_configuracoes()
        self.assertEqual(config, CONFIG_PADRAO)

    def test_falha_na_auditoria_e_sinalizada(self):
        with mock.patch("nucleo.persistencia.conectar",
                        side_effect=sqlite3.OperationalError("bloqueado")):
            self.assertFalse(persistencia.registrar_historico("Cadastro", 1, "Ana", "x"))
        self.assertTrue(S.falha_historico)

    def test_trava_impede_segunda_copia(self):
        self.assertTrue(persistencia.obter_trava())
        primeira = S.trava
        self.addCleanup(primeira.close)
        self.assertFalse(persistencia.obter_trava())
        self.assertIs(S.trava, primeira)


# ======================================================================
# AUTENTICAÇÃO (login)
# ======================================================================
class TesteAutenticacao(BaseArquivos):
    def test_usuario_padrao_criado_e_login_funciona(self):
        ok, erro = autenticacao.garantir_usuario_padrao()
        self.assertTrue(ok)
        self.assertEqual(erro, "")
        self.assertEqual(
            autenticacao.verificar_login(autenticacao.USUARIO_PADRAO,
                                         autenticacao.SENHA_PADRAO),
            (True, "", True))              # True no final: exige troca de senha

    def test_senha_errada_e_usuario_inexistente_recusados(self):
        autenticacao.garantir_usuario_padrao()
        self.assertEqual(autenticacao.verificar_login("admin", "senha_errada"),
                         (False, "", False))
        self.assertEqual(autenticacao.verificar_login("ninguem", "qualquer"),
                         (False, "", False))

    def test_garantir_usuario_padrao_e_idempotente(self):
        """Chamar duas vezes não deve duplicar nem quebrar o usuário padrão."""
        autenticacao.garantir_usuario_padrao()
        ok, erro = autenticacao.garantir_usuario_padrao()
        self.assertTrue(ok)
        self.assertEqual(
            autenticacao.verificar_login(autenticacao.USUARIO_PADRAO,
                                         autenticacao.SENHA_PADRAO),
            (True, "", True))

    def test_senha_padrao_exige_troca_e_trocar_senha_desliga_exigencia(self):
        autenticacao.garantir_usuario_padrao()
        usuario, senha_antiga = autenticacao.USUARIO_PADRAO, autenticacao.SENHA_PADRAO
        self.assertEqual(autenticacao.verificar_login(usuario, senha_antiga)[2], True)

        ok, erro = autenticacao.trocar_senha(usuario, "nova_senha_segura")
        self.assertTrue(ok)
        self.assertEqual(erro, "")

        # a senha antiga (padrão) não funciona mais...
        self.assertEqual(autenticacao.verificar_login(usuario, senha_antiga),
                         (False, "", False))
        # ...e a nova funciona, sem exigir nova troca
        self.assertEqual(autenticacao.verificar_login(usuario, "nova_senha_segura"),
                         (True, "", False))

    def test_senhas_iguais_geram_hashes_diferentes_por_usuario(self):
        """Sal aleatório por usuário: dois usuários com a mesma senha não têm o mesmo hash."""
        conexao = autenticacao._conectar()
        try:
            autenticacao._inserir_usuario(conexao, "usuario1", "mesma_senha")
            autenticacao._inserir_usuario(conexao, "usuario2", "mesma_senha")
            hash1 = conexao.execute(
                "SELECT senha_hash FROM usuarios WHERE usuario = ?", ("usuario1",)
            ).fetchone()[0]
            hash2 = conexao.execute(
                "SELECT senha_hash FROM usuarios WHERE usuario = ?", ("usuario2",)
            ).fetchone()[0]
        finally:
            conexao.close()
        self.assertNotEqual(hash1, hash2)

    def test_erro_de_banco_nao_lanca_excecao(self):
        """Se o arquivo do banco não puder ser aberto, as funções avisam em vez de travar."""
        with mock.patch("nucleo.autenticacao.sqlite3.connect",
                        side_effect=autenticacao.sqlite3.OperationalError("bloqueado")):
            ok, erro = autenticacao.garantir_usuario_padrao()
            self.assertFalse(ok)
            self.assertNotEqual(erro, "")
            ok, erro, deve_trocar_senha = autenticacao.verificar_login("admin", "admin123")
            self.assertFalse(ok)
            self.assertNotEqual(erro, "")
            self.assertFalse(deve_trocar_senha)

    def preparar_admin(self):
        """Usuário padrão com a senha já trocada (pode autorizar criações)."""
        autenticacao.garantir_usuario_padrao()
        autenticacao.trocar_senha(autenticacao.USUARIO_PADRAO, "senha_do_admin")

    def test_criar_usuario_autorizado_permite_login(self):
        self.preparar_admin()
        ok, mensagem = autenticacao.criar_usuario("porteiro.joao", "senha123",
                                                  "admin", "senha_do_admin")
        self.assertTrue(ok, mensagem)
        self.assertEqual(autenticacao.verificar_login("porteiro.joao", "senha123"),
                         (True, "", False))
        evento = persistencia.ler_historico()[0]
        self.assertEqual((evento["operacao"], evento["nome"]), ("Create", "porteiro.joao"))

    def test_criar_usuario_exige_autorizacao_valida(self):
        self.preparar_admin()
        ok, _ = autenticacao.criar_usuario("intruso", "senha123", "admin", "errada")
        self.assertFalse(ok)
        ok, _ = autenticacao.criar_usuario("intruso", "senha123", "ninguem", "x")
        self.assertFalse(ok)
        self.assertEqual(autenticacao.verificar_login("intruso", "senha123")[0], False)

    def test_senha_padrao_nao_autoriza_criacao(self):
        autenticacao.garantir_usuario_padrao()
        ok, _ = autenticacao.criar_usuario("novo", "senha123", autenticacao.USUARIO_PADRAO,
                                           autenticacao.SENHA_PADRAO)
        self.assertFalse(ok)

    def test_criar_usuario_recusa_dados_invalidos_e_repetidos(self):
        self.preparar_admin()
        for usuario, senha in [("ab", "senha123"), ("joão", "senha123"),
                               ("com espaco", "senha123"), ("valido", "123")]:
            ok, _ = autenticacao.criar_usuario(usuario, senha, "admin", "senha_do_admin")
            self.assertFalse(ok, usuario)
        # 'ADMIN' seria confundido com 'admin'
        ok, mensagem = autenticacao.criar_usuario("ADMIN", "senha123", "admin",
                                                  "senha_do_admin")
        self.assertFalse(ok)
        self.assertIn("Já existe", mensagem)


class TesteGerenciamentoUsuarios(BaseArquivos):
    def setUp(self):
        super().setUp()
        autenticacao.garantir_usuario_padrao()
        autenticacao.trocar_senha("admin", "senha_do_admin")

    def test_cadastrar_listar_e_entrar(self):
        ok, _ = autenticacao.cadastrar_usuario("porteiro", "porteiro123", "admin")
        self.assertTrue(ok)
        self.assertEqual([u["usuario"] for u in autenticacao.listar_usuarios()],
                         ["admin", "porteiro"])
        self.assertEqual(autenticacao.verificar_login("porteiro", "porteiro123"),
                         (True, "", False))
        evento = persistencia.ler_historico()[0]
        self.assertEqual((evento["operacao"], evento["id"]), ("Create", "USR-002"))
        self.assertFalse(autenticacao.cadastrar_usuario("PORTEIRO", "outra123", "admin")[0])

    def test_alterar_a_propria_senha(self):
        self.assertFalse(autenticacao.alterar_senha("admin", "errada", "nova_senha")[0])
        self.assertFalse(autenticacao.alterar_senha("admin", "senha_do_admin", "123")[0])
        self.assertTrue(autenticacao.alterar_senha("admin", "senha_do_admin", "nova_senha")[0])
        self.assertEqual(autenticacao.verificar_login("admin", "nova_senha"), (True, "", False))
        self.assertEqual(persistencia.ler_historico()[0]["operacao"], "Update")

    def test_redefinir_senha_obriga_troca_no_proximo_login(self):
        autenticacao.cadastrar_usuario("porteiro", "porteiro123", "admin")
        self.assertTrue(autenticacao.redefinir_senha("porteiro", "provisoria", "admin")[0])
        self.assertEqual(autenticacao.verificar_login("porteiro", "provisoria"),
                         (True, "", True))

    def test_troca_obrigatoria_nao_aceita_repetir_a_senha_provisoria(self):
        """A janela de troca obrigatória (1º acesso) usa alterar_senha: repetir a senha
        provisória (ou a padrão admin123) não pode desligar a exigência de troca."""
        autenticacao.cadastrar_usuario("porteiro", "porteiro123", "admin")
        autenticacao.redefinir_senha("porteiro", "provisoria", "admin")
        self.assertFalse(autenticacao.alterar_senha("porteiro", "provisoria", "provisoria")[0])
        self.assertEqual(autenticacao.verificar_login("porteiro", "provisoria"),
                         (True, "", True))
        self.assertTrue(autenticacao.alterar_senha("porteiro", "provisoria", "definitiva")[0])
        self.assertEqual(autenticacao.verificar_login("porteiro", "definitiva"),
                         (True, "", False))

    def test_renomear(self):
        autenticacao.cadastrar_usuario("porteiro", "porteiro123", "admin")
        self.assertFalse(autenticacao.renomear_usuario("porteiro", "ADMIN", "admin")[0])
        self.assertFalse(autenticacao.renomear_usuario("porteiro", "a b", "admin")[0])
        self.assertTrue(autenticacao.renomear_usuario("porteiro", "joao.porteiro", "admin")[0])
        self.assertEqual(autenticacao.verificar_login("joao.porteiro", "porteiro123")[0], True)

    def test_excluir_com_protecoes(self):
        self.assertFalse(autenticacao.excluir_usuario("admin", "admin")[0])    # a si mesmo
        autenticacao.cadastrar_usuario("porteiro", "porteiro123", "admin")
        self.assertTrue(autenticacao.excluir_usuario("porteiro", "admin")[0])
        self.assertEqual(autenticacao.verificar_login("porteiro", "porteiro123")[0], False)
        self.assertEqual(persistencia.ler_historico()[0]["operacao"], "Delete")
        # o último usuário não pode ser excluído (mesmo por "outra pessoa")
        self.assertFalse(autenticacao.excluir_usuario("admin", "ninguem")[0])


# ======================================================================
# MÓDULOS ADICIONAIS (encomendas, chaves, ocorrências, visitantes autorizados)
# ======================================================================
class TesteModulos(BaseArquivos):
    def validar(self, modulo, **campos):
        return modulos.validar_item(modulo, campos, agora_dt=AGORA)

    def cadastrar(self, modulo, **campos):
        dados, erro = self.validar(modulo, **campos)
        self.assertIsNone(erro)
        ok, item = modulos.cadastrar_item(modulo, dados)
        self.assertTrue(ok)
        return item

    def encomenda(self, **campos):
        base = {"destinatario": "Carla Mendes", "unidade": "Apto 101", "remetente": "Loja X",
                "recebida_em": "29/10/2026 09:00"}
        base.update(campos)
        return base

    def test_campos_obrigatorios_e_normalizacao(self):
        self.assertEqual(self.validar("encomendas", **self.encomenda(unidade=""))[1][0],
                         "unidade")
        self.assertEqual(self.validar("ocorrencias", data_hora="29/10/2026 10:00",
                                      tipo="Barulho")[1][0], "descricao")
        dados, erro = self.validar("autorizados", nome="Ana Lima", cpf="11144477735",
                                   morador="Carla Mendes", unidade="Apto 101",
                                   valido_ate="1/12/2026")
        self.assertIsNone(erro)
        self.assertEqual((dados["cpf"], dados["valido_ate"]), ("111.444.777-35", "01/12/2026"))

    def test_regras_semanticas(self):
        # retirada antes do recebimento, data futura e opção fora da lista
        self.assertEqual(self.validar("encomendas", **self.encomenda(
            retirada_em="29/10/2026 08:00"))[1][1], "Erro semântico")
        self.assertEqual(self.validar("encomendas", **self.encomenda(
            recebida_em="30/10/2026 08:00"))[1][1], "Erro semântico")
        self.assertEqual(self.validar("chaves", chave="Cozinha", retirada_por="Ana Lima",
                                      retirada_em="29/10/2026 08:00")[1][0], "chave")

    def test_crud_auditado_com_codigo_do_modulo(self):
        item = self.cadastrar("encomendas", **self.encomenda())
        self.assertEqual(modulos.codigo("encomendas", item["id"]), "ENC-001")
        modulos.consultar_item("encomendas", item["id"])
        dados = dict(item, observacoes="Caixa grande")
        modulos.editar_item("encomendas", item["id"], dados)
        modulos.excluir_item("encomendas", item["id"])
        self.assertEqual(modulos.listar("encomendas"), [])
        eventos = list(reversed(persistencia.ler_historico()))
        self.assertEqual([e["operacao"] for e in eventos],
                         ["Create", "Read", "Update", "Delete"])
        self.assertTrue(all(e["id"] == "ENC-001" for e in eventos))
        self.assertIn("Campos alterados: Observações", eventos[2]["descricao"])
        # IDs dos módulos não interferem no próximo ID dos registros da portaria
        self.assertEqual(persistencia.maior_id_historico(), 0)

    def test_acao_de_retirada(self):
        item = self.cadastrar("encomendas", **self.encomenda())
        self.assertEqual(modulos.situacao("encomendas", item), "Aguardando retirada")
        ok, item = modulos.registrar_acao("encomendas", item["id"], "Carla Mendes",
                                          agora="29/10/2026 12:00")
        self.assertTrue(ok)
        self.assertEqual((item["retirada_em"], item["retirada_por"]),
                         ("29/10/2026 12:00", "Carla Mendes"))
        self.assertEqual(modulos.situacao("encomendas", item), "Retirada")
        self.assertEqual(modulos.registrar_acao("encomendas", item["id"]),
                         (False, "JA_ENCERRADO"))
        self.assertEqual(persistencia.ler_historico()[0]["acao"], "Retirada")

    def test_chave_nao_pode_ser_emprestada_duas_vezes(self):
        chave = {"chave": "Academia", "retirada_por": "Ana Lima",
                 "retirada_em": "29/10/2026 08:00"}
        item = self.cadastrar("chaves", **chave)
        self.assertEqual(self.validar("chaves", **dict(chave, retirada_por="Bia Souza"))[1][0],
                         "chave")
        modulos.registrar_acao("chaves", item["id"], agora="29/10/2026 09:00")
        self.assertIsNone(self.validar("chaves", **dict(chave, retirada_por="Bia Souza"))[1])

    def test_visitante_autorizado(self):
        self.cadastrar("autorizados", nome="Ana Lima", cpf="111.444.777-35",
                       morador="Carla Mendes", unidade="Apto 101", valido_ate="10/11/2026")
        self.assertIsNotNone(modulos.buscar_autorizacao("111.444.777-35", "CARLA MENDES",
                                                        HOJE))
        self.assertIsNone(modulos.buscar_autorizacao("111.444.777-35", "Ricardo Moura", HOJE))
        self.assertIsNone(modulos.buscar_autorizacao("529.982.247-25", "Carla Mendes", HOJE))
        # vencida: não autoriza mais
        self.assertIsNone(modulos.buscar_autorizacao("111.444.777-35", "Carla Mendes",
                                                     date(2026, 11, 11)))

    def test_pesquisa_e_filtro_por_situacao(self):
        self.cadastrar("encomendas", **self.encomenda())
        retirada = self.cadastrar("encomendas", **self.encomenda(
            destinatario="Ricardo Moura", remetente="Correios"))
        modulos.registrar_acao("encomendas", retirada["id"], agora="29/10/2026 12:00")
        itens = modulos.listar("encomendas")
        self.assertEqual(len(modulos.filtrar_itens("encomendas", itens, "correios")), 1)
        self.assertEqual(len(modulos.filtrar_itens("encomendas", itens, "ENC-001")), 1)
        aguardando = modulos.filtrar_itens("encomendas", itens,
                                           situacao_escolhida="Aguardando retirada")
        self.assertEqual([i["destinatario"] for i in aguardando], ["Carla Mendes"])

    def test_prestador_de_servico_exige_empresa(self):
        dados = dados_formulario(tipo="Prestador de serviço", motivo="Manutenção",
                                 visitado="", empresa="")
        self.assertEqual(validacoes.validar_dados(dados, AGORA)[1][0], "empresa")
        dados["empresa"] = "Hidráulica Silva"
        self.assertIsNone(validacoes.validar_dados(dados, AGORA)[1])


# ======================================================================
# CORREÇÕES DA VERSÃO 4.1
# ======================================================================
class TesteDadosDeExemplo(BaseArquivos):
    def test_exemplos_em_sistema_vazio_preservam_auditoria_e_ids(self):
        import popular_banco
        from nucleo import modulos as M
        from nucleo import persistencia as P
        from nucleo.constantes import MODULOS
        P.carregar_registros()
        S.proximo_id = 10
        P.registrar_historico("Cadastro", 9, "Antigo", "evento anterior")
        self.assertEqual(popular_banco.carregar_exemplos(), (True, None))
        self.assertEqual(min(r["id"] for r in registros), 10)
        self.assertGreater(S.proximo_id, max(r["id"] for r in registros) + 2)
        for modulo in MODULOS:
            self.assertTrue(M.listar(modulo), modulo)
        eventos = P.ler_historico()
        self.assertIn("Antigo", [e["nome"] for e in eventos])
        quantidade = len(registros)
        self.assertFalse(popular_banco.carregar_exemplos()[0])      # não duplica
        self.assertEqual(len(registros), quantidade)
        registros.clear()
        P.carregar_registros()
        self.assertEqual(len(registros), quantidade)


class TesteCorrecoes41(BaseArquivos):
    def setUp(self):
        super().setUp()
        S.usuario, S.leitura_falhou = "porteiro", False
        self.addCleanup(setattr, S, "usuario", "")
        self.addCleanup(setattr, S, "leitura_falhou", False)

    def test_falha_na_leitura_nao_apaga_os_registros(self):
        operacoes.operacao_cadastrar(dados_formulario(nome="Ana Lima"))
        real, chamadas = persistencia.conectar, []

        def conectar_com_falha():
            chamadas.append(1)
            if len(chamadas) == 2:          # justamente a leitura dos registros
                raise sqlite3.OperationalError("database is locked")
            return real()

        with mock.patch("nucleo.persistencia.conectar", conectar_com_falha):
            self.assertTrue(persistencia.carregar_registros())
        ok, erro = operacoes.operacao_cadastrar(dados_formulario(nome="Outra Pessoa"))
        self.assertFalse(ok)
        self.assertIn("nada será gravado", erro)
        persistencia.carregar_registros()
        self.assertEqual([r["nome"] for r in registros], ["Ana Lima"])

    def test_formulario_antigo_nao_apaga_a_retirada(self):
        dados, erro = modulos.validar_item("encomendas", {
            "destinatario": "Ana Lima", "unidade": "101", "remetente": "Loja",
            "recebida_em": "01/10/2026 09:00"})
        self.assertIsNone(erro)
        _, item = modulos.cadastrar_item("encomendas", dados)
        _, aberto = modulos.consultar_item("encomendas", item["id"])
        modulos.registrar_acao("encomendas", item["id"], "Ana Lima")
        ok, _ = modulos.editar_item("encomendas", item["id"], dados, aberto)
        self.assertFalse(ok)
        self.assertNotEqual(modulos.buscar_item("encomendas", item["id"])["retirada_em"], "")

    def test_auditoria_grava_usuario_e_valores_mascarados(self):
        _, novo = operacoes.operacao_cadastrar(dados_formulario())
        operacoes.operacao_editar(novo["id"], dados_formulario(
            empresa="Loja X", cpf="529.982.247-25"))
        evento = persistencia.ler_historico()[0]
        self.assertEqual(evento["usuario"], "porteiro")
        self.assertIn('Empresa: vazio → "Loja X"', evento["descricao"])
        self.assertIn("***.982.247-**", evento["descricao"])
        self.assertNotIn("529.982.247-25", evento["descricao"])

    def test_banco_da_versao_4_0_ganha_a_coluna_usuario(self):
        conexao = sqlite3.connect(self.arquivo("portaria.db"))
        conexao.execute("CREATE TABLE auditoria (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                        "data_hora TEXT, operacao TEXT, acao TEXT, registro_id TEXT, "
                        "nome TEXT, descricao TEXT)")
        conexao.execute("INSERT INTO auditoria VALUES (1,'01/10/2026 09:00:00','Create',"
                        "'Cadastro','1','Ana','x')")
        conexao.commit()
        conexao.close()
        banco.conectar().close()
        self.assertEqual(persistencia.ler_historico()[0]["usuario"], "")

    def test_login_ignora_maiusculas_e_e_auditado(self):
        autenticacao.cadastrar_usuario("joao", "senha123", "porteiro")
        ok, _, _, nome = autenticacao.autenticar("Joao", "senha123")
        self.assertEqual((ok, nome), (True, "joao"))
        self.assertEqual(persistencia.ler_historico()[0]["acao"], "Login")
        self.assertFalse(autenticacao.autenticar("joao", "errada")[0])
        self.assertEqual(persistencia.ler_historico()[0]["acao"], "Login recusado")
        autenticacao.autenticar("minhaSenhaNoCampoErrado", "x")
        self.assertEqual(persistencia.ler_historico()[0]["nome"], "(usuário inexistente)")

    def test_senha_padrao_nao_pode_voltar(self):
        autenticacao.garantir_usuario_padrao()
        autenticacao.alterar_senha("admin", "admin123", "temporaria")
        self.assertFalse(autenticacao.alterar_senha("admin", "temporaria", "admin123")[0])
        self.assertFalse(autenticacao.redefinir_senha("admin", "admin123", "porteiro")[0])
        self.assertFalse(autenticacao.cadastrar_usuario("novo", "admin123", "porteiro")[0])

    def test_mascaras_e_exportacao(self):
        self.assertEqual(privacidade.mascarar_cpf("529.982.247-25"), "***.982.247-**")
        self.assertEqual(privacidade.mascarar_telefone("(31) 98765-4321"), "(31) *****-4321")
        self.assertEqual(privacidade.mascarar_telefone("(31) 3333-4444"), "(31) ****-4444")
        self.assertEqual(privacidade.mascarar_cpf(""), "")
        _, linhas = exportacao.linhas_exportacao_registros([registro()], AGORA)
        self.assertEqual((linhas[0][8], linhas[0][14]), ("(31) ****-4444", "***.444.777-**"))
        _, linhas = exportacao.linhas_exportacao_registros([registro()], AGORA, completo=True)
        self.assertEqual(linhas[0][14], "111.444.777-35")

    def test_historico_limpo_mostra_so_o_movimento(self):
        autenticacao.garantir_usuario_padrao()
        autenticacao.autenticar("admin", "errada")
        autenticacao.autenticar("admin", "admin123")
        autenticacao.alterar_senha("admin", "admin123", "nova_senha")
        _, novo = operacoes.operacao_cadastrar(dados_formulario())
        operacoes.operacao_consultar(novo["id"])
        operacoes.operacao_registrar_saida(novo["id"], "29/10/2026 11:00")
        eventos = persistencia.ler_historico()
        limpo = persistencia.filtrar_historico(eventos, mostrar_sistema=False)
        self.assertEqual([e["acao"] for e in limpo], ["Saída", "Cadastro"])
        self.assertEqual(len(persistencia.filtrar_historico(eventos)), len(eventos))

    def test_ordenacao_das_tabelas_respeita_datas(self):
        datas = ["02/01/2026 10:00", "15/12/2025 10:00"]
        self.assertEqual(sorted(datas, key=consultas.chave_texto), datas[::-1])


if __name__ == "__main__":
    unittest.main()
