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

PALAVRAS = {**dict.fromkeys(('sim', 's', 'aprovar', 'aprova', 'aprovado', 'faz', 'fazer', 'pode', 'ok'), 'aprovar'),
            **dict.fromkeys(('nao', 'n', 'recusar', 'recusa', 'tira', 'tirar', 'fecha', 'fechar'), 'recusar'),
            **dict.fromkeys(('depois', 'adiar', 'adia', 'espera', 'esperar'), 'adiar'),
            **dict.fromkeys(('analisar', 'analisa', 'analise'), 'analisar')}
NOMES = {'aprovar': 'sim, fazer', 'recusar': 'não, saiu da pauta', 'adiar': 'depois, volta na próxima semana',
         'analisar': 'analisar antes'}


def _curto(texto, teto):
    t = re.sub(r'\s+', ' ', re.sub(r'\*\*|`', '', texto)).strip(' -—·')
    return t if len(t) <= teto else t[:teto].rsplit(' ', 1)[0].rstrip(' ,.;:(') + '…'


def _arquivo(cfg):
    return config.dados(cfg) / 'decidir.json'


def montar(cfg, maximo=5):
    """Escolhe os itens da pauta atual e guarda a numeração: a mesma semana devolve sempre os mesmos números."""
    pauta = painel.pauta_atual(cfg)
    lista = painel.ler(_arquivo(cfg), {})
    if lista.get('semana') == pauta['semana'] and lista.get('itens'):
        return lista
    dec = painel.ler(config.dados(cfg) / 'decisoes.json', {})
    ordem = {'alta': 0, 'média': 1, 'baixa': 2}
    abertos = [i for i in pauta['itens'] if i.get('faixa') == 'voce' and
               ((dec.get(i['id']) or {}).get('decisao') in (None, '') or i.get('adiado_em'))]
    abertos.sort(key=lambda i: (bool(i.get('adiado_em')), ordem.get(i.get('gravidade'), 3), -i.get('semanas_pendente', 0)))
    lista = {'semana': pauta['semana'], 'de_fora': max(0, len(abertos) - maximo), 'itens': [
        {'n': n, 'id': i['id'], 'titulo': _curto(i['titulo'], 110),
         'resumo': '' if i['fonte'] == 'pendências paradas' else _curto(i.get('proposta_simples') or i.get('proposta') or '', 170)}
        for n, i in enumerate(abertos[:maximo], 1)]}
    _arquivo(cfg).write_text(json.dumps(lista, ensure_ascii=False, indent=1))
    return lista


def texto(cfg, lista):
    """A mensagem da semana; vazia quando nada depende da pessoa."""
    if not lista['itens']:
        return ''
    linhas = [f"🧠 Zelador: {len(lista['itens'])} coisa(s) que só você decide (pauta de "
              f"{dt.date.fromisoformat(lista['semana']):%d/%m})", '']
    for i in lista['itens']:
        linhas.append(f"{i['n']}. {i['titulo']}" + (f"\n    {i['resumo']}" if i['resumo'] else ''))
    linhas += ['', 'Responda assim: zelador 1 sim, 2 não, 3 depois',
               'Sem resposta, nada é feito e elas voltam na próxima semana.']
    if lista['de_fora']:
        linhas.append(f"Outras {lista['de_fora']} estão no painel: {config.link_painel(cfg)}")
    return '\n'.join(linhas)


def interpretar(resposta, numeros):
    """({número: decisão}, [o que não deu para entender])."""
    t = ''.join(c for c in unicodedata.normalize('NFD', resposta.lower()) if not unicodedata.combining(c))
    t = re.sub(r'^\s*/?zelador\b[\s:,]*', '', t)
    ops = '|'.join(sorted(PALAVRAS, key=len, reverse=True))
    out, nao, espera = {}, [], []
    for parte in re.split(rf'[,;\n]+|\s+e\s+|\s+(?=(?:\d+|tod[oa]s|tudo)\s*[:=-]?\s*(?:{ops})\b)', t):
        parte = parte.strip(' .!')
        if not parte:
            continue
        if re.fullmatch(r'\d+(\s+\d+)*', parte):  # "1, 3 sim": os números esperam a decisão que vem depois
            espera += [int(x) for x in parte.split()]
            continue
        m = re.fullmatch(rf'(tod[oa]s|tudo|\d+(?:\s+\d+)*)?\s*[:=-]?\s*({ops})', parte)
        if not m or (not m.group(1) and not espera and len(numeros) != 1):
            nao.append(parte)
            continue
        alvo = m.group(1) or ''
        ns = numeros if alvo[:1] == 't' else [int(x) for x in alvo.split()] or ([] if espera else numeros)
        for n in espera + list(ns):
            if n in numeros:
                out[n] = PALAVRAS[m.group(2)]
            else:
                nao.append(f'item {n} (não está na lista)')
        espera = []
    return out, nao + [f'item {n} sem decisão' for n in espera]


def aplicar(cfg, resposta):
    """Grava as decisões, manda as aprovadas para as pendências e devolve a confirmação."""
    lista = painel.ler(_arquivo(cfg), {})
    itens = {i['n']: i for i in lista.get('itens', [])}
    if not itens:
        return 'Não há lista de decisões aberta.'
    decisoes, nao = interpretar(resposta, list(itens))
    linhas = []
    for n, d in sorted(decisoes.items()):
        if painel.decidir(cfg, {'id': itens[n]['id'], 'decisao': d}):
            itens[n]['decisao'] = d
            linhas.append(f"{n}. {NOMES[d]}: {itens[n]['titulo'][:80]}")
        else:
            linhas.append(f"{n}. já tinha saído da pauta: {itens[n]['titulo'][:80]}")
    if decisoes:
        _arquivo(cfg).write_text(json.dumps(lista, ensure_ascii=False, indent=1))
        painel.fechar(cfg, aviso=False)
        painel.ciencia(cfg, aviso=False)
    faltam = [str(n) for n, i in itens.items() if not i.get('decisao')]
    return '\n'.join((['Anotado:'] + linhas if linhas else ['Nada foi gravado.']) +
                     ([f"Não entendi: {'; '.join(nao)}. Exemplo: 1 sim, 2 não, 3 depois"] if nao else []) +
                     ([f"Sem decisão: {', '.join(faltam)} (voltam na próxima semana)"] if faltam else []))
