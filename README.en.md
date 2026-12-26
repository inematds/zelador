# 🔦 Zelador

**🇧🇷 [Português](README.md) · 🇺🇸 [English](README.en.md) · 🇪🇸 [Español](README.es.md)**

[![Zelador](guia/assets/banner-en.jpg)](https://inematds.github.io/zelador/guia/en/)

**The Zelador agent helps you improve your system every day.** Without it, you only find out about problems when someone complains. With it, your machine’s routines are checked every night, and in the morning it lets you know. If you turn on explanations from your AI, it investigates the cause and suggests a fix. You decide and ask the AI to do it.

## 📖 Guide

To understand what it does and how it changes your day (without the technical details): **https://inematds.github.io/zelador/guia/en/**

🎬 Video: https://www.youtube.com/watch?v=sGH71t81exM

## What it is

People who leave robots and AI agents working on their own only find out about problems when someone complains. Zelador is a free program that keeps an eye on them for you: every night it checks what failed, and every week it gathers what’s worth improving into a simple form for you to decide. If you don’t already track failures and pending items, it creates the files. If you do, it uses yours. To install it, just ask your AI.

## What it sees and what it doesn’t

- **Sees:** scheduled routines on the computer itself or a Linux server that fail, write an error, or stop running (it follows each routine’s scheduled time; if none is set, the pattern in the machine’s history), low memory, repeated errors, a nearly full disk, and everything you or your AI record in the failure, limit, and pending item lists.
- **Doesn’t see:** what runs on internet services; system, administrator, or other account routines; cron jobs without a log file; or incorrect results that leave no trace (unless the failure is recorded).
- **When nobody is logged in** (server, or a computer that has restarted): account schedules only run with `sudo loginctl enable-linger <usuário>`. The diagnostic warns you if this is missing.
- **If no message arrives in the morning, be suspicious:** by default it sends a line even after a quiet night, so silence means the round may not have run.
- **Sensitive data:** the notification and report may include excerpts from logs, and AI explanations send the title, proposal, and evidence. If logs contain customer data, use `noite.trechos = false` and leave `explicar.comando` empty.
- Cron jobs are only visible through what appears in the log file: use `>> arquivo.log 2>&1`.
- If it can’t check something, the notification says what it couldn’t check instead of saying the night was quiet.
- Notifications are sent only after you choose a channel. The form opens on the computer where Zelador is running, and its address appears in every overnight report; to open it on your phone, connect both devices to a private network and add the address to `painel.enderecos` and `painel.link`.
- Tested on Linux. Mac and Windows haven’t been tested yet.

## How to get started (without being technical)

Open Claude Code or Codex on the machine where the routines run, in the folder where your projects are, and paste:

```text
Read the Zelador project at https://github.com/inematds/zelador (the README explains everything, including installation).
Download a copy to a temporary folder, outside my projects, and run only the diagnostic from the folder where my projects are (look for it; if I don’t have one, continue without it). Don’t change anything.
Then answer me in plain English:
1. Can it see the routines running here? What would it see, what wouldn’t it see, and will it keep running when nobody is logged in?
2. What do I already have that it can use?
3. What’s missing that it would create?
4. Where would I receive notifications, and what would I need to do for that?
Don’t install or change anything yet. Show me the plan and wait for me to say yes.
When I say yes, install it in a permanent folder, never the temporary one.
```

## How much it costs

The guide and the kit are free, and the daily check runs on your computer without using AI. To install it through chat or turn on the explanations, you use the AI subscription you already have (check the price on the official website). With a subscription, this uses up your plan's limit, with no pay-per-use charges.

- **🧠 AI:** Helps you install it and, if you turn it on, explains failures, analyzes one project per week, and attempts fixes. Uses your plan's limit.
- **⚙️ Software, no AI:** The nightly check, the weekly agenda, the triage, and the dashboard run on your computer, without using AI.
- **🔌 External service:** Only Telegram, if you choose to get alerts through it. It's optional: you can use the on-screen alert instead. Check the terms on the official website.

## What’s in the kit

This kit helps you find out what failed in your computer's routines without waiting for someone to complain, and decide in a simple form what is worth improving. Here’s what you get:

**The main pieces**

- **[Installation check](zelador/iniciar.py)**: shows what you already have, what can be reused and what is missing; it only creates files when you tell it to.
- **[Nightly check](zelador/noite.py)**: looks for routines that failed or stopped, repeated errors, low memory and a full disk, and saves a report.
- **[Weekly agenda](zelador/pauta.py)**: gathers recurring failures, serious warnings from the night, open limits and stalled to-dos into a single list.
- **[Agenda triage](zelador/triagem.py)**: sorts the items by type, without using AI: what closes on its own, what goes to fixing and what only you can decide.
- **[Decision panel](zelador/painel.py)**: opens a form in your browser for you to approve, reject, review or postpone each proposal.
- **[Reply by chat](zelador/decidir.py)**: numbers up to 5 items that depend on you and saves short replies, like “1 yes, 2 no, 3 later”.
- **[AI fixing (optional)](zelador/conserto.py)**: asks your AI for the fix in a copy of the project; it only applies it if a reviewer approves.
- **[Big improvements analysis (optional)](zelador/grandeza.py)**: picks one project a week and asks your AI for high-impact proposals, without changing anything in it.

**What comes with it**

- **[Note templates and Telegram alerts](zelador/modelos)**: include lists of failures, lessons, limits and to-dos, the text that teaches your AI and delivery through your Telegram bot.
- **[Automatic scheduling](zelador/agendar.py)**: schedules the nightly check, the Monday agenda, the fixing and the panel; without systemd, it shows the lines for cron.
- **[Ready-made examples](exemplos)**: show a commented configuration, to copy and adjust, and a demo agenda with made-up data.
- **[Tests](tests)**: check that the parts of the program work and that no personal data or keys got into the project.

---

## Technical installation

Python 3.11+, standard library only. Tested on Linux; sources that aren’t available on the machine (no `journalctl`, no cron) are skipped and shown as skipped in the report. No API: AI explanations are optional and use the command you choose (for example, `claude -p` with your subscription).

```bash
git clone https://github.com/inematds/zelador.git && cd zelador
python3 -m unittest discover -s tests -v     # 141 tests, no network
bin/zelador iniciar                          # diagnóstico: não escreve nada
bin/zelador iniciar --aplicar                # cria o que falta, nunca sobrescreve
bin/zelador bloco                            # instrução para colar no CLAUDE.md/AGENTS.md
bin/zelador agendar --aplicar                # (clone numa pasta permanente) madrugada 04:20, pauta segunda 07:45, painel sempre ligado
```

The diagnostic reports each item individually:

| Output | Meaning |
|---|---|
| `✓ JÁ TEM` | Zelador uses it as is |
| `→ PROPOSTA` | You have something similar, or can enable a source; it explains and you decide |
| `+ CRIAR` | Nothing exists; with `--aplicar` it creates one from the template |

A similar filename (`ERRORS.md`, `TODO.md`) is adopted by `--aplicar` only if you don’t already have a file of that type. If you do, it remains a suggestion.

## The process, from start to finish

🧠 you · ⚙️ script/timer · 🤖 AI (optional)

| # | Step | Command | Who |
|---|---|---|---|
| 1 | See what you already have and what’s missing | `zelador iniciar` | 🧠 |
| 2 | Create what’s missing and map what you already use | `zelador iniciar --aplicar` | ⚙️ |
| 3 | Tell the agent to record failures, limits, and pending items (paste into CLAUDE.md/AGENTS.md) | `zelador bloco` | 🧠 |
| 4 | Choose notifications (Telegram, desktop, or none) and, if you like, the AI that explains | edit `~/.config/zelador/zelador.toml` | 🧠 |
| 5 | Schedule | `zelador agendar --aplicar` | ⚙️ |
| 6 | Every day at 04:20: routine failures, low memory, repeated errors, cron errors, new logs, disk. Want fewer messages? With `noite.avisar = "relevante"`, you get one alert per issue, and only for memory or disk issues, a routine that has stopped running, or a failure that happens two nights in a row | `zelador noite` | ⚙️ |
| 7 | Every Monday at 07:45: agenda with recurring failures, serious overnight issues, your other monitors, tasks where retrying does not help, open limits, and stalled pending items. Anything left undecided stays on the agenda until you decide. The notice arrives in red (🟥) and the daily notice repeats the red line until you acknowledge it in the panel. Prefer to reply in chat? With `pauta.decidir_no_aviso = 5`, the message lists up to 5 numbered items that only you can decide on. Reply "zelador 1 yes, 2 no, 3 later". Whoever receives the reply runs `zelador decidir "1 yes, 2 no"` | `zelador pauta --avisar` | ⚙️ |
| 8 | Each new item gets a plain explanation, likely cause, and suggested fix, by reading the end of routine logs and recent project logs, trying to hide passwords, with no guarantee (`explicar.ler_registros`) | `explicar.comando` | 🤖 |
| 9 | Once a week, one system goes through the order-of-magnitude review (100× faster, −90% tokens and cost, −99% failures…): zelador picks the project that weighs most in the agenda, gathers the evidence (README process, FALHAS, LIMITES, agenda items, code size, commits, scheduled jobs, sessions) and sends it with your prompt (`zelador/modelos/ordem-de-grandeza.md`). Each opportunity becomes a card with evidence, current metric, gain (estimate or proven), cost, risks, validation and rollback; full report in `grandeza/`. It only proposes, it changes nothing | `grandeza.comando` | 🤖 |
| 10 | Agenda triage (phase 1, simulation only): each item gets a lane — closes by itself (noise, or solved with proof), agent fixes (known fix), agent investigates (needs to read the log), only you (account, spending, big improvement, pending item) — and the reason, without AI. The report has the baseline and the proof against history: how many items it would have closed 3 weeks ago came back later. Nothing is closed or fixed in this phase With `triagem.fechar = true` (phase 2), the "closes by itself" lane leaves the agenda (listed in `fechados.json`) and reopens by itself if it happens again; what came back never closes by itself again, and a critique with a fix waits for an independent reviewer. | `triagem.ligada` · `triagem.fechar` | ⚙️ |
| 11 | Phase 3: every day at 05:30 (and Monday after the agenda), an agent takes up to 3 items from the "fix" and "investigate" lanes and works in a separate copy of the project (git worktree): your folder is not touched. Checks without AI (nothing deleted, no secret, workflow or hook file, diff up to 300 lines, valid syntax; existing test files do not change, a new test is only used to check and is not committed; a fix that creates a file goes to you and no fewer tests may pass than before; in Zelador itself, code and tests never change automatically), the project's tests ("don't make it worse": a test that already failed does not block), and an independent reviewer who did not write the fix. Approved: commit and fast-forward on the project's branch, no push, and the item leaves the agenda (reopens if it comes back). Two failed attempts, or a decision that is yours: the item goes to "only you" with the question ready. Cap of 12 calls per week. If an attempt fails review, the change is saved. The next attempt picks up where it left off and fixes only what the reviewer flagged. A reviewer being offline is not a rejection: the fix is kept, no attempt is used up, and the next round calls only the reviewer (warning on the 3rd time, goes up to you on the 7th). A new line in the project's `FALHAS.md` gets in even if that file has uncommitted changes. With `conserto.revisao = "bloqueia"`, the reviewer only rejects a concrete defect, and everything else becomes a note in the report. Items with the same cause are grouped together (they leave the agenda together only if the reviewer confirms it), and the issue that occurred most often in the past 14 days goes first. With `conserto.avisar = "precisa"`, you only get a message when something needs your input | `zelador consertar` | 🤖 |
| 12 | Acknowledge and decide in the panel. At the top, "what changed because of your decisions" (resolved, came back, still showing). Then: Approve, Reject (hidden for 8 weeks), Investigate, Postpone (returns the next week), with a note. The panel shows a summary of what would be done and why, an "are we improving?" chart, the impact and every fix attempt for each failure, and the Pending, Approved, Came back, Resolved and Rejected tabs. Overnight notices come one per project, with the 10 largest open. Separate tabs for your critiques (what you said next to what was done: "fixed" or "reopen") and new lessons (make it a fixed rule or remove it), and a "created this week" section (new repositories and whatever the configured sources list), with "looks good" or a critique | `zelador painel` → http://127.0.0.1:8810/ | 🧠 |
| 13 | Close the week: approved and “investigate” items go into pending items, and the notification sends the score | button in the panel | 🧠 |

## Where everything lives

- Configuration: `~/.config/zelador/zelador.toml` (commented example in `exemplos/zelador.toml`).
- Data: `~/.local/share/zelador/` — `noite/` (overnight reports), `pautas/`, `decisoes.json`, `explicacoes.json`.
- Templates for the files it creates: `zelador/modelos/`.
- Telegram notifications: `zelador/modelos/avisar-telegram.sh` (token in one of your files, never in the repository).
- Demo agenda, with made-up data: `exemplos/pauta-demo.json`.

## Security

- The diagnostic only reads. `--aplicar` creates files that don’t exist and saves the previous config as `.toml.antes`.
- It never edits your CLAUDE.md/AGENTS.md: it shows the block for you to paste.
- The panel listens only on `127.0.0.1`; another address (VPN) only if you add it to `painel.enderecos`.
- `tests/test_sem_dados_sensiveis.py` rejects versioned home paths, IPs, email addresses, tokens, and personal configuration or data.

## License

MIT.
