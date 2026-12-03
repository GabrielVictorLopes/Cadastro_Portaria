# Segurança e Limitações

Este documento descreve como o **Cadastro de Portaria** (versão 4.1) trata os
dados pessoais, quais proteções existem, quais não existem e quais cuidados
tomar. Também lista as limitações conhecidas.

## Sumário

1. [Dados tratados pelo sistema](#1-dados-tratados-pelo-sistema)
2. [Proteção dos dados pessoais](#2-proteção-dos-dados-pessoais)
3. [Cuidados com os arquivos locais](#3-cuidados-com-os-arquivos-locais)
4. [Limitações conhecidas](#4-limitações-conhecidas)

---

## 1. Dados tratados pelo sistema

| Dado | Onde fica |
|------|-----------|
| Nome, CPF, telefone, empresa e pessoa visitada | `portaria.db`, exportações |
| Placa, modelo e cor do veículo | `portaria.db`, exportações |
| Encomendas, chaves, ocorrências e visitantes autorizados | `portaria.db` |
| Auditoria (quem fez, o quê e quando) | `portaria.db`, exportação da auditoria |
| Usuários do sistema (senha só como hash) | `portaria.db` |

No Brasil, o tratamento de dados pessoais está sujeito à **Lei Geral de
Proteção de Dados (LGPD, Lei nº 13.709/2018)**. A organização que usar o
sistema é responsável por definir a finalidade, o prazo de guarda e quem
pode acessar os dados.

## 2. Proteção dos dados pessoais

### 2.1 O que o sistema faz

| Proteção | Descrição |
|----------|-----------|
| Login | Acesso com usuário e senha; senhas com hash salgado (PBKDF2-HMAC-SHA256). A senha padrão precisa ser trocada e não pode ser reutilizada. |
| Máscara | CPF e telefone aparecem mascarados no painel, e o CPF nas listas. Mostrar os dados completos no painel é auditado. |
| Exportação | CPF e telefone saem mascarados, a não ser que o usuário peça os dados completos. A escolha é auditada. |
| Auditoria | Cadastros, consultas, edições (com valor anterior e novo; CPF e telefone mascarados), exclusões, acessos, exportações e configurações salvas, com o usuário. |
| Armazenamento local | O sistema não acessa a internet. |
| Injeção de fórmulas (CSV) | Textos que começam com `=`, `+`, `-` ou `@` são recusados ou neutralizados. |
| Integridade | Gravações em transação. Se os registros não puderem ser lidos na abertura, nada é gravado por cima deles. |
| Instância única | Uma trava impede duas cópias abertas no mesmo computador. |

### 2.2 O que o sistema **não** faz

| Ausência | Consequência |
|----------|--------------|
| Não há criptografia do banco | Quem tem acesso à pasta pode ler o `portaria.db`. A máscara protege só a tela e a exportação. |
| Não há perfis de acesso | Todo usuário pode ver, alterar, excluir e exportar dados. |
| Não há bloqueio por tentativas de senha | As tentativas recusadas são auditadas, mas não limitadas. |
| A auditoria não é inviolável | Pode ser alterada por quem acessa a pasta. |
| Não há prazo de retenção automático | Os dados ficam até alguém apagá-los. |
| Excluir um registro não apaga a auditoria | O nome da pessoa continua no histórico. |
| Não há controle sobre os arquivos exportados | O CSV fica onde o usuário salvou. |

### 2.3 Recomendações

- Use uma conta do computador protegida por senha e bloqueie a tela ao sair.
- Considere a criptografia de disco (BitLocker ou Criptografia de dispositivo).
- **Não publique a pasta `dados/`** em repositórios Git. Arquivos que já foram
  publicados continuam acessíveis em commits antigos mesmo depois de removidos:
  é preciso limpar o histórico e pedir a remoção ao serviço de hospedagem.
- Em apresentações e capturas de tela, use dados fictícios.
- Exporte dados completos só quando for necessário e apague o arquivo depois.

## 3. Cuidados com os arquivos locais

| Cuidado | Motivo |
|---------|--------|
| Não use a mesma pasta de dados em dois computadores ao mesmo tempo. | A trava em pasta de rede não foi testada. |
| Não edite o banco com o sistema aberto. | O sistema regrava os registros a partir da memória. |
| Faça backups periódicos do `portaria.db`. | Não há backup automático. |
| Mantenha o relógio do computador correto. | Validações, permanência e auditoria usam a data/hora local. |

## 4. Limitações conhecidas

- Sistema local, sem rede nem servidor.
- A exclusão não pode ser desfeita pela interface.
- Se a gravação da auditoria falhar, a operação é mantida e o usuário é avisado.
- O sistema não arquiva nem limpa a auditoria.
- Interface desenvolvida para Windows (fonte Segoe UI).
- Os testes automatizados cobrem o núcleo; a interface depende de teste manual.
- O controle de vagas de estacionamento não foi implementado.
