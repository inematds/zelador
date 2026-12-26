"""Configuração do zelador: um TOML na casa da pessoa, com padrões que funcionam sem nada configurado."""
import copy
import os
import tomllib
from pathlib import Path

VERSAO = '1.11.4'

PADRAO = {
    'geral': {
        'raizes': ['~/projetos'],          # onde procurar projetos e arquivos de controle
        'hub': '',                         # pasta dos arquivos gerais (PENDENCIAS/LIMITES); vazio = 1ª raiz
        'dados': '~/.local/share/zelador', # relatórios, pautas, decisões (fora do código)
    },
    'arquivos': {                          # nomes que contam como cada tipo de controle
        'falhas': ['FALHAS.md'],
        'licoes': ['LESSONS.md', 'LICOES.md'],
        'limites': ['LIMITES.md'],
        'pendencias': ['PENDENCIAS.md', 'pendencias.md'],
    },
    'aviso': {
        'comando': [],                     # a mensagem entra como último argumento; vazio = só grava o relatório
    },
    'noite': {
        'horas': 24,
        'repetido_grave': 20,
        'repetido_atencao': 5,
        'disco_atencao': 85,
        'disco_grave': 90,
        'journal': True,
        'cron': True,
        'ignorar': [],                     # unidades/identificadores que são só barulho
        'avisar_limpa': True,              # manda uma linha mesmo quando a noite foi limpa
        'avisar': 'sempre',                # 'sempre' = toda noite; 'relevante' = uma vez por problema, e só o que é crítico
                                           # (memória, disco, rotina parada ou presa) ou grave por duas noites seguidas
        'trechos': True,                   # false = aviso e relatório sem trechos dos registros (dados sensíveis)
    },
    'pauta': {
        'top': 12,
        'pendencia_parada_dias': 14,
        'recusa_semanas': 8,
        'limites_max': 8,
        'pendencias_max': 8,
        'decidir_no_aviso': 0,             # 5 = o aviso da semana leva até 5 itens "só você", numerados, para responder no
                                           # chat ("zelador 1 sim, 2 não"); 0 = resumo da pauta com o link do painel
        'recorrencia': 'interna',          # 'interna' ou o caminho do agente-que-aprende
        'grupos': [],                      # [{nome, glob}] — FALHAS novos da semana de um grupo de projetos
        'relatorios': [],                  # [{nome, pasta}] — último .md de outro monitor; listas viram itens
        'retentativas': [],                # [{nome, banco, consulta, dias}] — SQLite só leitura; a consulta devolve
                                           # (tarefa, tentativas, ok, erro) e recebe ? = início da janela (epoch)
        'criticas': [],                    # [{nome, arquivo, marca, dias}] — blocos "## data · ..." com
                                           # "- **Motivo:**", "- **Detalhes:**", "- **Correção:**"; marca filtra o cabeçalho
        'criados_repos': False,            # lista os repositórios git criados na semana dentro das raízes
        'criados': [],                     # [{nome, banco, consulta}] (SQLite só leitura, devolve titulo, link, quando,
                                           # grupo; ? = início da semana em texto AAAA-MM-DD) ou
                                           # [{nome, jsonl, titulo, link, quando, grupo}] (nomes dos campos de cada linha)
                                           # ou [{nome, comando, ...}]: o comando imprime as linhas JSON (recebe a data)
    },
    'explicar': {
        'comando': [],                     # recebe o pedido no stdin e devolve texto (ou JSON com "texto")
        'cwd': '',
        'ler_registros': True,             # manda à IA o fim do registro da rotina, sem senhas, para achar a causa
        'max_chamadas': 3,
        'timeout': 420,
    },
    'grandeza': {                          # análise de ordem de grandeza de UM sistema por semana (opcional)
        'comando': [],                     # recebe prompt + evidência no stdin, devolve JSON; vazio = desligado
        'cwd': '',
        'timeout': 960,
        'prompt': '',                      # arquivo com o seu prompt; vazio = zelador/modelos/ordem-de-grandeza.md
        'alvos': [],                       # nomes de pastas que podem ser analisadas; vazio = qualquer projeto
        'ignorar': [],                     # pastas-hub que juntam registros de outros projetos (não são um sistema)
        'repetir_semanas': 4,              # o mesmo projeto só volta a ser analisado depois disso
        'max_oportunidades': 6,
        'max_chars': 60000,                # teto da evidência mandada à IA
        'extras': [],                      # comandos que imprimem mais evidência; {pasta} e {nome} são trocados
    },
    'triagem': {                           # faixas da pauta: fecha sozinho / agente conserta / investiga / só você
        'ligada': False,                   # fase 1 = só simulação: anota a faixa, grava o relatório, não muda nada
        'fechar': False,                   # fase 2: o grupo "fecha sozinho" sai da pauta e reabre se voltar
        'fecha_dias_sem_voltar': 21,       # falha que volta só fecha se o último conserto segurou e sumiu há N dias
        'madrugada_dias_fora': 7,          # aviso da madrugada que não aparece há N dias fecha
        'validar_semanas_atras': 3,        # prova com o histórico: triagem da pauta de N semanas atrás x as seguintes
    },
    'conserto': {                          # fase 3: um agente conserta as faixas "conserta" e "investiga"
        'ligado': False,
        'comando': [],                     # o agente: recebe o pedido no stdin, roda na cópia de trabalho ({pasta});
                                           # precisa poder ler e editar arquivos. Sai 75 = sem cota (adia).
        'dir_extra': ['--add-dir', '{dir}'],  # argumentos por pasta extra de leitura (registro da rotina)
        'revisor': [],                     # revisor independente: pedido no stdin, devolve {"aprova", "motivo", "cobertos"};
                                           # vazio = nada é aplicado sozinho
        'revisor_cwd': '',
        'revisao': 'estrita',              # 'estrita' = na dúvida, reprova; 'bloqueia' = só reprova defeito concreto, vê as
                                           # objeções anteriores, e o resto vira ressalva no relatório
        'faixas': ['conserta', 'investiga'],
        'ignorar': [],                     # projetos em que o agente não mexe
        'apelidos': {},                    # nome no título → pasta do projeto (ex.: {explicavideo = "explicavideos"})
        'proibidos': [],                   # padrões de arquivo além dos fixos (segredos, workflows, ganchos)
        'max_por_rodada': 3,
        'max_por_semana': 12,              # chamadas do agente por semana (segunda a domingo)
        'max_tentativas': 2,               # depois disso o item sobe para você
        'max_linhas': 300,                 # teto do diff (linhas mudadas)
        'avisar': 'sempre',                # 'sempre' = fim de cada rodada; 'precisa' = só quando algo depende de você
        'timeout': 1500,
        'timeout_revisor': 600,
        'timeout_testes': 600,
    },
    'painel': {
        'enderecos': ['127.0.0.1'],
        'porta': 8810,
        'link': '',                        # endereço que vai no aviso; vazio = http://127.0.0.1:<porta>/
        'critica_comando': [],             # roda quando a pessoa critica algo criado; {grupo} {titulo} {link} {texto}
                                           # são trocados em cada argumento; vazio = só grava em comentarios.json
    },
}


def caminho_config():
    return Path(os.environ.get('ZELADOR_CONFIG', '~/.config/zelador/zelador.toml')).expanduser()


def mesclar(base, extra):
    out = copy.deepcopy(base)
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = mesclar(out[k], v)
        else:
            out[k] = v
    return out


def carregar(caminho=None):
    p = Path(caminho).expanduser() if caminho else caminho_config()
    dados = tomllib.loads(p.read_text()) if p.is_file() else {}
    cfg = mesclar(PADRAO, dados)
    cfg['_arquivo'] = str(p)
    cfg['_existe'] = p.is_file()
    return cfg


def raizes(cfg):
    return [Path(r).expanduser() for r in cfg['geral']['raizes']]


def hub(cfg):
    h = cfg['geral'].get('hub')
    return Path(h).expanduser() if h else raizes(cfg)[0]


def dados(cfg, *sub):
    p = Path(cfg['geral']['dados']).expanduser().joinpath(*sub)
    p.mkdir(parents=True, exist_ok=True)
    return p


def link_painel(cfg):
    return cfg['painel']['link'] or f"http://127.0.0.1:{cfg['painel']['porta']}/"


def toml_valor(v):
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str):
        return '"' + v.replace('\\', '\\\\').replace('"', '\\"') + '"'
    if isinstance(v, list):
        return '[' + ', '.join(toml_valor(x) for x in v) + ']'
    if isinstance(v, dict):
        return '{' + ', '.join(f'{k} = {toml_valor(x)}' for k, x in v.items()) + '}'
    raise TypeError(v)


def escrever(cfg, caminho, comentarios=None):
    """Grava só as seções/chaves conhecidas, com um comentário por seção."""
    comentarios = comentarios or {}
    linhas = [f'# zelador {VERSAO} — gerado por `zelador iniciar --aplicar`. Edite à vontade.', '']
    for secao, chaves in PADRAO.items():
        if comentarios.get(secao):
            linhas.append(f'# {comentarios[secao]}')
        linhas.append(f'[{secao}]')
        for k in chaves:
            linhas.append(f'{k} = {toml_valor(cfg[secao][k])}')
        linhas.append('')
    p = Path(caminho).expanduser()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('\n'.join(linhas))
    return p
