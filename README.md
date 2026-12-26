# 🔦 Zelador

**🇧🇷 [Português](README.md) · 🇺🇸 [English](README.en.md) · 🇪🇸 [Español](README.es.md)**

[![Zelador](guia/assets/banner.jpg)](https://inematds.github.io/zelador/guia/)

**O agente Zelador te ajuda a melhorar o seu sistema todo dia.** Sem ele, você só descobre o problema quando alguém reclama. Com ele, as rotinas da sua máquina são conferidas toda madrugada e, de manhã, ele te avisa. Se você ligar a explicação pela sua IA, ele investiga a causa e sugere o conserto. Você decide e pede à IA para fazer.

## 📖 Guia

Para entender o que ele faz e como muda o seu dia (sem parte técnica): **https://inematds.github.io/zelador/guia/**

🎬 Vídeo: https://www.youtube.com/watch?v=sGH71t81exM

## O que é

Quem deixa robôs e agentes de IA trabalhando sozinhos só descobre o problema quando alguém reclama. O Zelador é um programa gratuito que fica de olho nisso por você: toda madrugada ele confere o que falhou, e toda semana junta o que vale melhorar num formulário simples, para você decidir. Se você ainda não anota falhas e pendências, ele cria os arquivos. Se já anota, ele usa os seus. Para instalar, basta pedir à sua IA.

## O que ele vê e o que não vê

- **Vê:** rotinas agendadas no próprio computador ou servidor Linux que falham, escrevem erro ou param de rodar (vale o horário marcado de cada uma; sem horário marcado, o ritmo que o histórico da máquina mostra), falta de memória, erros repetidos, disco quase cheio e tudo o que você ou a sua IA anotam nas listas de falhas, limites e pendências.
- **Não vê:** o que roda em serviços na internet, rotinas do sistema, do administrador ou de outra conta, tarefa do cron sem arquivo de registro, e resultado errado que não deixa nenhum sinal (a não ser que a falha seja anotada).
- **Sem ninguém conectado** (servidor, ou computador que reiniciou): os agendamentos da conta só rodam com `sudo loginctl enable-linger <usuário>`. O diagnóstico avisa quando falta.
- **Se nenhuma mensagem chegar de manhã, desconfie:** por padrão ele manda uma linha mesmo em noite limpa, então o silêncio indica que a ronda pode não ter rodado.
- **Dados sensíveis:** o aviso e o relatório podem levar trechos dos registros, e a explicação por IA envia título, proposta e evidências. Se os registros têm dados de clientes, use `noite.trechos = false` e deixe `explicar.comando` vazio.
- Tarefa do cron só é vista pelo que aparece no arquivo de registro: use `>> arquivo.log 2>&1`.
- Se não conseguir olhar alguma parte, o aviso diz qual, em vez de dizer que a noite foi limpa.
- O aviso só sai depois que você escolhe o canal. O formulário abre no computador onde o Zelador está, e o endereço aparece em todo relatório da madrugada; para abrir no celular, ligue os dois por uma rede privada e ponha o endereço em `painel.enderecos` e `painel.link`.
- Testado em Linux. Mac e Windows ainda não foram testados.

## Como começar (sem ser técnico)

Abra o Claude Code, ou o Codex, na máquina onde as rotinas rodam, na pasta onde ficam os seus projetos, e cole:

```text
Leia o projeto Zelador em https://github.com/inematds/zelador (o README explica tudo, inclusive a instalação).
Baixe uma cópia numa pasta temporária, fora dos meus projetos, e rode só o diagnóstico, a partir da pasta onde ficam os meus projetos (procure; se eu não tiver, siga sem ela). Não altere nada.
Depois me responda em português simples:
1. Ele enxerga as rotinas que rodam aqui? O que ele veria, o que não veria, e ele continua rodando sem ninguém conectado?
2. O que eu já tenho e ele pode aproveitar?
3. O que falta e ele criaria?
4. Por onde eu receberia os avisos, e o que eu precisaria fazer para isso?
Não instale nem mude nada ainda. Mostre o plano e espere eu dizer sim.
Quando eu disser sim, instale numa pasta permanente, nunca na temporária.
```

## Quanto custa

O guia e o kit são gratuitos, e a ronda diária roda no seu computador sem gastar IA. Para instalar pelo chat ou ligar as explicações, você usa a assinatura de IA que já tem (confira o preço no site oficial). Pela assinatura, isso gasta o limite do plano, sem cobrança por uso.

- **🧠 IA:** Ajuda a instalar e, se você ligar, explica falhas, analisa um projeto por semana e tenta consertos. Gasta o limite do seu plano.
- **⚙️ Programa, sem IA:** A ronda da madrugada, a pauta da semana, a triagem e o painel rodam no seu computador, sem gastar IA.
- **🔌 Serviço externo:** Só o Telegram, se você escolher receber os avisos por ele. É opcional: dá para usar o aviso na tela. Confira as condições no site oficial.

## O que vem no kit

Este kit serve para você saber o que falhou nas rotinas do seu computador sem esperar alguém reclamar, e decidir num formulário simples o que vale melhorar. Para isso, você recebe:

**As peças principais**

- **[Diagnóstico de instalação](zelador/iniciar.py)**: mostra o que você já tem, o que dá para aproveitar e o que falta; só cria arquivos quando você manda.
- **[Ronda da madrugada](zelador/noite.py)**: confere rotinas que falharam ou pararam, erros repetidos, falta de memória e disco cheio, e grava um relatório.
- **[Pauta da semana](zelador/pauta.py)**: junta falhas que voltam, avisos graves da madrugada, limites abertos e pendências paradas numa lista só.
- **[Triagem da pauta](zelador/triagem.py)**: separa os itens por tipo, sem usar IA: o que fecha sozinho, o que vai para conserto e o que só você decide.
- **[Painel de decisão](zelador/painel.py)**: abre no navegador um formulário para você aprovar, recusar, analisar ou adiar cada proposta.
- **[Resposta pelo chat](zelador/decidir.py)**: numera até 5 itens que dependem de você e grava respostas curtas, como “1 sim, 2 não, 3 depois”.
- **[Conserto por IA (opcional)](zelador/conserto.py)**: pede à sua IA o conserto numa cópia do projeto; só aplica se um revisor aprovar.
- **[Análise de grandes melhorias (opcional)](zelador/grandeza.py)**: escolhe um projeto por semana e pede à sua IA propostas de ganho grande, sem mudar nada nele.

**O que vem junto**

- **[Modelos de anotação e aviso pelo Telegram](zelador/modelos)**: trazem listas de falhas, lições, limites e pendências, o texto que ensina sua IA e o envio pelo seu robô do Telegram.
- **[Agendamento automático](zelador/agendar.py)**: programa a ronda diária, a pauta de segunda, o conserto e o painel; sem systemd, mostra as linhas para o cron.
- **[Exemplos prontos](exemplos)**: mostram uma configuração comentada, para copiar e ajustar, e uma pauta de demonstração com dados inventados.
- **[Testes](tests)**: conferem se as partes do programa funcionam e se nenhum dado pessoal ou chave entrou no projeto.

---

## Instalação técnica

Python 3.11+, só biblioteca padrão. Testado em Linux; fonte que não existe na máquina (sem `journalctl`, sem cron) é pulada e aparece no relatório como pulada. Sem API: a explicação por IA é opcional e usa o comando que você escolher (por exemplo `claude -p` pela assinatura).

```bash
git clone https://github.com/inematds/zelador.git && cd zelador
python3 -m unittest discover -s tests -v     # 141 testes, sem rede
bin/zelador iniciar                          # diagnóstico: não escreve nada
bin/zelador iniciar --aplicar                # cria o que falta, nunca sobrescreve
bin/zelador bloco                            # instrução para colar no CLAUDE.md/AGENTS.md
bin/zelador agendar --aplicar                # (clone numa pasta permanente) madrugada 04:20, pauta segunda 07:45, painel sempre ligado
```

O diagnóstico responde peça por peça:

| Saída | Quer dizer |
|---|---|
| `✓ JÁ TEM` | o zelador usa como está |
| `→ PROPOSTA` | você tem algo parecido ou pode ligar uma fonte; ele explica e você decide |
| `+ CRIAR` | não existe nada; com `--aplicar` ele cria a partir do modelo |

Um nome parecido (`ERRORS.md`, `TODO.md`) só é adotado por `--aplicar` quando você ainda não tem nenhum arquivo daquele tipo. Se já tem, fica como sugestão.

## O processo, do início ao fim

🧠 você · ⚙️ script/timer · 🤖 IA (opcional)

| # | Passo | Comando | Quem |
|---|---|---|---|
| 1 | Ver o que você já tem e o que falta | `zelador iniciar` | 🧠 |
| 2 | Criar o que falta e mapear o que você já usa | `zelador iniciar --aplicar` | ⚙️ |
| 3 | Mandar o agente registrar falhas, limites e pendências (cole no CLAUDE.md/AGENTS.md) | `zelador bloco` | 🧠 |
| 4 | Escolher o aviso (Telegram, desktop ou nenhum) e, se quiser, a IA que explica | editar `~/.config/zelador/zelador.toml` | 🧠 |
| 5 | Agendar | `zelador agendar --aplicar` | ⚙️ |
| 6 | Todo dia 04:20: falhas de rotina, falta de memória, erro repetido, erros do cron, registros novos, disco. Quer menos mensagens? Com `noite.avisar = "relevante"`, o aviso só chega para memória, disco e rotina parada, ou para falha que se repete por duas noites, uma vez por problema | `zelador noite` | ⚙️ |
| 7 | Toda segunda 07:45: pauta com as falhas que voltam, madrugadas graves, seus outros monitores, tarefas em que tentar de novo não adianta, limites abertos e pendências paradas. O que ficou sem decisão continua na pauta até você decidir. O aviso chega em vermelho (🟥) e o aviso diário repete a linha vermelha até você dar ciência no painel. Prefere responder no chat? Com `pauta.decidir_no_aviso = 5`, a mensagem traz até 5 itens que só você decide, numerados, e você responde "zelador 1 sim, 2 não, 3 depois" (quem recebe roda `zelador decidir "1 sim, 2 não"`) | `zelador pauta --avisar` | ⚙️ |
| 8 | Cada item novo ganha a explicação simples, a causa provável e o conserto sugerido, lendo o fim dos registros da rotina e dos logs recentes do projeto, tentando ocultar senhas, sem garantia (`explicar.ler_registros`) | `explicar.comando` | 🤖 |
| 9 | Uma vez por semana, um sistema passa pela análise de ordem de grandeza (100× mais rápido, −90% de tokens e custo, −99% de falhas…): o zelador escolhe sozinho o projeto que mais pesa na pauta, junta a evidência (processo do README, FALHAS, LIMITES, itens da pauta, tamanho do código, commits, rotinas, sessões) e manda ao seu prompt (`zelador/modelos/ordem-de-grandeza.md`). Cada oportunidade vira um cartão com evidência, métrica atual, ganho (estimativa ou comprovado), custo, riscos, validação e reversão; relatório inteiro em `grandeza/`. Só propõe, não muda nada | `grandeza.comando` | 🤖 |
| 10 | Triagem da pauta (fase 1, só simulação): cada item ganha uma faixa — fecha sozinho (barulho ou resolvido com prova), agente conserta (conserto conhecido), agente investiga (precisa ler o log), só você (conta, gasto, melhoria grande, pendência) — e o motivo, sem IA. O relatório traz a linha de base e a prova com o histórico: quantos itens que ela teria fechado 3 semanas atrás voltaram depois. Nada é fechado nem consertado nesta fase Com `triagem.fechar = true` (fase 2), o grupo "fecha sozinho" sai da pauta (lista em `fechados.json`) e reabre sozinho se acontecer de novo; o que voltou nunca fecha sozinho outra vez e crítica com correção espera um revisor independente. | `triagem.ligada` · `triagem.fechar` | ⚙️ |
| 11 | Fase 3: todo dia às 05:30 (e segunda depois da pauta), um agente pega até 3 itens das faixas "conserta" e "investiga" e trabalha numa cópia separada do projeto (git worktree): sua pasta não é tocada. Conferência sem IA (nada apagado, nenhum arquivo de segredo, workflow ou gancho, diff até 300 linhas, sintaxe válida; teste que já existia não muda, o teste novo só confere e não entra; conserto que cria arquivo sobe para você e não podem passar menos testes que antes; no próprio Zelador, código e testes não mudam sozinhos), testes do projeto (vale "não piorar": teste que já falhava não bloqueia), e um revisor independente que não escreveu o conserto. Aprovado: commit e avanço rápido no ramo do projeto, sem push, e o item sai da pauta (reabre se voltar). Duas tentativas sem sucesso, ou decisão que é sua: o item sobe para "só você" com a pergunta pronta. Teto de 12 chamadas por semana. Tentativa reprovada não se perde: a mudança fica guardada e a próxima tentativa parte dela, corrigindo só o que o revisor apontou. Revisor fora do ar não é reprovação: o conserto fica guardado, sem gastar tentativa, e a rodada seguinte chama só o revisor (aviso na 3ª vez, sobe para você na 7ª). Linha nova no `FALHAS.md` do projeto entra mesmo que o arquivo tenha mudança sem commit. Com `conserto.revisao = "bloqueia"`, o revisor só reprova defeito concreto e o resto vira ressalva no relatório. Itens com a mesma causa vão juntos (e saem juntos só se o revisor confirmar), e o que mais se repetiu em 14 dias vai primeiro. Com `conserto.avisar = "precisa"`, você só recebe mensagem quando algo depende de você | `zelador consertar` | 🤖 |
| 12 | Dar ciência e decidir no painel. No topo, "o que mudou por causa das suas decisões" (resolvidas, voltaram, ainda aparecem). Depois: Aprovar, Recusar (some por 8 semanas), Analisar, Adiar (volta na semana seguinte), com nota. O painel mostra o resumo do que seria feito e por quê, o gráfico "estamos evoluindo?", o impacto e cada tentativa de conserto de cada falha, e as abas Pendentes, Aprovadas, Voltaram, Resolvidas e Recusadas. Os avisos da madrugada vêm um por projeto, com os 10 maiores abertos. Abas próprias para as suas críticas (o que você disse ao lado do que foi feito: "foi corrigida" ou "reabrir") e as lições novas (virar regra fixa ou tirar), e a seção "o que foi criado na semana" (repositórios novos e o que as fontes configuradas listarem), com "ficou bom" ou crítica | `zelador painel` → http://127.0.0.1:8810/ | 🧠 |
| 13 | Fechar a semana: aprovadas e "analisar" entram nas pendências, e o aviso manda o placar | botão no painel | 🧠 |

## Onde fica cada coisa

- Configuração: `~/.config/zelador/zelador.toml` (exemplo comentado em `exemplos/zelador.toml`).
- Dados: `~/.local/share/zelador/` — `noite/` (relatórios da madrugada), `pautas/`, `decisoes.json`, `explicacoes.json`.
- Modelos dos arquivos que ele cria: `zelador/modelos/`.
- Aviso pelo Telegram: `zelador/modelos/avisar-telegram.sh` (token num arquivo seu, nunca no repositório).
- Pauta de demonstração, com dados inventados: `exemplos/pauta-demo.json`.

## Segurança

- O diagnóstico só lê. `--aplicar` cria arquivos que não existem e guarda a config anterior em `.toml.antes`.
- Nunca edita seu CLAUDE.md/AGENTS.md: mostra o bloco para você colar.
- O painel escuta só em `127.0.0.1`; outro endereço (VPN) só se você puser em `painel.enderecos`.
- `tests/test_sem_dados_sensiveis.py` reprova caminho de casa, IP, e-mail, token e config ou dados pessoais versionados.

## Licença

MIT.
