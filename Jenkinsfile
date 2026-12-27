// Esteira de banco de dados, executada a partir da branch main. Cada banco é um
// processo independente: o merge executa só as engines cujas migrations
// (databases/<engine>/) mudaram. "status" e "down" são manuais, pelo
// "Build with Parameters", escolhendo a engine.
//
// Credenciais no Jenkins (nada de IP ou senha no repositório):
//   mssql-credentials, postgresql-credentials          (Username with password)
//   mssql-host, mssql-database                         (Secret text)
//   postgresql-host, postgresql-database               (Secret text)
//   databricks-host, databricks-http-path,
//   databricks-token                                   (Secret text)

// Engine -> variáveis que o adaptador lê e a credencial de onde cada uma vem.
def engines() {
    return [
        mssqlserver: [login: [id: 'mssql-credentials', user: 'MSSQL_USER', password: 'MSSQL_PASSWORD'],
                      secrets: [MSSQL_HOST: 'mssql-host', MSSQL_DATABASE: 'mssql-database']],
        postgresql : [login: [id: 'postgresql-credentials', user: 'PGUSER', password: 'PGPASSWORD'],
                      secrets: [PGHOST: 'postgresql-host', PGDATABASE: 'postgresql-database']],
        databricks : [secrets: [DATABRICKS_HOST: 'databricks-host',
                                DATABRICKS_HTTP_PATH: 'databricks-http-path',
                                DATABRICKS_TOKEN: 'databricks-token']]
    ]
}

// Engine escolhida no formulário ou, em "automatico", as que o merge alterou.
def selectedEngines() {
    if (engines().containsKey(params.ENGINE)) {
        return [params.ENGINE]
    }
    // Compara com o último commit construído, para não perder merges seguidos.
    def previous = env.GIT_PREVIOUS_COMMIT
    def base = (previous && previous != env.GIT_COMMIT) ? previous : 'HEAD^1'
    def changed = sh(script: "git diff --name-only ${base} HEAD -- databases/", returnStdout: true)
        .split('\n')
    return (engines().keySet() as List).findAll { engine ->
        changed.any { it.startsWith("databases/${engine}/") }
    }
}

def runMultidb(String command) {
    for (engine in env.ENGINES.tokenize(',')) {
        def config = engines()[engine]
        def bindings = []
        for (secret in config.secrets) {
            bindings << string(credentialsId: secret.value, variable: secret.key)
        }
        if (config.login) {
            bindings << usernamePassword(credentialsId: config.login.id,
                                         usernameVariable: config.login.user,
                                         passwordVariable: config.login.password)
        }
        // Um banco fora do ar marca o build como falho, mas não impede os outros.
        catchError(buildResult: 'FAILURE', stageResult: 'FAILURE', message: "${engine}: ${command} falhou") {
            // O catálogo não é segredo: vem do parâmetro (só o Databricks lê).
            withEnv(["DATABRICKS_CATALOG=${params.DATABRICKS_CATALOG ?: 'pr_pipeline'}"]) {
                withCredentials(bindings) {
                    echo "== ${engine}: ${command}"
                    sh ".venv/bin/multidb ${command} ${engine}"
                }
            }
        }
    }
}

pipeline {
    agent any

    parameters {
        // A primeira opção é a usada quando o build é disparado por um merge.
        choice(name: 'ACTION', choices: ['up', 'status', 'down'],
               description: 'up: aplica as pendentes. status: só consulta. down: desfaz a última.')
        choice(name: 'ENGINE', choices: ['automatico', 'mssqlserver', 'postgresql', 'databricks'],
               description: 'automatico: os bancos que o merge alterou. O down exige escolher um.')
        string(name: 'DATABRICKS_CATALOG', defaultValue: 'pr_pipeline', trim: true,
               description: 'Só Databricks: catálogo padrão e do histórico. A query pode usar outros.')
    }
    // O Jenkins está na rede interna e não recebe webhook do GitHub: ele consulta.
    triggers {
        pollSCM('H/2 * * * *')
    }

    options {
        timestamps()
        disableConcurrentBuilds()
        timeout(time: 45, unit: 'MINUTES')
    }

    stages {
        stage('Selecionar bancos') {
            steps {
                script {
                    if (params.ACTION == 'down' && !engines().containsKey(params.ENGINE)) {
                        error 'O down desfaz uma migration de um banco: escolha a ENGINE.'
                    }
                    env.ENGINES = selectedEngines().join(',')
                    echo env.ENGINES ? "Bancos deste build: ${env.ENGINES}" : 'Nenhuma migration alterada: nada a fazer.'
                }
            }
        }

        stage('Preparar') {
            when {
                expression { env.ENGINES }
            }
            steps {
                // Instala só o driver dos bancos deste build.
                sh '''
                    python3 -m venv .venv
                    .venv/bin/pip install --quiet -e ".[dev,$ENGINES]"
                '''
            }
        }

        stage('Testes') {
            when {
                expression { env.ENGINES }
            }
            steps {
                sh '.venv/bin/pytest -q'
            }
        }

        stage('Situação do banco') {
            when {
                expression { env.ENGINES }
            }
            steps {
                script {
                    runMultidb('status')
                }
            }
        }

        // Nada muda no banco sem alguém aprovar.
        stage('Aprovação') {
            when {
                expression { env.ENGINES && params.ACTION != 'status' }
            }
            steps {
                script {
                    env.APPROVER = input(
                        message: "Executar '${params.ACTION}' em: ${env.ENGINES}?",
                        ok: 'Aprovar',
                        submitterParameter: 'APPROVER'
                    )
                }
            }
        }

        stage('Executar') {
            when {
                expression { env.ENGINES && params.ACTION != 'status' }
            }
            steps {
                script {
                    env.APPLIED_BY = "${env.APPROVER ?: 'jenkins'} (build #${env.BUILD_NUMBER})"
                    runMultidb(params.ACTION)
                }
            }
        }
    }
}
