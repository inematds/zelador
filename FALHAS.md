# Falhas

| data | o que quebrou | menor correção | prompt \| infra |
|---|---|---|---|
| 2026-12-26 | revisor reprovou conserto porque o teste novo, que a regra da 1.10.3 tira do commit, não ficava no projeto; barraria quase todo conserto com teste | dizer ao revisor que isso é regra do sistema, não defeito (1.11.4) | prompt |
| 2026-12-26 | o conserto automático podia passar pela conferência mexendo nos testes ou na configuração deles, criando arquivo que troca o executor, mudando o próprio Zelador ou tirando item parecido da pauta pela palavra do agente | teste e configuração de teste não mudam, arquivo novo sobe para a pessoa, teste novo não é gravado, revisor confirma item irmão (1.10.3) | infra |
| 2026-12-24 | revisor que não respondeu contava como reprovação: 2 consertos prontos descartados, um deles o do áudio que quebrou 4 vídeos no mesmo dia | sem veredito = conserto guardado; a rodada seguinte chama só o revisor e não gasta tentativa | infra |
| 2026-12-24 | conserto aprovado não entrava em projeto com `FALHAS.md` aberto por outra sessão (o avanço rápido recusa) | as linhas do registro saem do commit e vão para o topo do arquivo do projeto depois | infra |
| 2026-12-24 | arquivo criado pelos testes entrava no conserto e impedia retomar a mudança guardada | limpar a cópia depois da primeira rodada de testes e deixar esses nomes fora do diff | infra |
| 2026-12-24 | rodada morta no meio deixava o ramo `zelador/<id>` e a seguinte falhava, gastando tentativa | recriar o ramo (`worktree add -B`); ramo com commit próprio não é tocado | infra |
| 2026-11-30 | aba Pendentes do painel mostrava 81 contra 57 problemas: avisos avulsos já absorvidos pelos grupos por projeto seguiam no histórico como pendentes | item fora da pauta atual e sem decisão = arquivado, não pendente (1.4.2) | infra |
| 2026-11-18 | aviso dizia "noite limpa" sem ter conseguido olhar journal, cron ou registros do sistema | listar no aviso o que não foi verificado e nunca dizer "limpa" nesse caso | infra |
| 2026-11-18 | erro do cron sumia do aviso quando havia item grave; erro em português, `$HOME` e log relativo não eram lidos | cron sempre no aviso, padrões em português, resolver caminho e contar log ausente como não verificado | infra |
| 2026-11-18 | guia e roteiro diziam "primeira noite", mas a medição foi uma rodada manual às 23h24 | trocar por "primeira rodada" e dizer que olhou as 24 horas anteriores | prompt |
| 2026-11-18 | banners antigos foram relançados porque o ajuste do script falhou antes de gravar | conferir o script alterado antes de disparar geração em segundo plano | prompt |
