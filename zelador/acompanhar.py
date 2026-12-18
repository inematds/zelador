"""Acompanhamento das propostas entre semanas: histórico, pendentes que acumulam, situação e evolução.

historico.json  {id: {fonte, titulo, gravidade, semanas: [AAAA-MM-DD, ...]}} — só as semanas em que a FONTE
                gerou o item (carregado não conta: é o que permite ver se ele sumiu de verdade)
ciencia.json    {semana: quando} — a pessoa leu a pauta da semana (o painel fica vermelho até isso)

Situações de um item:
  pendente   sem decisão; acumula de semana a semana até alguém decidir
  adiada     decidida como "adiar": volta na semana seguinte, como pendente marcada
  aprovada   aprovada (ou "analisar") e o problema ainda aparece, sem ocorrência nova depois da aprovação
  voltou     aprovada, mas apareceu ocorrência nova depois da aprovação: o conserto não segurou
  resolvida  não aparece mais na fonte (com ou sem decisão)
  recusada   recusada
"""
import datetime as dt
import json
import re
import sqlite3
import subprocess
from collections import Counter
from pathlib import Path

from . import config, controle

# Fontes em que "sumiu da fonte" quer dizer resolvido (o arquivo de origem fechou o item).
FECHAM_NA_FONTE = ('limites', 'pendências paradas')
SITUACOES = ('pendente', 'adiada', 'aprovada', 'voltou', 'resolvida', 'recusada')


def ler(p, padrao):
    try:
        return json.loads(p.read_text()) if p.is_file() else padrao
    except ValueError:
        return padrao


def pautas(cfg):
    """Todas as pautas gravadas, da mais antiga para a mais nova."""
    return [ler(p, {}) for p in sorted(config.dados(cfg, 'pautas').glob('*.json'))]


def carregar_historico(cfg):
    """Histórico das semanas; na primeira vez é reconstruído das pautas já gravadas."""
    arq = config.dados(cfg) / 'historico.json'
    if arq.is_file():
        return ler(arq, {})
    h = {}
    for p in pautas(cfg):
        for it in p.get('itens', []):
            if not it.get('carregado'):
                registrar(h, it, p['semana'])
    return h


# Fontes de oportunidade (ideias de melhoria), não de problema: ficam fora do gráfico de evolução e do
# "o que mudou por causa das suas decisões", porque sair da fonte não quer dizer que algo foi consertado.
SO_PROPOSTA = {'ordem de grandeza'}


def tipo(it):
    """problema (entra nas contas e no gráfico), critica (a pessoa conferir) ou licao (virar regra)."""
    return 'licao' if it.get('licao') else 'critica' if it.get('conferir') else 'problema'


def registrar(h, it, semana):
    e = h.setdefault(it['id'], {'fonte': it['fonte'], 'titulo': it['titulo'], 'semanas': []})
    e.update(fonte=it['fonte'], titulo=it['titulo'], gravidade=it.get('gravidade', 'média'), tipo=tipo(it))
    if semana not in e['semanas']:
        e['semanas'] = sorted(e['semanas'] + [semana])


def salvar_historico(cfg, h):
    (config.dados(cfg) / 'historico.json').write_text(json.dumps(h, ensure_ascii=False, indent=1))


def carregar_pendentes(anterior, atuais_ids, dec):
    """Itens da pauta anterior sem decisão (ou adiados) que a fonte não gerou desta vez: continuam na pauta.

    Limites e pendências que somem foram fechados no arquivo de origem: esses não voltam (estão resolvidos).
    """
    out = []
    for it in (anterior or {}).get('itens', []):
        d = (dec.get(it['id']) or {}).get('decisao')
        if it['id'] in atuais_ids or d not in (None, '', 'adiar') or it['fonte'] in FECHAM_NA_FONTE:
            continue
        # Lição já está no arquivo dela; crítica com correção registrada já andou: nenhuma vira fila infinita.
        if it.get('licao') or (it.get('conferir') and not str(it.get('correcao', '')).lower().startswith('pendente')):
            continue
        novo = {k: v for k, v in it.items() if k not in ('ja_aprovado',)}
        novo['carregado'] = True
        novo.setdefault('fora_da_fonte_desde', anterior['semana'] if not it.get('carregado') else
                        it.get('fora_da_fonte_desde', anterior['semana']))
        out.append(novo)
    return out


def ultima_ocorrencia(it):
    """Data da ocorrência mais recente de uma falha que volta (dos consertos), ou None."""
    datas = [c['data'] for c in it.get('consertos', []) if c.get('data')]
    return max(datas) if datas else None


def situacao(it_id, h, dec, semana_atual, item_atual=None):
    """Situação de um item, olhando decisão, histórico e o item da pauta atual (se houver)."""
    e = h.get(it_id, {})
    semanas = e.get('semanas', [])
    na_fonte = semana_atual in semanas
    d = dec.get(it_id) or {}
    decisao, quando = d.get('decisao'), (d.get('quando') or '')[:10]
    if decisao == 'recusar':
        return 'recusada'
    if decisao in ('aprovar', 'analisar'):
        if not na_fonte:
            return 'resolvida'
        if e.get('fonte') == 'falhas que voltam':
            ult = ultima_ocorrencia(item_atual or {})
            return 'voltou' if ult and ult > quando else 'aprovada'
        if e.get('fonte') in FECHAM_NA_FONTE:
            return 'aprovada'
        # fonte de janela (madrugadas, grupos, relatórios): reaparecer numa semana depois da decisão = voltou
        return 'voltou' if any(s > (d.get('semana') or quando) for s in semanas) else 'aprovada'
    if not na_fonte and e.get('fonte') in FECHAM_NA_FONTE:
        return 'resolvida'
    if item_atual is None:
        # Fora da pauta atual e sem decisão: não foi carregado (aviso avulso que virou grupo, lição antiga).
        # Não é pendente de verdade — a pendência viva está na pauta.
        return 'arquivada'
    return 'adiada' if decisao == 'adiar' else 'pendente'


def semanas_pendente(it_id, h, semana_atual):
    """Há quantas pautas o item está esperando decisão (contando a atual)."""
    s = h.get(it_id, {}).get('semanas', [])
    primeira = s[0] if s else semana_atual
    return max(1, sum(1 for _ in _semanas_entre(primeira, semana_atual)))


def _semanas_entre(a, b):
    da, db = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
    while da <= db:
        yield da
        da += dt.timedelta(days=7)


def evolucao(cfg, h):
    """Por pauta: novos, resolvidos (saíram da fonte), voltaram (reapareceram) e pendentes acumulados.

    O total de itens NÃO entra: ele sobe quando uma fonte nova é ligada, sem que nada tenha piorado.
    """
    datas = sorted({s for e in h.values() for s in e.get('semanas', [])})
    dec = ler(config.dados(cfg) / 'decisoes.json', {})
    # "Esperando decisão" sai da própria pauta daquela data (com os carregados), para bater com o painel.
    # Crítica e lição não são problemas do sistema: ficam fora da evolução.
    na_pauta = {p.get('semana'): {i['id'] for i in p.get('itens', []) if tipo(i) == 'problema'
                                  and i.get('fonte') not in SO_PROPOSTA} for p in pautas(cfg)}
    out, vistos, antes = [], set(), set()
    for s in datas:
        agora = {i for i, e in h.items() if s in e.get('semanas', []) and e.get('tipo', 'problema') == 'problema'
                 and e.get('fonte') not in SO_PROPOSTA}
        novos = agora - vistos
        voltaram = (agora - antes) & vistos
        resolvidos = antes - agora
        decididos_ate = {i for i, d in dec.items() if (d.get('quando') or '')[:10] <= s and d.get('decisao')
                         and d.get('decisao') != 'adiar'}
        pend = len(na_pauta.get(s, agora) - decididos_ate)
        out.append({'semana': s, 'novos': len(novos), 'resolvidos': len(resolvidos), 'voltaram': len(voltaram),
                    'pendentes': pend})
        vistos |= agora
        antes = agora
    return out


def consertos(grupo):
    """Cada ocorrência de uma falha que volta, em ordem, dizendo se a correção daquela vez segurou.

    Uma correção "não segurou" quando o mesmo erro aparece de novo depois dela.
    """
    datadas = [(controle.data_de(r.get('data') or ''), r) for r in grupo]
    oc = sorted(((d.isoformat(), r) for d, r in datadas if d), key=lambda x: (x[0], x[1]['arquivo'], -x[1]['linha']))
    out = []
    for n, (data, r) in enumerate(oc):
        prox = oc[n + 1][0] if n + 1 < len(oc) else None
        out.append({'n': n + 1, 'data': data, 'correcao': (r.get('correcao') or '')[:220],
                    'segurou': prox is None, 'voltou_em': prox})
    return out


def retentativas(cfg, hoje=None):
    """Lê bancos SQLite configurados e mede se tentar de novo adiantou, por tarefa.

    Config `pauta.retentativas = [{nome, banco, consulta, dias}]`: a consulta devolve linhas
    (tarefa, tentativas, ok, erro) — ok = 1 terminou bem, 0 falhou —, com `?` para o início da janela
    (epoch em segundos). O banco é aberto só para leitura.
    """
    hoje = hoje or dt.date.today()
    tabela = []
    for fonte in cfg['pauta'].get('retentativas', []):
        banco = Path(fonte['banco']).expanduser()
        if not banco.is_file():
            continue
        desde = int(dt.datetime.combine(hoje - dt.timedelta(days=fonte.get('dias', 90)), dt.time()).timestamp())
        con = sqlite3.connect(f'file:{banco}?mode=ro', uri=True, timeout=10)
        try:
            linhas = con.execute(fonte['consulta'], (desde,)).fetchall()
        finally:
            con.close()
        por = {}
        for tarefa, tent, ok, erro in linhas:
            t = por.setdefault(tarefa, {'fonte': fonte['nome'], 'tarefa': tarefa, 'ok_1': 0, 'ok_2': 0, 'ok_3': 0,
                                        'falhou_1': 0, 'falhou_repetindo': 0, 'erros': Counter()})
            tent = max(1, int(tent or 1))
            if ok:
                t['ok_1' if tent == 1 else 'ok_2' if tent == 2 else 'ok_3'] += 1
            else:
                t['falhou_1' if tent == 1 else 'falhou_repetindo'] += 1
                if erro:
                    t['erros'][str(erro)[:120]] += 1
        for t in por.values():
            salvos, repetiu = t['ok_2'] + t['ok_3'], t['ok_2'] + t['ok_3'] + t['falhou_repetindo']
            if not repetiu:
                continue
            erro, n_erro = (t['erros'].most_common(1) or [('', 0)])[0]
            total_falhas = t['falhou_1'] + t['falhou_repetindo']
            t.update(repetiu=repetiu, salvos=salvos, taxa=round(100 * salvos / repetiu),
                     erro_comum=erro, erro_comum_pct=round(100 * n_erro / total_falhas) if total_falhas else 0)
            del t['erros']
            tabela.append(t)
    tabela.sort(key=lambda t: -t['repetiu'])
    return tabela


def _id_criado(grupo, titulo, link):
    import hashlib
    return hashlib.sha1(f'{grupo}|{titulo}|{link}'.encode()).hexdigest()[:10]


def _web(remoto):
    """URL do remoto git em forma de página (git@host:dono/repo.git → https://host/dono/repo)."""
    r = remoto.strip()
    m = re.match(r'git@([^:]+):(.+?)(\.git)?$', r)
    if m:
        return f'https://{m.group(1)}/{m.group(2)}'
    return re.sub(r'\.git$', '', re.sub(r'//[^@/]+@', '//', r)) if r.startswith('http') else ''


def repos_novos(cfg, desde):
    """Repositórios git das raízes cujo primeiro commit é desta semana."""
    out = []
    for raiz in config.raizes(cfg):
        if not raiz.is_dir():
            continue
        for d in sorted(raiz.iterdir()):
            if not (d / '.git').exists():
                continue
            try:
                r = subprocess.run(['git', '-C', str(d), 'log', '--reverse', '--format=%cs', '--max-count=100000'],
                                   capture_output=True, text=True, timeout=20)
                primeiro = r.stdout.split('\n', 1)[0].strip()
                if not primeiro or primeiro < desde:
                    continue
                remoto = subprocess.run(['git', '-C', str(d), 'remote', 'get-url', 'origin'],
                                        capture_output=True, text=True, timeout=10).stdout
            except Exception:
                continue
            out.append({'titulo': d.name, 'link': _web(remoto), 'quando': primeiro, 'grupo': 'repositórios novos'})
    return out


def criados(cfg, hoje=None):
    """O que foi criado na semana, por grupo: repositórios novos e o que as fontes configuradas listarem."""
    hoje = hoje or dt.date.today()
    desde = f'{hoje - dt.timedelta(days=7):%F}'
    linhas, erros = [], []
    if cfg['pauta'].get('criados_repos'):
        linhas += repos_novos(cfg, desde)
    for f in cfg['pauta'].get('criados', []):
        try:
            if f.get('banco'):
                banco = Path(f['banco']).expanduser()
                if not banco.is_file():
                    continue
                con = sqlite3.connect(f'file:{banco}?mode=ro', uri=True, timeout=10)
                try:
                    for titulo, link, quando, grupo in con.execute(f['consulta'], (desde,)).fetchall():
                        linhas.append({'titulo': titulo, 'link': link, 'quando': str(quando)[:16],
                                       'grupo': grupo or f['nome']})
                finally:
                    con.close()
            elif f.get('jsonl') or f.get('comando'):
                if f.get('comando'):  # o comando imprime uma linha JSON por item; recebe o início da semana no fim
                    r = subprocess.run([*f['comando'], desde], capture_output=True, text=True, timeout=60)
                    if r.returncode != 0:
                        raise RuntimeError((r.stderr or r.stdout).strip()[:200] or f'saída {r.returncode}')
                    texto = r.stdout
                else:
                    arq = Path(f['jsonl']).expanduser()
                    if not arq.is_file():
                        continue
                    texto = arq.read_text(errors='replace')
                for l in texto.splitlines():
                    try:
                        o = json.loads(l)
                    except ValueError:
                        continue
                    quando = str(o.get(f.get('quando', 'quando'), ''))
                    if quando[:10] < desde:
                        continue
                    grupo = o.get(f['grupo']) if f.get('grupo') else None
                    linhas.append({'titulo': str(o.get(f.get('titulo', 'titulo'), ''))[:200],
                                   'link': str(o.get(f.get('link', 'link'), '')), 'quando': quando[:16].replace('T', ' '),
                                   'grupo': f"{f['nome']} · {grupo}" if grupo else f['nome']})
        except Exception as e:
            erros.append(f"{f.get('nome', '?')}: {e}")
    grupos = {}
    for l in linhas:
        l['id'] = _id_criado(l['grupo'], l['titulo'], l['link'])
        grupos.setdefault(l['grupo'], []).append(l)
    saida = [{'grupo': g, 'itens': sorted(v, key=lambda x: x['quando'], reverse=True)} for g, v in grupos.items()]
    saida.sort(key=lambda g: (g['grupo'] != 'repositórios novos', -len(g['itens'])))
    return saida, erros


def comentar(cfg, corpo, achar_item):
    """Gostei / crítica sobre algo criado. Crítica roda o `painel.critica_comando`, se houver."""
    it = achar_item(corpo.get('id'))
    if not it or corpo.get('reacao') not in ('gostei', 'critica'):
        return None
    texto = str(corpo.get('texto', ''))[:2000]
    if corpo['reacao'] == 'critica' and not texto.strip():
        return {'erro': 'escreva a crítica'}
    arq = config.dados(cfg) / 'comentarios.json'
    c = ler(arq, {})
    c[it['id']] = {'reacao': corpo['reacao'], 'texto': texto, 'quando': dt.datetime.now().isoformat(timespec='minutes'),
                   'grupo': it['grupo'], 'titulo': it['titulo'], 'link': it['link']}
    arq.write_text(json.dumps(c, ensure_ascii=False, indent=1))
    saida = ''
    cmd = cfg['painel'].get('critica_comando') or []
    if corpo['reacao'] == 'critica' and cmd:
        troca = {'{grupo}': it['grupo'], '{titulo}': it['titulo'], '{link}': it['link'], '{texto}': texto}
        args = []
        for a in cmd:
            for k, v in troca.items():
                a = a.replace(k, v)
            args.append(a)
        try:
            r = subprocess.run(args, capture_output=True, text=True, timeout=60)
            saida = (r.stdout or r.stderr).strip()[:300]
            c[it['id']]['registrado'] = r.returncode == 0
        except Exception as e:
            saida = f'não registrou: {e}'
            c[it['id']]['registrado'] = False
        arq.write_text(json.dumps(c, ensure_ascii=False, indent=1))
    return {'ok': True, 'saida': saida, 'registrado': c[it['id']].get('registrado')}


def ciencia_pendente(cfg, semana=None):
    """Semana da pauta mais recente se ainda não teve ciência; None se já teve ou não há pauta."""
    ps = sorted(config.dados(cfg, 'pautas').glob('*.json'))
    if not ps:
        return None
    semana = semana or ps[-1].stem
    return None if semana in ler(config.dados(cfg) / 'ciencia.json', {}) else semana


def dar_ciencia(cfg, semana):
    arq = config.dados(cfg) / 'ciencia.json'
    c = ler(arq, {})
    c[semana] = dt.datetime.now().isoformat(timespec='minutes')
    arq.write_text(json.dumps(c, ensure_ascii=False, indent=1))
    return c[semana]
