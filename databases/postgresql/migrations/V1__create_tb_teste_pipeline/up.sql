-- Criação de schema
CREATE SCHEMA dev;

-- Criação de tabela
CREATE TABLE dev.tb_teste_pipeline (
    id            INT             PRIMARY KEY,
    nome          VARCHAR(100)    NOT NULL,
    data_criacao  TIMESTAMP       DEFAULT now()
);
