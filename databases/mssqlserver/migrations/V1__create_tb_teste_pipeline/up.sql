-- Criação de schema
CREATE SCHEMA [dev];
GO

-- Criação de tabela
CREATE TABLE [dev].[TB_TESTE_PIPELINE] (
    [ID]            INT             PRIMARY KEY,
    [NOME]          VARCHAR(100)    NOT NULL,
    [DATA_CRIACAO]  DATETIME        DEFAULT GETDATE()
);
