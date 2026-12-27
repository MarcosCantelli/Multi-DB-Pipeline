-- Novas colunas. O default tem nome para o rollback conseguir removê-lo.
ALTER TABLE [dev].[TB_TESTE_PIPELINE] ADD
    [EMAIL] VARCHAR(150)    NULL,
    [ATIVO] BIT             NOT NULL CONSTRAINT [DF_TB_TESTE_PIPELINE_ATIVO] DEFAULT 1;
GO

-- Preenche as linhas que já existiam (o GO acima faz o SQL Server enxergar as colunas)
UPDATE [dev].[TB_TESTE_PIPELINE]
SET [EMAIL] = CONCAT('teste', [ID], '@exemplo.com')
WHERE [ID] IN (1, 2, 3);
