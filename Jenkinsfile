// Esteira de banco de dados, executada a partir da branch main: um merge dispara
// o "up" em todas as engines, que só aplica depois de aprovado. "status" e "down"
// são manuais, pelo "Build with Parameters".
//
// Credenciais no Jenkins (nada de IP ou senha no repositório), por engine
// (<engine> = mssql ou postgresql):
//   <engine>-credentials  (Username with password)
//   <engine>-host         (Secret text)
//   <engine>-database     (Secret text)

// Engine -> prefixo das credenciais e das variáveis que o adaptador lê.
def engines() {
    return [
        mssqlserver: [id: 'mssql', host: 'MSSQL_HOST', database: 'MSSQL_DATABASE',
                      user: 'MSSQL_USER', password: 'MSSQL_PASSWORD'],
        postgresql : [id: 'postgresql', host: 'PGHOST', database: 'PGDATABASE',
                      user: 'PGUSER', password: 'PGPASSWORD']
    ]
}

def selectedEngines() {
    return params.ENGINE == 'todas' ? engines().keySet() as List : [params.ENGINE]
}

def runMultidb(String command) {
    for (engine in selectedEngines()) {
        def config = engines()[engine]
        withCredentials([
            usernamePassword(credentialsId: "${config.id}-credentials",
                             usernameVariable: config.user, passwordVariable: config.password),
            string(credentialsId: "${config.id}-host", variable: config.host),
            string(credentialsId: "${config.id}-database", variable: config.database)
        ]) {
            echo "== ${engine}: ${command}"
            sh ".venv/bin/multidb ${command} ${engine}"
        }
    }
}

pipeline {
    agent any

    parameters {
        // A primeira opção é a usada quando o build é disparado por um merge.
        choice(name: 'ACTION', choices: ['up', 'status', 'down'],
               description: 'up: aplica as pendentes. status: só consulta. down: desfaz a última.')
        choice(name: 'ENGINE', choices: ['todas', 'mssqlserver', 'postgresql'],
               description: 'Banco de destino. O down exige escolher um.')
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
        stage('Validar parâmetros') {
            steps {
                script {
                    if (params.ACTION == 'down' && params.ENGINE == 'todas') {
                        error 'O down desfaz uma migration de um banco: escolha a ENGINE.'
                    }
                }
            }
        }

        stage('Preparar') {
            steps {
                sh '''
                    python3 -m venv .venv
                    .venv/bin/pip install --quiet -e '.[dev,mssqlserver,postgresql]'
                '''
            }
        }

        stage('Testes') {
            steps {
                sh '.venv/bin/pytest -q'
            }
        }

        stage('Situação do banco') {
            steps {
                script {
                    runMultidb('status')
                }
            }
        }

        // Nada muda no banco sem alguém aprovar.
        stage('Aprovação') {
            when {
                expression { params.ACTION != 'status' }
            }
            steps {
                script {
                    env.APPROVER = input(
                        message: "Executar '${params.ACTION}' em: ${params.ENGINE}?",
                        ok: 'Aprovar',
                        submitterParameter: 'APPROVER'
                    )
                }
            }
        }

        stage('Executar') {
            when {
                expression { params.ACTION != 'status' }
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
