# Cadastro de Portaria

Sistema desktop para controlar a entrada e a saída de pessoas e veículos em
uma portaria (visitantes, moradores, entregadores, funcionários e prestadores
de serviço), com módulos para encomendas, chaves, ocorrências e visitantes
autorizados.

Trabalho da UC **Teoria da Computação e Compiladores**, da Faculdade UNA.

Feito em Python, usando só a biblioteca padrão (Tkinter, `sqlite3`, `csv`,
`json`...). Não precisa instalar nada além do Python.

---

## Como executar

**Requisito:** Python 3 com Tkinter (testado no Python 3.14, no Windows). O
instalador oficial do Python para Windows já inclui o Tkinter.

Abra um terminal na pasta do projeto e rode:

```bash
python index.py
```

Na primeira execução, o programa cria a pasta `dados/` e o banco de dados
`dados/portaria.db`.

### Banco com dados de teste (para apresentação)

Para deixar o banco configurado e preenchido com cerca de 30 dias de
movimento fictício (pessoas, veículos, encomendas, chaves, ocorrências e
visitantes autorizados, com datas relativas a hoje), feche o sistema e rode:

```bash
python popular_banco.py
```

O script **apaga todos os dados atuais** do banco (pede confirmação) e
mantém os usuários do login. Se ainda não existir, ele cria o usuário de
demonstração `porteiro`, com a senha `porteiro123`. Sempre sobra gente
"no local" (algumas pessoas acima do tempo máximo, para mostrar o alerta),
encomendas aguardando retirada, chaves emprestadas e ocorrências abertas.
Rodar de novo no dia da apresentação deixa as datas atualizadas.

---

## Funcionalidades

- **Login:** tela de acesso antes da janela principal, com o logo do
  sistema no painel da esquerda e usuário e senha à direita. As senhas ficam
  guardadas com hash salgado (nunca em texto puro) na tabela `usuarios` do
  banco. Tem a opção de mostrar/ocultar a senha digitada.
  Na primeira execução é criado o usuário `admin` com a senha `admin123`,
  mas essa senha só serve para o primeiro acesso: o sistema obriga a
  trocá-la (mínimo 6 caracteres) antes de liberar a janela principal.
  Na própria tela de login há dois botões:
  - **Criar novo usuário:** a criação precisa ser autorizada com o usuário
    e a senha de alguém já cadastrado (a senha padrão não serve para isso);
  - **Trocar senha:** o próprio usuário troca a senha, informando a atual.
- **Aba Usuários** (dentro do sistema): lista quem tem acesso e permite
  cadastrar usuário, renomear, redefinir a senha (senha provisória, com
  troca obrigatória no próximo login), excluir e trocar a própria senha.
  Ninguém exclui o próprio usuário, e o último usuário não pode ser
  excluído. O usuário conectado aparece no cabeçalho, e todas as alterações
  vão para a auditoria (código `USR-001`, `USR-002`...).
- **Cadastro de entrada** de pessoas, com campos obrigatórios e opcionais
  (veja a tabela abaixo).
- **Tipos de acesso:** Visitante, Morador, Entregador, Funcionário e
  Prestador de serviço.
- **Registro de veículos:** placa (padrão antigo ou Mercosul), modelo e cor
  ficam junto com a entrada da pessoa, então a entrada e a saída do veículo
  são registradas com ela. A tabela mostra a coluna Veículo, o painel mostra
  quantos veículos estão no local e há um filtro "Com veículo / Sem veículo".
- **Registro de saída:** com um clique, ou pelo atalho `Ctrl+R`, grava a
  data/hora atual como saída.
- **Edição e exclusão** de registros. A exclusão pede confirmação.
- **Situação ("Dentro" ou "Saiu") e permanência calculadas na hora.** Mostra quem está dentro, há
  quanto tempo está lá e quem já saiu.
- **Alerta de tempo máximo:** destaca quem passou do limite de permanência
  configurado. O padrão é 4 horas.
- **Pesquisa e filtros:**
  - texto livre (nome, ID, CPF, telefone, empresa, placa...);
  - tipo, situação e período;
  - em "Filtros avançados": datas, **horário de entrada** (de/até; um
    intervalo como 22:00 até 06:00 atravessa a meia-noite), motivo,
    **empresa** e veículo.

  Com o alerta ativo, o filtro de situação ganha as opções **No prazo** e
  **Excedido**.
- **Painel de indicadores:**
  - cartões de encomendas, chaves e ocorrências em aberto (clique para abrir);
  - total de registros, quantos estão no local e quantos saíram;
  - entradas e entregadores de hoje;
  - quem está no local agora, separado por tipo, e quantos veículos.
- **Módulos adicionais** (uma aba cada, com cadastro, edição, exclusão,
  pesquisa e filtro por situação):
  - **Encomendas:** destinatário, unidade, remetente, transportadora,
    recebimento e retirada (botão "Registrar retirada", que pergunta quem
    retirou). Situação: Aguardando retirada / Retirada.
  - **Chaves:** empréstimo das chaves das áreas comuns (salão de festas,
    academia...), com quem retirou e a devolução (botão "Registrar
    devolução"). Uma chave não pode ser emprestada de novo antes de ser
    devolvida. Situação: Emprestada / Devolvida.
  - **Ocorrências:** data/hora, tipo, unidade, envolvidos, descrição e
    providência (botão "Marcar como resolvida"). Situação: Aberta / Resolvida.
  - **Visitantes autorizados:** quem cada morador autoriza (nome, CPF,
    validade opcional). Ao cadastrar a entrada de um **visitante**, o
    sistema confere pelo CPF se ele está autorizado pelo morador visitado:
    se estiver, mostra quem autorizou; se não, pede para confirmar com o
    morador antes de registrar. Situação: Válida / Vencida.
- **Dados pessoais mascarados:** CPF e telefone aparecem mascarados no
  painel, o CPF nas listas, e ambos na exportação (há opção de exportar
  completo). No painel, o botão "Mostrar CPF e telefone" exibe e audita.
- **Auditoria (aba Auditoria):** registra o usuário, as operações CRUD, os
  acessos, as exportações e as configurações salvas. Operações CRUD:

  | Operação | Ação                                         |
  |----------|----------------------------------------------|
  | Create   | Cadastro (entrada, item de um módulo ou usuário) |
  | Read     | Consulta (registro aberto para ver/editar)       |
  | Update   | Edição, Saída, Retirada, Devolução, Resolução    |
  | Delete   | Exclusão                                         |

  Os itens dos módulos aparecem com um código (ex.: `ENC-003`, `CHV-001`,
  `OCO-002`, `AUT-004`). Acessos (Login e Login recusado), exportações
  e configurações salvas também são auditados. A aba mostra por padrão só o
  movimento da portaria; os demais eventos aparecem ao marcar a opção
  "Mostrar também eventos do sistema".
- **Exportação em CSV** (abre no Excel) dos registros filtrados ou da
  auditoria. Para exportar tudo, basta limpar os filtros antes.
- **Tema claro e escuro**, e escolha das colunas exibidas na tabela.
- **Abas:** Portaria, Encomendas, Chaves, Ocorrências, Autorizados,
  Configurações, Usuários, Auditoria. Na primeira abertura com o sistema vazio, ele oferece
  cadastrar dados de exemplo.

### Campos obrigatórios e opcionais

No formulário, os campos obrigatórios aparecem com `*`, e os outros com
"(opcional)".

| Campo                      | Preenchimento                                        |
|----------------------------|------------------------------------------------------|
| Nome                       | Obrigatório                                          |
| CPF                        | Obrigatório (com validação dos dígitos verificadores)|
| Telefone                   | Obrigatório (com DDD)                                |
| Tipo de acesso             | Obrigatório                                          |
| Motivo da entrada          | Obrigatório                                          |
| Data/hora de entrada       | Obrigatório (já vem com a hora atual)                |
| Empresa                    | Obrigatória para Entregador, Funcionário e Prestador |
| Pessoa que deseja encontrar| Obrigatória para Visitante e Entregador              |
| Data/hora de saída         | Opcional (preencha só se a pessoa já saiu)           |
| Placa do veículo           | Opcional                                             |
| Modelo e cor do veículo    | Obrigatórios quando há placa                         |
| Observações                | Opcional                                             |

Na criação de usuário (tela de login), todos os campos são obrigatórios. Nas
abas dos módulos, os obrigatórios também aparecem com `*`.

### Validações

Os dados são conferidos em duas etapas.

1. **Formato:** máscaras de digitação para datas, horários, telefone e CPF,
   nome só com letras, placa no padrão antigo (`ABC1234`) ou Mercosul
   (`ABC1D23`), e limites de tamanho nos campos.
2. **Regras semânticas:**
   - campos obrigatórios preenchidos (inclusive os que dependem do tipo);
   - a entrada e a saída não podem ser datas futuras;
   - a saída não pode ser anterior à entrada;
   - datas anteriores ao ano 2000 são recusadas;
   - o CPF precisa ter os dígitos verificadores corretos;
   - **não é permitida uma segunda entrada sem a saída da anterior**: se a
     pessoa (mesmo CPF) ainda está dentro, o sistema pede para registrar a
     saída antes;
   - **cadastro duplicado não é permitido** (mesmo nome, tipo e data/hora de
     entrada).

---

## Atalhos de teclado

| Atalho        | Ação                                              |
|---------------|---------------------------------------------------|
| `Ctrl+N`      | Nova entrada                                      |
| `Ctrl+F`      | Ir para a pesquisa                                |
| `Ctrl+L`      | Limpar filtros                                    |
| `Ctrl+E`      | Editar o registro selecionado                     |
| `Ctrl+R`      | Registrar saída do selecionado                    |
| `Delete`      | Excluir o selecionado (com a tabela em foco)      |
| `Enter`       | Editar o selecionado / confirmar o formulário     |
| `Ctrl+S`      | Salvar (no formulário ou na aba Configurações)    |
| `Esc`         | Cancelar o formulário                             |

---

## Estrutura do projeto

```
Portaria/
├── index.py                  Ponto de entrada (inicia o programa)
├── popular_banco.py          Prepara o banco com dados de teste
├── nucleo/                   Dados e regras, sem interface gráfica
│   ├── constantes.py         Listas permitidas, limites, cores, colunas
│   ├── estado.py             Estado compartilhado (registros, config, widgets)
│   ├── utilitarios.py        Datas, textos, IDs, caminhos dos arquivos
│   ├── calculos.py           Situação, permanência e alerta
│   ├── privacidade.py        Máscara de CPF e telefone
│   ├── banco.py              Banco SQLite3: conexão e criação das tabelas
│   ├── persistencia.py       Registros e auditoria no banco, configurações (JSON)
│   ├── autenticacao.py       Login: usuários no banco, senha com hash
│   ├── validacoes.py         Campos obrigatórios, formato e regras semânticas
│   ├── operacoes.py          Cadastrar, consultar, editar, registrar saída, excluir
│   ├── consultas.py          Pesquisa, filtros, ordenação, indicadores
│   ├── modulos.py            Encomendas, chaves, ocorrências e autorizados
│   └── exportacao.py         Montagem dos arquivos exportados
├── interface/                Telas em Tkinter
│   ├── base.py               Cores do tema, criação de widgets, status, abas
│   ├── login.py              Tela de login e criação de usuário
│   ├── imagens/              Logo do sistema (login e cabeçalho)
│   ├── janela.py             Janela principal, cabeçalho, troca de tema
│   ├── formulario.py         Janela de cadastro/edição
│   ├── mascaras.py           Máscaras e filtros de digitação
│   ├── filtros.py            Barra de pesquisa e filtros
│   ├── tabela.py             Aba Portaria: tabela, detalhes, menu de contexto
│   ├── dashboard.py          Painel de indicadores
│   ├── atualizacao.py        Atualização da tabela, detalhes e histórico
│   ├── acoes.py              Registrar saída, excluir, exportar
│   ├── aba_modulo.py         Abas dos módulos adicionais (montadas pela mesma função)
│   ├── aba_usuarios.py       Aba Usuários (gerenciar quem acessa o sistema)
│   ├── aba_historico.py      Aba Auditoria
│   ├── aba_configuracoes.py  Aba Configurações
│   ├── navegacao.py          Criação das abas e atalhos de teclado
│   └── inicializacao.py      Login, montagem da interface e início do programa
├── testes/                   Testes automatizados do núcleo
└── dados/                    Banco e configurações (criados automaticamente)
```

O código está dividido em duas camadas:

- `nucleo/` não usa Tkinter. Toda a lógica (validação, cálculos, gravação)
  fica nele e pode ser testada sem abrir a interface.
- `interface/` cuida só das telas. Ela chama as funções do núcleo e atualiza
  o que aparece na tela.

Para rodar os testes: `python -m unittest discover -s testes -t . -v`

---

## Arquivos de dados (`dados/`)

| Arquivo                 | Conteúdo                                                      |
|-------------------------|---------------------------------------------------------------|
| `portaria.db`           | Banco SQLite3 com as tabelas `registros` (entradas e saídas de pessoas e veículos), `encomendas`, `chaves`, `ocorrencias`, `autorizados`, `auditoria` (operações CRUD) e `usuarios` (login, senha com hash) |
| `configuracoes.json`    | Tema, tempo máximo, alertas, colunas visíveis e último ID usado |
| `*_importado_*.csv`     | Arquivos CSV da versão anterior, já importados para o banco   |

Cada gravação no banco é feita em uma transação: se algo falhar, nada é
alterado e a operação é desfeita também na tela.

**Atualização da versão 3.x:** na primeira execução, o `registros.csv` e o
`historico.csv` antigos são importados para o banco (do histórico, só as
operações CRUD) e guardados com o nome `*_importado_*.csv`. O antigo
`usuarios.db` vira o `portaria.db`, sem perder os usuários.

A situação e a permanência **não** são gravadas no banco. Elas são calculadas
sempre que o programa precisa delas.

---

## Observações

- A auditoria é local. Quem tem acesso à pasta do programa pode alterar o banco.
- A pasta `dados/` não vai para o Git (pode conter dados pessoais). Em uma
  cópia nova do projeto, rode `python popular_banco.py` para ter dados de
  demonstração.
- O controle de vagas de estacionamento não foi implementado.
