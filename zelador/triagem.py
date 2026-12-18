"""Triagem da pauta em faixas: o que fecha sozinho, o que um agente conserta, o que precisa investigar e o que
só a pessoa decide. Fase 1 = SIMULAÇÃO: só anota `faixa` e `motivo` em cada item e grava um relatório; não fecha,
não conserta e não muda contagens, ids nem histórico. Sem IA: regras sobre os campos que as fontes já trazem.

Faixas:
  fecha      — barulho ou resolvido com prova (não voltou há N dias, uma noite só, lição que já está no arquivo)
  conserta   — trabalho com conserto conhecido (a crítica já diz o que fazer, a falha repetida já tem a trava a subir)
  investiga  — trabalho de agente que precisa ler o log antes de saber o conserto
  voce       — decisão: login/conta/cota, gasto, publicação, melhoria grande, pendência parada
  sem regra  — nenhuma regra pegou (conta à parte; não é empurrado para a pessoa)
"""
import datetime as dt
import json
import re
import subprocess
from pathlib import Path

from . import acompanhar, config

NOMES = {'fecha': 'fecha sozinho', 'conserta': 'agente conserta', 'investiga': 'agente investiga',
         'voce': 'só você', 'sem regra': 'sem regra'}
# Só a pessoa pode fazer: entrar numa conta, pagar, mudar plano. Vale para qualquer fonte.
SO_HUMANO = re.compile(r'(?i)\b(login|logar|relogar|deslog\w*|oauth|senha|2fa|captcha|n[ãa]o (?:é|sou) (?:um )?rob[ôo]|'
                       r'cr[ée]dito|saldo|pagamento|cobran[çc]a|plano pago|assinatura venceu|cart[ãa]o)\b')


def _dias(hoje, data):
    try:
        return (hoje - dt.date.fromisoformat(str(data)[:10])).days
    except ValueError:
        return None


def _texto(it):
    """Título e evidência (o que aconteceu); a proposta fica de fora porque usa termos genéricos ("login, limite")."""
    return ' '.join([it.get('titulo', '')] + [str(e) for e in it.get('evidencia', [])[:4]])


def classificar(it, hoje, t):
    """Devolve (faixa, motivo). `t` = config['triagem']."""
    f = it.get('fonte', '')
    if f in acompanhar.SO_PROPOSTA:
        return 'voce', 'melhoria grande de arquitetura: decisão sua (aprovar, recusar ou adiar)'
    if f == 'pendências paradas':
        return 'voce', 'pendência parada: só você sabe se ainda vale (fazer, marcar data ou fechar)'
    if f == 'limites':
        if SO_HUMANO.search(_texto(it)):
            return 'voce', 'barreira que só você destrava (conta, login, cota ou pagamento)'
        return 'investiga', 'barreira de ambiente: um agente tenta o caminho proposto e só sobe se precisar de você'
    if it.get('licao'):
        return 'fecha', 'lição já está no arquivo de lições e o agente lê; vira regra fixa só se repetir'
    if it.get('conferir'):  # crítica da pessoa
        if (it.get('correcao') or 'pendente') != 'pendente':
            return 'fecha', 'tem correção registrada: fecha quando um revisor independente confirmar (não quem corrigiu)'
        return 'conserta', 'crítica sua ainda sem correção: a ordem já foi dada, um agente aplica e registra'
    if SO_HUMANO.search(_texto(it)):
        return 'voce', 'o conserto passa por conta, login ou pagamento: só você'
    if f == 'falhas que voltam':
        cons = it.get('consertos') or []
        ult = acompanhar.ultima_ocorrencia(it)
        d = _dias(hoje, ult) if ult else None
        if cons and cons[-1].get('segurou') and d is not None and d >= t['fecha_dias_sem_voltar']:
            return 'fecha', f'o último conserto segurou e não voltou há {d} dias'
        if it.get('vezes', 0) >= 3:
            return 'conserta', (f"voltou {it.get('vezes')}× e as correções anotadas não seguraram: "
                                f"subir para trava automática (validador ou gancho), como a proposta diz")
        return 'investiga', 'falha que voltou poucas vezes: ler o registro antes de escolher o conserto'
    if f == 'madrugadas':
        if re.search(r'(?i)mem[óo]ria|oom|out of memory', it.get('titulo', '')):
            return 'investiga', 'falta de memória volta em ondas: um agente olha o que encheu a memória e põe o teto'
        fora = _dias(hoje, it.get('fora_da_fonte_desde')) if it.get('carregado') else None
        if fora is not None and fora >= t['madrugada_dias_fora']:
            return 'fecha', f'não apareceu mais nas noites dos últimos {fora} dias'
        if not it.get('membros') and it.get('noites', 0) <= 1 and it.get('vezes', 0) <= 1:
            return 'fecha', 'aconteceu numa noite só e não repetiu: barulho'
        return 'investiga', 'rotina falhou em várias noites: um agente lê o log, acha a causa e põe a proteção'
    if f == 'retentativas':
        return 'conserta', 'tentar de novo quase não salva: falhar na primeira com o motivo (conserto conhecido)'
    if f in [g['nome'] for g in t.get('_grupos', [])] or f in [r['nome'] for r in t.get('_relatorios', [])]:
        return 'investiga', 'falhas novas de um grupo ou monitor: um agente confere se alguma chega a quem usa'
    return 'sem regra', 'nenhuma regra da triagem pegou este tipo de item'


def _pasta(cfg, it):
    """Repositório do item, se der para saber sem IA."""
    raizes = config.raizes(cfg)
    for nome in it.get('projetos') or []:
        for r in raizes:
            if (r / nome).is_dir():
                return r / nome
    arq = (it.get('origem') or {}).get('arquivo')
    if arq:
        p = Path(arq).parent
        while p != p.parent:
            if (p / '.git').exists():
                return p
            p = p.parent
    return None


def prontidao(cfg, it, cache):
    """O que já se sabe, sem IA, sobre deixar um agente mexer: repo, testes, árvore limpa."""
    p = _pasta(cfg, it)
    if not p:
        return 'repositório não identificado'
    if p not in cache:
        testes = any((p / n).exists() for n in ('tests', 'test', 'testes')) or any(p.glob('test_*.py'))
        try:
            sujo = subprocess.run(['git', '-C', str(p), 'status', '--porcelain'], capture_output=True, text=True,
                                  timeout=20).stdout.strip() if (p / '.git').exists() else None
        except Exception:
            sujo = None
        cache[p] = (f"{p.name}: {'tem testes' if testes else 'sem testes'}, " +
                    ('sem git' if sujo is None else 'árvore limpa' if not sujo else
                     f'{len(sujo.splitlines())} arquivo(s) sem commit'))
    return cache[p]


def triar(cfg, itens, hoje):
    """Anota faixa e motivo em cada item (in place) e devolve o resumo da triagem."""
    t = {**cfg['triagem'], '_grupos': cfg['pauta']['grupos'], '_relatorios': cfg['pauta']['relatorios']}
    cache, por = {}, {k: [] for k in NOMES}
    for it in itens:
        faixa, motivo = classificar(it, hoje, t)
        it['faixa'], it['motivo_faixa'] = faixa, motivo
        if faixa in ('conserta', 'investiga'):
            it['prontidao'] = prontidao(cfg, it, cache)
        por[faixa].append(it)
    problemas = [i for i in itens if acompanhar.tipo(i) == 'problema' and i['fonte'] not in acompanhar.SO_PROPOSTA]
    base = {'abertos': len(problemas), 'repetidos': sum(1 for i in problemas if i['fonte'] == 'falhas que voltam'),
            'acumulados': sum(1 for i in problemas if i.get('carregado'))}
    return {'simulacao': True, 'contagem': {k: len(v) for k, v in por.items()}, 'linha_de_base': base,
            'exemplos': {k: [f"{i['titulo'][:90]} — {i['motivo_faixa']}" for i in v[:3]] for k, v in por.items()}}


def validar(cfg, pautas, data):
    """Aplica a triagem numa pauta antiga e confere nas seguintes: quantos 'fecha' de problema reapareceram
    com a fonte gerando de novo (não só carregados). É a taxa de erro medida da faixa 1."""
    base = next((p for p in pautas if p.get('semana') == data), None)
    depois = [p for p in pautas if p.get('semana', '') > data]
    if not base or not depois:
        return None
    hoje = dt.date.fromisoformat(data)
    t = {**cfg['triagem'], '_grupos': cfg['pauta']['grupos'], '_relatorios': cfg['pauta']['relatorios']}
    fecha = [i for i in base['itens'] if acompanhar.tipo(i) == 'problema' and classificar(i, hoje, t)[0] == 'fecha']
    # "Voltou" = aconteceu de novo depois da data. Falha que volta reaparece toda semana porque o motor lista o
    # histórico; aí vale a ocorrência nova (data do conserto mais recente). Nas outras fontes, a fonte gerar de novo.
    erros = []
    for i in fecha:
        for p in depois:
            j = next((x for x in p.get('itens', []) if x['id'] == i['id'] and not x.get('carregado')), None)
            if j and (i['fonte'] != 'falhas que voltam' or (acompanhar.ultima_ocorrencia(j) or '') > data):
                erros.append(i)
                break
    return {'pauta': data, 'fecharia': len(fecha), 'reapareceram': len(erros),
            'exemplos': [i['titulo'][:90] for i in erros[:5]]}


def relatorio(cfg, itens, res, val, hoje):
    linhas = [f'# Triagem da pauta {hoje:%d/%m/%Y} (SIMULAÇÃO: nada foi fechado nem consertado)', '',
              'Linha de base (problemas, sem críticas, lições e melhorias grandes): '
              f"{res['linha_de_base']['abertos']} abertos, {res['linha_de_base']['repetidos']} falhas que voltam, "
              f"{res['linha_de_base']['acumulados']} vindos de semanas anteriores.", '']
    if val:
        linhas += [f"Prova com o histórico: na pauta de {val['pauta']}, a faixa \"fecha sozinho\" fecharia "
                   f"{val['fecharia']} problema(s); {val['reapareceram']} reapareceram depois "
                   f"({100 * val['reapareceram'] // max(val['fecharia'], 1)}% de erro)." +
                   (f" Exemplos: {'; '.join(val['exemplos'])}" if val['exemplos'] else ''), '']
    for k, nome in NOMES.items():
        grupo = [i for i in itens if i.get('faixa') == k]
        linhas += [f'## {nome} ({len(grupo)})', '']
        for i in grupo:
            extra = f" · {i['prontidao']}" if i.get('prontidao') else ''
            linhas.append(f"- [{i['fonte']}] {i['titulo'][:140]} — {i['motivo_faixa']}{extra}")
        linhas.append('')
    arq = config.dados(cfg, 'triagem') / f'{hoje:%F}.md'
    arq.write_text('\n'.join(linhas))
    return arq


def aplicar(cfg, itens, hoje):
    """Chamado pela pauta. Devolve (resumo, linha para o aviso)."""
    res = triar(cfg, itens, hoje)
    # Prova com o histórico: a pauta de N semanas atrás, conferida nas seguintes.
    ant = sorted(p.get('semana', '') for p in acompanhar.pautas(cfg) if p.get('semana', '') < f'{hoje:%F}')
    n = cfg['triagem']['validar_semanas_atras']
    val = validar(cfg, acompanhar.pautas(cfg), ant[-n]) if n and len(ant) >= n else None
    res['validacao'] = val
    res['arquivo'] = str(relatorio(cfg, itens, res, val, hoje))
    c = res['contagem']
    linha = (f"• Triagem (só simulação, nada mudou): {c['fecha']} fecharia sozinho, {c['conserta']} um agente "
             f"consertaria, {c['investiga']} investigaria, {c['voce']} só você, {c['sem regra']} sem regra" +
             (f"; no teste com a pauta de {val['pauta']}, {val['reapareceram']} de {val['fecharia']} fechados voltaram"
              if val else '') + f". Detalhe: {res['arquivo']}")
    return res, linha
