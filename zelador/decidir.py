"""Decidir pelo chat: a pauta manda poucos itens numerados, só os que dependem da pessoa, e ela responde
"1 sim, 2 não, 3 depois". O painel continua valendo; as decisões vão para o mesmo lugar.

  sim    = aprovar (entra nas pendências como "Fazer")      não    = tirar da pauta por algumas semanas
  depois = volta na pauta da próxima semana                 analisar = entra nas pendências como "Analisar antes"
"""
import datetime as dt
import json
import re
import unicodedata

from . import config, painel

PALAVRAS = {**dict.fromkeys(('sim', 's', 'yes', 'y', 'si', 'aprovar', 'aprova', 'aprovado', 'faz', 'fazer', 'pode', 'ok'), 'aprovar'),
            **dict.fromkeys(('nao', 'n', 'no', 'recusar', 'recusa', 'tira', 'tirar', 'fecha', 'fechar'), 'recusar'),
            **dict.fromkeys(('depois', 'later', 'despues', 'adiar', 'adia', 'espera', 'esperar'), 'adiar'),
            **dict.fromkeys(('analisar', 'analisa', 'analise'), 'analisar')}
NOMES = {'aprovar': 'sim, fazer', 'recusar': 'não, saiu da pauta', 'adiar': 'depois, volta na próxima semana',
         'analisar': 'analisar antes'}


def _curto(texto, teto):
    t = re.sub(r'\s+', ' ', re.sub(r'\*\*|`', '', texto)).strip(' -—·')
    return t if len(t) <= teto else t[:teto].rsplit(' ', 1)[0].rstrip(' ,.;:(') + '…'


def _arquivo(cfg):
    return config.dados(cfg) / 'decidir.json'


def _listas(cfg):
    """{'ultimo': número já usado, 'listas': [mais antiga … mais nova]}. Os números nunca se repetem: resposta atrasada
    cai no item que a pessoa leu, nunca no que tomou o lugar dele."""
    d = painel.ler(_arquivo(cfg), {})
    if d.get('itens'):  # formato da primeira versão: uma lista só
        d = {'ultimo': max(i['n'] for i in d['itens']), 'listas': [d]}
    return d if d.get('listas') else {'ultimo': d.get('ultimo', 0), 'listas': []}


def montar(cfg, maximo=5):
    """Escolhe até 5 itens da pauta atual e guarda a numeração: a mesma semana devolve sempre os mesmos números."""
    maximo = min(max(int(maximo), 0), 5)
    pauta, guardado = painel.pauta_atual(cfg), _listas(cfg)
    if guardado['listas'] and guardado['listas'][-1]['semana'] == pauta['semana'] and guardado['listas'][-1]['itens']:
        return guardado['listas'][-1]
    dec = painel.ler(config.dados(cfg) / 'decisoes.json', {})
    # consertado sai da lista; consertado que ainda deixou uma pergunta para a pessoa (`subiu`) fica
    feitos = {k for k, e in painel.ler(config.dados(cfg) / 'consertos.json', {}).items() if e.get('consertado') and not e.get('subiu')}
    ordem = {'alta': 0, 'média': 1, 'baixa': 2}
    abertos = [i for i in pauta['itens'] if i.get('faixa') == 'voce' and i['id'] not in feitos and
               ((dec.get(i['id']) or {}).get('decisao') in (None, '') or i.get('adiado_em'))]
    abertos.sort(key=lambda i: (bool(i.get('adiado_em')), ordem.get(i.get('gravidade'), 3), -i.get('semanas_pendente', 0)))
    lista = {'semana': pauta['semana'], 'de_fora': max(0, len(abertos) - maximo), 'itens': [
        {'n': n, 'id': i['id'], 'titulo': _curto(i['titulo'], 110),
         'resumo': '' if i['fonte'] == 'pendências paradas' else _curto(i.get('proposta_simples') or i.get('proposta') or '', 170)}
        for n, i in enumerate(abertos[:maximo], guardado['ultimo'] + 1)]}
    if lista['itens']:
        guardado = {'ultimo': lista['itens'][-1]['n'], 'listas': [*guardado['listas'], lista][-8:]}
        _arquivo(cfg).write_text(json.dumps(guardado, ensure_ascii=False, indent=1))
    return lista


def texto(cfg, lista):
    """A mensagem da semana; vazia quando nada depende da pessoa."""
    if not lista['itens']:
        return ''
    linhas = [f"🧠 Zelador: {len(lista['itens'])} coisa(s) que só você decide (pauta de "
              f"{dt.date.fromisoformat(lista['semana']):%d/%m})", '']
    for i in lista['itens']:
        linhas.append(f"{i['n']}. {i['titulo']}" + (f"\n    {i['resumo']}" if i['resumo'] else ''))
    exemplo = ', '.join(f"{i['n']} {p}" for i, p in zip(lista['itens'], ('sim', 'não', 'depois')))
    linhas += ['', f'Responda assim: zelador {exemplo}',
               'Sem resposta, nada é feito e elas voltam na próxima semana.']
    if lista.get('de_fora'):
        linhas.append(f"Outras {lista['de_fora']} estão no painel: {config.link_painel(cfg)}")
    return '\n'.join(linhas)


def interpretar(resposta, numeros, todos=None):
    """({número: decisão}, [o que não deu para entender])."""
    return _ler(resposta, numeros, todos)[:2]


def _ler(resposta, numeros, todos=None):
    """Como `interpretar`, mais o conjunto de números em dúvida. `todos` = os números da lista mais nova (o "todos" vale
    para ela). Número com dúvida ou com duas respostas diferentes não é gravado."""
    todos = numeros if todos is None else todos
    t = ''.join(c for c in unicodedata.normalize('NFD', resposta.lower()) if not unicodedata.combining(c))
    t = re.sub(r'^\s*/?zelador\b[\s:,]*', '', t)
    ops = '|'.join(sorted(PALAVRAS, key=len, reverse=True))
    out, nao, espera, conflito, duvida = {}, [], [], set(), set()
    for parte in re.split(rf'[,;\n]+|\s+e\s+|\s+(?=(?:\d+|tod[oa]s|tudo)\s*[:=-]?\s*(?:{ops})\b)', t):
        parte = parte.strip(' .!')
        if not parte:
            continue
        if re.fullmatch(r'\d+(\s+\d+)*', parte):  # "1, 3 sim": os números esperam a decisão que vem depois
            espera += [int(x) for x in parte.split()]
            continue
        m = re.fullmatch(rf'(tod[oa]s|tudo|\d+(?:\s+\d+)*)?\s*[:=-]?\s*({ops})', parte)
        if not m or (not m.group(1) and not espera and len(todos) != 1):
            nao += [f'item {n} sem decisão' for n in espera] + [parte]
            duvida |= set(espera)
            espera = []  # "1, talvez, 2 sim": o 1 ficou em dúvida, não vai de carona no sim do 2
            duvida |= {int(x) for x in re.findall(r'\d+', parte)}  # "1 sim, 1 não sei": o 1 também não vale
            continue
        alvo = m.group(1) or ''
        ns = todos if alvo[:1] == 't' else [int(x) for x in alvo.split()] or ([] if espera else todos)
        for n in espera + list(ns):
            if n not in numeros:
                nao.append(f'item {n} (não está na lista)')
            elif out.get(n, PALAVRAS[m.group(2)]) != PALAVRAS[m.group(2)]:
                conflito.add(n)
            else:
                out[n] = PALAVRAS[m.group(2)]
        espera = []
    nao += [f'item {n} sem decisão' for n in espera] + [f'item {n} com duas respostas diferentes' for n in sorted(conflito)]
    duvida |= conflito | set(espera)
    return {n: d for n, d in out.items() if n not in duvida}, nao, duvida


def aplicar(cfg, resposta):
    """Grava as decisões, manda as aprovadas para as pendências e devolve a confirmação."""
    guardado = _listas(cfg)
    if not guardado['listas']:
        return 'Não há lista de decisões aberta.'
    itens = {i['n']: i for l in guardado['listas'] for i in l['itens']}
    ultima = [i['n'] for i in guardado['listas'][-1]['itens']]
    dec = painel.ler(config.dados(cfg) / 'decisoes.json', {})
    semana = painel.pauta_atual(cfg)['semana']
    decisoes, nao, duvida = _ler(resposta, list(itens), ultima)
    incertos = {itens[n]['id'] for n in duvida if n in itens}  # a dúvida num número vale para o item em qualquer semana
    decisoes = {n: d for n, d in decisoes.items() if itens[n]['id'] not in incertos}
    por_id = {}
    for n, d in decisoes.items():  # o mesmo item pode ter um número em cada semana
        por_id.setdefault(itens[n]['id'], {})[n] = d
    for ns in por_id.values():
        if len(set(ns.values())) > 1:
            nao.append(f"itens {' e '.join(map(str, sorted(ns)))} são o mesmo, com respostas diferentes")
            decisoes = {n: d for n, d in decisoes.items() if n not in ns}
    linhas, gravou = [], False
    for n, d in sorted(decisoes.items()):
        i, ja = itens[n], dec.get(itens[n]['id']) or {}
        titulo = i['titulo'][:80]
        do_painel = ja.get('decisao') and ja['decisao'] != d and ja.get('via') != 'chat' and \
            not (ja['decisao'] == 'adiar' and ja.get('semana', '') < semana)
        if do_painel:  # decisão tomada no painel depois da mensagem: o chat não passa por cima
            linhas.append(f"{n}. não mudei, já está decidido no painel ({NOMES[ja['decisao']]}): {titulo}")
        elif ja.get('decisao') == d and ja.get('semana') == semana:
            i['decisao'] = d
            linhas.append(f'{n}. já estava assim ({NOMES[d]}): {titulo}')
        elif painel.decidir(cfg, {'id': i['id'], 'decisao': d, 'nota': ja.get('nota', ''),
                                  'via': ja.get('via', 'painel') if ja.get('decisao') == d else 'chat'}):
            i['decisao'], gravou = d, True
            linhas.append(f'{n}. {NOMES[d]}: {titulo}')
        else:
            linhas.append(f'{n}. já tinha saído da pauta: {titulo}')
    if gravou:
        _arquivo(cfg).write_text(json.dumps(guardado, ensure_ascii=False, indent=1))
        painel.fechar(cfg, aviso=False)
        painel.ciencia(cfg, aviso=False)
    faltam = [str(n) for n in ultima if not itens[n].get('decisao') and not (dec.get(itens[n]['id']) or {}).get('decisao')]
    return '\n'.join((['Anotado:' if gravou else 'Nada foi gravado:'] + linhas if linhas else ['Nada foi gravado.']) +
                     ([f"Não entendi: {'; '.join(nao)}. Exemplo: {ultima[0]} sim"] if nao else []) +
                     ([f"Sem decisão: {', '.join(faltam)} (voltam na próxima semana)"] if faltam else []))
