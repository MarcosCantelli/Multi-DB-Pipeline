-- Criação de schema (o catálogo vem de DATABRICKS_CATALOG)
CREATE SCHEMA IF NOT EXISTS db_teste_pipeline;

-- Criação de tabela. As propriedades habilitam DEFAULT em coluna e DROP COLUMN (usado no rollback da V3)
CREATE TABLE IF NOT EXISTS db_teste_pipeline.tb_teste_pipeline (
    id            INT       NOT NULL,
    nome          STRING    NOT NULL,
    data_criacao  TIMESTAMP DEFAULT current_timestamp()
)
TBLPROPERTIES (
    'delta.feature.allowColumnDefaults' = 'supported',
    'delta.columnMapping.mode' = 'name'
);
