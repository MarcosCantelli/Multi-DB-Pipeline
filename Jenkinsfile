// Esteira do SQL Server, executada a partir da branch main: um merge dispara o
// "up", que só aplica depois de aprovado. "status" e "down" são manuais, pelo
// "Build with Parameters".
//
// Credenciais no Jenkins (nada de IP ou senha no repositório):
//   mssql-credentials  (Username with password)
//   mssql-host         (Secret text)
//   mssql-database     (Secret text)

def withDatabase(Closure body) {
    withCredentials([
        usernamePassword(credentialsId: 'mssql-credentials',
                         usernameVariable: 'MSSQL_USER', passwordVariable: 'MSSQL_PASSWORD'),
        string(credentialsId: 'mssql-host', variable: 'MSSQL_HOST'),
        string(credentialsId: 'mssql-database', variable: 'MSSQL_DATABASE')
    ]) {
        body()
    }
}

pipeline {
    agent any

    parameters {
        // A primeira opção é a usada quando o build é disparado por um merge.
        choice(name: 'ACTION', choices: ['up', 'status', 'down'],
               description: 'up: aplica as pendentes. status: só consulta. down: desfaz a última.')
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
        stage('Preparar') {
            steps {
                sh '''
                    python3 -m venv .venv
                    .venv/bin/pip install --quiet -e '.[dev,mssqlserver]'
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
                    withDatabase { sh '.venv/bin/multidb status mssqlserver' }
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
                        message: "Executar '${params.ACTION}' no banco?",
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
                    withDatabase { sh '.venv/bin/multidb "$ACTION" mssqlserver' }
                }
            }
        }
    }
}
