-- No PostgreSQL o default sai junto com a coluna
ALTER TABLE dev.tb_teste_pipeline
    DROP COLUMN email,
    DROP COLUMN ativo;
