-- Apaga somente as linhas inseridas pelo up.sql
DELETE FROM dev.tb_teste_pipeline
WHERE id IN (4, 5, 6);
