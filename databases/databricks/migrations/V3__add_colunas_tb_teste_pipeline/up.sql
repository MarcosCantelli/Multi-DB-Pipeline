-- Novas colunas
ALTER TABLE db_teste_pipeline.tb_teste_pipeline ADD COLUMNS (email STRING, ativo BOOLEAN);

-- O Delta não aceita DEFAULT no ADD COLUMNS: é definido depois
ALTER TABLE db_teste_pipeline.tb_teste_pipeline ALTER COLUMN ativo SET DEFAULT TRUE;

-- Preenche as linhas que já existiam
UPDATE db_teste_pipeline.tb_teste_pipeline
SET email = CONCAT('teste', id, '@exemplo.com'), ativo = TRUE;

-- Só depois de preenchida a coluna pode ser obrigatória
ALTER TABLE db_teste_pipeline.tb_teste_pipeline ALTER COLUMN ativo SET NOT NULL;
