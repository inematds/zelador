# Changelog

## 1.11.4 — 2026-12-26

- O revisor é avisado de que teste novo fica fora do commit por regra do Zelador. Sem isso, reprovava conserto bom porque o teste "não ficava no projeto".

## 1.11.3 — 2026-12-26

- **Revisor que não responde não é reprovação.** O conserto fica guardado e a rodada seguinte chama só o revisor, sem gastar o agente nem a tentativa. Avisa na 3ª rodada sem veredito; na 7ª o item sobe para você com o caminho da mudança. Um item sem veredito não segura os outros.
- **Conserto aprovado entra mesmo com `FALHAS.md` aberto**: as linhas do registro saem do commit e vão para o topo do arquivo do projeto.
- Arquivo criado pelos testes não entra no conserto; mudança acima do teto fica guardada para a próxima cortar; ramo que sobrou de rodada morta não gasta tentativa; erro num item não derruba a rodada.
- Nova opção `conserto.revisao = "bloqueia"` (padrão: `"estrita"`, como antes): o revisor vê as objeções anteriores, só reprova defeito concreto, e o resto vira ressalva no relatório. O motor do revisor aparece no relatório e no commit.

## 1.10.3 — 2026-12-26

Travas do agente de conserto contra enganar a própria conferência:

- Teste que já existia não muda: alterar, apagar ou renomear reprova. Teste novo serve só para conferir e não entra no commit. Conserto que cria qualquer outro arquivo não se aplica: sobe para a pessoa, com a mudança guardada (arquivo que o git ignora não é guardado). Criar ou mudar o que controla os testes (`pytest.ini`, `tox.ini`, `conftest.py`, `sitecustomize.py`, pytest no `pyproject.toml`/`setup.cfg`) reprova. Os testes antigos rodam também sem os novos, e reprova se passarem menos que antes. Vale para `tests/`, `__tests__/`, `spec/`, `e2e/`, `*.test.*`, `*.spec.*` e `*_test.*`, inclusive com acento no nome.
- No repositório do próprio Zelador, o agente não muda o código (`zelador/`, `bin/`) nem os testes: o item sobe para a pessoa.
- Item com a mesma causa só sai da pauta junto se o revisor confirmar (`cobertos` na resposta). Revisor que não devolve `cobertos` deixa o item na pauta.

## 1.10.2 — 2026-12-22

- **Decidir pelo chat** (`zelador decidir`, `pauta.decidir_no_aviso = 5`): a mensagem da semana traz até 5 itens que só você decide, numerados, e a resposta "1 sim, 2 não, 3 depois" vai para o mesmo lugar do painel. Os números não se repetem de uma semana para a outra; resposta com dúvida ou contraditória não é gravada; decisão tomada no painel não é trocada pelo chat.
- **Triagem não fecha falha que voltou com outro nome**: o mesmo arquivo citado e palavras parecidas contam como a mesma falha, na hora de fechar, na prova pelo histórico e para reabrir (inclusive o que a pauta não lista mais). Nos dados de quem usa: 3 de 10 fechamentos errados viraram 0.
- **"Parou de rodar" pelo horário marcado** no systemd (`OnCalendar`, com a folga do sorteio); sem calendário, segue o ritmo do histórico. Rotina que ainda está trabalhando não é parada; tarefa que não termina há mais de um dia tem aviso próprio. 28 avisos falsos em 35 noites viraram 0.
- **Agente de conserto**: a mudança reprovada fica guardada e a próxima tentativa parte dela; itens com a mesma causa vão numa chamada só; começa pelo que mais se repetiu em 14 dias; conserto que fica em arquivo proibido sobe para você sem gastar chamada; não leva mais arquivos `.pyc` dos testes no commit; item que voltou e foi consertado de novo sai da pauta.
- **Menos mensagens** (opcional): `noite.avisar = "relevante"` (uma vez por problema: crítico na hora, o resto se persistir por duas noites) e `conserto.avisar = "precisa"`. Os padrões não mudaram.

## 1.9.2 — 2026-12-18

- **Fase 3: o agente conserta** (`zelador consertar`, `[conserto]`, timer todo dia 05:30 e segunda 08:30). Até `max_por_rodada` itens das faixas "conserta" e "investiga", teto de `max_por_semana` chamadas. Cada tentativa numa cópia separada (git worktree, ramo `zelador/<id>`): a pasta da pessoa não é tocada. O agente grava `ZELADOR-RESULTADO.json` (feito, resumo, pergunta ao dono). Conferência sem IA: há mudança, nada apagado, nenhum arquivo proibido (segredos, chaves, workflows, ganchos, bancos), diff até `max_linhas`, .py/.json/.sh válidos; testes do projeto com "não piorar" (anota o que já falhava; nenhum teste passando ou testes que não rodam = não mexe); revisor independente obrigatório (sem revisor, nada é aplicado). Aprovado: commit, rebase se o projeto andou, avanço rápido sem conflito, sem push; o item vai para `fechados.json` e reabre se voltar. O agente fez a parte dele e deixou uma decisão: aplica e a pergunta sobe. Falhou `max_tentativas` vezes ou precisa do dono: sobe para "só você" com o motivo. Sem cota (saída 75): adia sem contar. Relatório em `<dados>/consertos/` com o comando de voltar atrás; aviso só quando algo foi tentado.
- Triagem acha o projeto também pela unidade do systemd, pelo nome no começo do título (com `conserto.apelidos`) e por nome de pasta citado no título; grupo "nenhuma falha nova" fecha sozinho.

## 1.8.2 — 2026-12-18

- **Fase 2 da triagem** (`triagem.fechar`): o grupo "fecha sozinho" sai da pauta e fica em `<dados>/fechados.json`, com o motivo. Reabre sozinho se acontecer de novo (falha que volta: ocorrência nova; outras fontes: a fonte gera de novo com evidência que não existia no fechamento). O que voltou depois de fechado vai para "agente investiga" e nunca fecha sozinho outra vez. Crítica com correção registrada não fecha aqui: espera um revisor independente. A triagem roda antes do `explicar`, para não gastar IA com o que fecha. O aviso diz quantos fecharam e quantos reabriram; o relatório lista os dois.

## 1.7.2 — 2026-12-18

- Nova **triagem** da pauta (`[triagem]`, fase 1 = simulação): cada item ganha faixa e motivo — fecha sozinho, agente conserta, agente investiga, só você, sem regra — por regras sobre os campos das fontes, sem IA. Fechar exige prova: falha que volta só com o último conserto que segurou e N dias sem ocorrência nova; madrugada que sumiu há N dias ou foi de uma noite só (falta de memória nunca fecha assim); crítica com correção só depois de um revisor independente. Conta, login, cota e pagamento sobem para a pessoa. O relatório (`<dados>/triagem/<data>.md`) traz a linha de base (abertos, falhas que voltam, acumulados) e a prova com o histórico: a triagem da pauta de N semanas atrás e quantos dos que ela fecharia voltaram. O aviso de segunda ganha a linha com as contagens. Nada é fechado nem consertado nesta fase; ids, contagens e histórico não mudam. O painel mostra a faixa de cada cartão.

## 1.6.2 — 2026-12-18

- Nova fonte opcional da pauta, **ordem de grandeza** (`[grandeza]`): uma vez por semana, o projeto que mais pesa na pauta (só problemas, fora as pastas-hub de `ignorar` e os analisados nas últimas `repetir_semanas`) passa pelo prompt de melhoria radical (`zelador/modelos/ordem-de-grandeza.md`, troque com `prompt`). A evidência é juntada sem IA (processo do README, AGENTS/CLAUDE, FALHAS, LIMITES, itens da pauta, código × dados, commits de 30 dias, rotinas do systemd, sessões do Claude Code, `extras`), com senhas ocultadas e teto de `max_chars`. Uma chamada por semana; cada oportunidade vira um cartão para decidir (evidência, métrica atual, ganho estimado ou comprovado, custo, riscos, validação, reversão) e o relatório inteiro fica em `<dados>/grandeza/`. Falha da IA vira erro de fonte e não derruba a pauta. Esses cartões não vão ao `explicar`. São oportunidades, não problemas: ficam fora do gráfico "estamos evoluindo?" e do "o que mudou por causa das suas decisões", e o aviso de segunda as conta numa linha própria.

## 1.5.2 — 2026-11-30

- O painel abre por "o que mudou por causa das suas decisões": cada decisão de pauta anterior com a situação de agora (resolvida, voltou, ainda aparece, recusada) e os totais. O aviso de segunda traz o resumo em uma linha.
- Nova forma de fonte em `pauta.criados`: `comando`, que imprime uma linha JSON por item e recebe o início da semana como último argumento.

## 1.4.2 — 2026-11-30

- Menos ruído: os avisos da madrugada viram um cartão por projeto (pasta da rotina ou do log); o painel abre os 10 maiores e recolhe o resto; aviso de uma noite só, sem grupo, desce para prioridade baixa.
- Suas críticas (fonte opcional `pauta.criticas`, blocos com Motivo/Detalhes/Correção): aba própria com "o que você disse" ao lado de "o que foi feito"; "foi corrigida" encerra, "não foi: reabrir" vira pendência ao fechar a semana. Só a crítica sem correção acumula.
- Lições novas da semana (arquivos de lições com data): aba própria; "virar regra fixa" e "tirar a lição" vão para as pendências ao fechar. Lição não acumula e não entra no gráfico.
- O que foi criado na semana: repositórios novos (`pauta.criados_repos`) e fontes configuradas (`pauta.criados`, SQLite só leitura ou JSON Lines), agrupados, com "ficou bom" ou crítica; a crítica roda o `painel.critica_comando`, se houver.
- Contas, resumo, gráfico e explicação por IA olham só os problemas; críticas e lições não gastam as chamadas de IA.
- Item antigo fora da pauta e sem decisão fica arquivado, não conta como pendente.

## 1.3.2 — 2026-11-30

- Proposta sem decisão acumula: continua na pauta da semana seguinte, com "há N semanas sem decisão" e "fora da fonte desde", até alguém decidir. "Adiar" volta na semana seguinte. Limite ou pendência fechada no arquivo de origem vira "resolvida".
- Histórico por proposta (`historico.json`, refeito das pautas antigas na primeira vez) e situação de cada uma: pendente, adiada, aprovada, voltou (ocorrência nova depois da aprovação), resolvida, recusada.
- Painel: abas Todas, Pendentes, Aprovadas, Voltaram, Resolvidas e Recusadas; filtro por prioridade; resumo da semana ("o que seria feito e por quê", pela IA configurada, com texto fixo de reserva); gráfico "estamos evoluindo?" (novos, voltaram, saíram da fonte e esperando decisão por pauta, com tabela).
- Cada falha mostra o impacto medido (vezes, projetos, última vez, correções que não seguraram) e cada tentativa de conserto, dizendo se segurou ou quando voltou.
- Nova fonte opcional `pauta.retentativas`: lê bancos SQLite só para leitura e mede, por tarefa, se a 2ª e a 3ª tentativa salvaram. Tarefa em que repetir quase nunca resolve vira proposta.
- Ciência: o aviso da pauta sai com 🟥, o painel fica vermelho e o aviso diário da madrugada repete a linha vermelha até a pessoa dar ciência no painel; a ciência gera um ✅ no aviso.

## 1.2.2 — 2026-11-18

- A explicação por IA passa a trazer causa provável e conserto sugerido, lendo o fim do registro da rotina (senhas ocultadas; `explicar.ler_registros`).
- Rotina parada é apontada na primeira execução perdida: o ritmo vem do histórico da máquina.
- O relatório diário traz o endereço do formulário.
- Filtro de senhas mais amplo, aplicado também ao aviso, ao relatório e ao que vai para a IA; não há garantia de pegar tudo.
- O diagnóstico continua sem pasta de projetos.

## 1.1.2 — 2026-11-18

- Detecta rotina que parou de rodar: aprende o ritmo de cada timer ativo, noite após noite.
- Detecta rotina que terminou bem mas escreveu erro na saída ou no arquivo próprio.
- Tarefa do cron sem atividade muito além do previsto vira ponto de atenção.

## 1.0.2 — 2026-11-18

- A madrugada nunca diz "limpa" sobre o que não conseguiu olhar: o aviso lista o que não foi verificado.
- Tarefa do cron sem arquivo de registro aparece como não verificada; o diagnóstico avisa sobre ela, sobre o alcance da conta e sobre o linger em servidor.
- Logs do cron: reconhece erro em português, resolve `$HOME` e conta log inexistente como não verificado; erro do cron aparece no aviso mesmo com itens graves e entra na pauta.
- Frases como "sem erro" não contam como erro; a primeira leitura de um log é marcada; o aviso sai em linguagem mais simples e sugere colar na IA.
- `noite.trechos = false` tira trechos dos registros do aviso e do relatório; mais padrões de erro reconhecidos.
- Journal sem nenhuma linha conta como não verificado. Textos do aviso e das propostas mais simples.

## 1.0.0 — 2026-11-17

- `zelador iniciar`: diagnóstico (já tem / proposta / criar) e `--aplicar` que cria o que falta sem sobrescrever
  e mapeia os nomes que a pessoa já usa quando ela ainda não tem o padrão.
- `zelador noite`: falhas de rotina, OOM, erro repetido, erros novos nos logs do cron, registros novos, disco.
- `zelador pauta`: falhas que voltam (motor interno ou agente-que-aprende), madrugadas, relatórios de outros
  monitores, grupos de projetos, limites abertos, pendências paradas; explicação simples opcional por comando externo.
- `zelador painel`: formulário aprovar/recusar/analisar/adiar com nota; "Fechar a semana" grava nas pendências.
- `zelador agendar`: timers do systemd do usuário ou linhas de cron.
- Id do item ancorado no registro mais antigo: não muda quando o erro volta.
