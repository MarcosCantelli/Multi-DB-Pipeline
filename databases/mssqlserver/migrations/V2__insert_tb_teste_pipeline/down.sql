-- Remove somente as linhas inseridas pelo up.sql
DELETE FROM [dev].[TB_TESTE_PIPELINE]
WHERE [ID] IN (1, 2, 3);
