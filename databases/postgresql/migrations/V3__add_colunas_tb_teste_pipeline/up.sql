-- Novas colunas
ALTER TABLE dev.tb_teste_pipeline
    ADD COLUMN email VARCHAR(150)    NULL,
    ADD COLUMN ativo BOOLEAN         NOT NULL DEFAULT TRUE;

-- Preenche as linhas que já existiam
UPDATE dev.tb_teste_pipeline
SET email = CONCAT('teste', id, '@exemplo.com')
WHERE id IN (1, 2, 3);
