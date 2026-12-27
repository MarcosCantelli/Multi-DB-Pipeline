# Multi-DB-Pipeline

Esteira de CI/CD para gestão de mudanças em bancos de dados (*Database DevOps*), com suporte a múltiplas engines.

> 🚧 **Projeto em construção** — repositório de portfólio, desenvolvido de forma incremental.

## Objetivo

Inspirado em ferramentas corporativas de *Database Release Automation* como o DBMaestro, este projeto aplica ao banco de dados as mesmas práticas que já usamos no código da aplicação:

- **Versionamento** — todo script SQL vive no Git; nada é executado "na mão" direto no banco.
- **Segurança** — ninguém precisa de acesso direto ao banco para publicar uma mudança; credenciais ficam apenas no cofre de segredos da esteira.
- **Rastreabilidade** — cada mudança aplicada fica registrada no próprio banco (quem aplicou, quando e qual versão do arquivo).
- **Validação antes do deploy** — análise estática do SQL e de segurança antes de qualquer alteração chegar ao banco.

## Engines suportadas

Cada engine tem particularidades de conexão, sintaxe e ferramenta de linha de comando, por isso cada uma possui seu próprio adaptador na esteira.

| Engine | Hospedagem | Por que está no projeto |
|---|---|---|
| SQL Server | On-premises (VM no hypervisor OLVM) | Padrão em ambientes corporativos |
| PostgreSQL | On-premises (app em container no TrueNAS) | Banco que uso nos meus projetos pessoais |
| MySQL | On-premises (container Podman/Docker local) | Muito presente no mercado, especialmente em aplicações web |
| Supabase | Cloud (free tier) | Comum em produtos pequenos e SaaS |
| Databricks | Cloud (free tier) | Cada vez mais adotado para dados e analytics |

> **Por que Supabase separado do PostgreSQL?** Por baixo é Postgres, mas a forma de conexão é diferente: host gerenciado, SSL obrigatório, usuário no formato `postgres.<project-ref>` e uso do *Session Pooler* (a conexão direta é apenas IPv6). Tratar como engine própria deixa essas diferenças explícitas.

## Topologia de rede

A esteira é **híbrida**: parte dos bancos está na rede local e parte na nuvem.

| Banco | Runner que executa o deploy |
|---|---|
| SQL Server, PostgreSQL, MySQL | **Self-hosted runner** na rede local |
| Supabase, Databricks | Runner hospedado pelo GitHub (`ubuntu-latest`) |

Os runners hospedados pelo GitHub rodam na nuvem e não alcançam IPs da rede local. O self-hosted runner resolve isso: ele abre uma conexão **de saída** para o GitHub e busca os jobs, sem exigir nenhuma porta aberta no roteador.

## Branches

| Branch | Função |
|---|---|
| `main` | Única branch que **executa** a esteira de deploy |
| `mssqlserver`, `postgresql`, `mysql`, `supabase`, `databricks` | Branches de desenvolvimento de cada engine — nada é executado nelas; entram na `main` via Pull Request |

## Ambiente e aprovação

Como é um projeto de portfólio, há **um único ambiente**, com um banco por engine. O merge na `main` dispara a esteira, que mostra o que está pendente e **só aplica depois de aprovação manual**. O rollback (`down`) é disparado à mão e também exige aprovação.

## Rollback

**Cada execução do pipeline com `ACTION = down` desfaz uma única migration: a última aplicada. Não é possível escolher qual versão desfazer.**

Para voltar mais de uma versão, execute o `down` uma vez para cada uma. Com V1 a V4 aplicadas, chegar até a V2 leva duas execuções: a primeira desfaz a V4 e a segunda, a V3. A versão que será desfeita aparece no estágio "Situação do banco" (`Última aplicada`), antes da aprovação.

A ordem é fixa porque cada migration pode depender das anteriores. O rollback executa o `down.sql` correspondente, que desfaz o que ele descreve, mas não recupera dados apagados.

## Esteiras

São duas opções equivalentes para o deploy. **Escolha uma** para aplicar no merge; as duas exigem aprovação e usam o mesmo runner de migrations.

- **GitHub Actions** — para quem não quer manter um servidor de CI. Valida as migrations e faz o deploy.
- **Jenkins** — para quem já tem Jenkins (é a que uso). Análise de segurança planejada:
  - **Trivy** — vulnerabilidades e segredos expostos no repositório e nas imagens;
  - **SonarQube** — qualidade e análise estática do código;
  - **OWASP ZAP** — teste dinâmico de segurança.

### GitHub Actions

Há um workflow por engine ([mssqlserver.yml](.github/workflows/mssqlserver.yml) e [postgresql.yml](.github/workflows/postgresql.yml)), cada um com dois jobs:

- **Testes e rollback** — em todo Pull Request e merge na `main`: roda os testes e, num SQL Server descartável, aplica todas as migrations, desfaz todas e aplica de novo.
- **Deploy** — no self-hosted runner, a partir da `main` e após aprovação. É manual (*Run workflow*) por padrão. Para aplicar também no merge, crie em *Settings → Secrets and variables → Actions → Variables* a variável `DEPLOY_ON_MERGE` com o valor `true`. Deixe desligada se o Jenkins já faz esse deploy, para as duas esteiras não disputarem o mesmo banco.

Configuração no GitHub:

1. Em *Settings → Environments*, crie o environment `database`, com *Required reviewers*, *Deployment branches* limitado à `main` e os segredos `MSSQL_HOST`, `MSSQL_DATABASE`, `MSSQL_USER` e `MSSQL_PASSWORD` (para o PostgreSQL: `PGHOST`, `PGDATABASE`, `PGUSER` e `PGPASSWORD`).
2. Em *Settings → Actions → General*, exija aprovação para workflows de **todos os colaboradores externos**. Sem isso, um Pull Request de fork pode alterar o workflow para rodar no seu self-hosted runner.
3. Em *Settings → Actions → Runners*, instale o self-hosted runner numa máquina da rede local, com Python 3.12, `venv` e as bibliotecas do driver (`libltdl7`, `libkrb5-3`, `libgssapi-krb5-2`).

### Jenkins

O [Jenkinsfile](Jenkinsfile) aplica no merge na `main`, após aprovação. `status` e `down` são disparados em *Build with Parameters*.

1. No agente, instale Python 3.12 ou mais novo, `venv` e as bibliotecas do driver (`libltdl7`, `libkrb5-3`, `libgssapi-krb5-2`).
2. Cadastre as credenciais `mssql-credentials` (usuário e senha), `mssql-host` e `mssql-database` (*Secret text*); para o PostgreSQL, `postgresql-credentials`, `postgresql-host` e `postgresql-database`. No merge, o job roda em todas as engines.
3. Crie um job *Multibranch Pipeline* apontando para o repositório, com filtro para a branch `main` e **sem** descoberta de Pull Requests de forks.

## Rodando localmente

Requer Python 3.12 ou mais novo. Há adaptadores para SQL Server e PostgreSQL.

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev,mssqlserver,postgresql]'

export MSSQL_HOST=... MSSQL_DATABASE=... MSSQL_USER=...
read -rs MSSQL_PASSWORD && export MSSQL_PASSWORD

multidb status mssqlserver   # o que falta aplicar
multidb up mssqlserver       # aplica as pendentes
multidb down mssqlserver     # desfaz a última
pytest
```

No PostgreSQL os comandos são os mesmos (`multidb status postgresql`), com as variáveis padrão `PGHOST`, `PGDATABASE`, `PGUSER` e `PGPASSWORD`. O usuário precisa ser dono do banco (ou ter `CREATE` no schema `public`).

Cada migration é uma pasta `databases/<engine>/migrations/V<n>__<descricao>/` com `up.sql` e `down.sql`. Depois de aplicada ela não pode ser editada: a correção é uma nova versão.

## Roadmap

- [x] Runner de migrations próprio (controle de versão e checksum)
- [ ] Adaptadores: SQL Server, PostgreSQL, MySQL, Supabase, Databricks
- [x] Workflow do GitHub Actions do SQL Server (validação + deploy)
- [ ] Jenkinsfile com Trivy, SonarQube e OWASP ZAP

## Escopo e adaptação

As engines deste projeto foram escolhidas com base nas ferramentas com que já trabalhei ou trabalho, e cada uma é validada em um ambiente real. Não é possível validar todos os bancos de dados existentes, por isso outras engines (Oracle, MariaDB, Snowflake etc.) **não estão cobertas**.

> 💡 **Usa outro banco?** Fique à vontade para usar este repositório como base: a estrutura de núcleo comum + adaptador por engine foi pensada justamente para que um novo banco seja adicionado criando apenas um novo adaptador.
