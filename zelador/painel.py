"""Painel: formulário para ler a pauta e decidir cada proposta (aprovar / recusar / analisar / adiar).

GET  /               a pauta mais recente com as decisões já tomadas
POST /api/decidir    {id, decisao, nota}
POST /api/fechar     aprovadas + 'analisar' vão para o arquivo de pendências e o aviso manda o placar
POST /api/ciencia    a pessoa leu a pauta da semana: o painel sai do vermelho e o aviso confirma
POST /api/comentar   {id, reacao: gostei|critica, texto} sobre algo criado na semana
Escuta só em 127.0.0.1 por padrão; outros endereços (ex.: VPN) entram por `painel.enderecos`.
"""
import datetime as dt
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import acompanhar, avisar, config, controle

HTML = Path(__file__).with_name('painel.html')
VALIDAS = {'aprovar', 'recusar', 'analisar', 'adiar', ''}
TRAVA = threading.Lock()


def ler(p, padrao):
    return json.loads(p.read_text()) if p.is_file() else padrao


def pauta_atual(cfg):
    ps = sorted(config.dados(cfg, 'pautas').glob('*.json'))
    return ler(ps[-1], {}) if ps else {'semana': '-', 'itens': []}


def arquivo_pendencias(cfg):
    achados = controle.achar(cfg, 'pendencias')
    if achados:
        return achados[0]
    p = config.hub(cfg) / 'PENDENCIAS.md'
    if not p.exists():
        p.write_text('# Pendências\n\nMais recente no topo. Ao resolver, marcar [x] com a data.\n')
    return p


def rotulo_fechar(it, decisao):
    """Como a decisão entra nas pendências ao fechar a semana; None = não vira pendência."""
    if it.get('conferir'):  # crítica: "foi corrigida" encerra; "reabrir" volta a ser trabalho
        return {'analisar': 'Reabrir crítica'}.get(decisao)
    if it.get('licao'):
        return {'aprovar': 'Virar regra fixa', 'recusar': 'Tirar a lição', 'analisar': 'Analisar lição'}.get(decisao)
    return {'aprovar': 'Fazer', 'analisar': 'Analisar antes'}.get(decisao)


def fechar(cfg, aviso=True):
    pauta = pauta_atual(cfg)
    arq_dec = config.dados(cfg) / 'decisoes.json'
    dec = ler(arq_dec, {})
    por_id = {i['id']: i for i in pauta.get('itens', [])}
    envio = [(k, d) for k, d in dec.items() if d.get('semana') == pauta['semana'] and not d.get('enviado')
             and rotulo_fechar(por_id.get(k, d), d['decisao'])]
    if not envio:
        return {'ok': True, 'enviados': 0, 'msg': 'nada novo para enviar'}
    hoje = dt.date.today()
    linhas = [f"- [ ] **{hoje:%d/%m/%Y} — Pauta semanal {pauta['semana']}: "
              f"{sum(d['decisao'] == 'aprovar' for _, d in envio)} aprovada(s), "
              f"{sum(d['decisao'] != 'aprovar' for _, d in envio)} para analisar, reabrir ou tirar** (zelador)."]
    for k, d in sorted(envio, key=lambda x: x[1]['decisao']):
        it = por_id.get(k, d)
        nota = f" Nota: {d['nota']}" if d.get('nota') else ''
        linhas.append(f"  - {rotulo_fechar(it, d['decisao'])} [{it.get('fonte', '')}] {it.get('titulo', '')[:160]} — "
                      f"{it.get('proposta', '')[:240]}{nota}")
    p = arquivo_pendencias(cfg)
    cab, _, resto = p.read_text().partition('\n')
    p.write_text(cab + '\n\n' + '\n'.join(linhas) + '\n' + resto)
    for _, d in envio:
        d['enviado'] = hoje.isoformat()
    arq_dec.write_text(json.dumps(dec, ensure_ascii=False, indent=1))
    todas = [d for d in dec.values() if d.get('semana') == pauta['semana']]
    r = {x: sum(d['decisao'] == x for d in todas) for x in ('aprovar', 'recusar', 'analisar', 'adiar')}
    if aviso:
        avisar.avisar(cfg, f"📋 Pauta {pauta['semana']} fechada: {r['aprovar']} aprovada(s), {r['analisar']} para analisar, "
                           f"{r['recusar']} recusada(s), {r['adiar']} adiada(s). Entrou em {p}.")
    return {'ok': True, 'enviados': len(envio), 'arquivo': str(p)}


def dados_do_painel(cfg):
    """Pauta atual + acompanhamento de tudo que já passou por uma pauta (abas aprovadas/resolvidas/...)."""
    pauta = pauta_atual(cfg)
    dec = ler(config.dados(cfg) / 'decisoes.json', {})
    hist = acompanhar.carregar_historico(cfg)
    na_pauta = {i['id']: i for i in pauta.get('itens', [])}
    for i in na_pauta.values():
        i['situacao'] = acompanhar.situacao(i['id'], hist, dec, pauta['semana'], i)
    fora = []
    for iid, e in hist.items():
        if iid in na_pauta:
            continue
        d = dec.get(iid) or {}
        fora.append({'id': iid, 'fonte': e['fonte'], 'titulo': e['titulo'], 'gravidade': e.get('gravidade', 'média'),
                     'tipo': e.get('tipo', 'problema'),
                     'semanas': e.get('semanas', []), 'proposta': d.get('proposta', ''),
                     'situacao': acompanhar.situacao(iid, hist, dec, pauta['semana'])})
    for iid, i in na_pauta.items():
        i['semanas'] = hist.get(iid, {}).get('semanas', [])
    # O que mudou por causa das decisões tomadas em pautas anteriores.
    sit = {i['id']: i['situacao'] for i in na_pauta.values()} | {f['id']: f['situacao'] for f in fora}
    efeito = sorted(({'id': iid, 'titulo': d.get('titulo', ''), 'fonte': d.get('fonte', ''), 'decisao': d['decisao'],
                      'quando': (d.get('quando') or '')[:10], 'nota': d.get('nota', ''), 'enviado': d.get('enviado'),
                      'situacao': sit.get(iid, 'resolvida')}
                     for iid, d in dec.items()
                     if d.get('decisao') and d.get('semana', '') < pauta.get('semana', '')
                     and d.get('fonte') not in acompanhar.SO_PROPOSTA),
                    key=lambda e: e['quando'], reverse=True)
    return {'pauta': pauta, 'decisoes': dec, 'fora': fora, 'evolucao': acompanhar.evolucao(cfg, hist),
            'ciencia': ler(config.dados(cfg) / 'ciencia.json', {}).get(pauta['semana']),
            'comentarios': ler(config.dados(cfg) / 'comentarios.json', {}), 'efeito': efeito}


def resumo_efeito(efeito):
    """Uma linha: o que aconteceu com o que a pessoa decidiu nas pautas anteriores."""
    if not efeito:
        return ''
    c = {s: sum(1 for e in efeito if e['situacao'] == s) for s in ('resolvida', 'voltou', 'aprovada', 'recusada')}
    partes = [f"{c['resolvida']} resolvida(s)" if c['resolvida'] else '', f"{c['voltou']} voltaram" if c['voltou'] else '',
              f"{c['aprovada']} ainda aparecem" if c['aprovada'] else '', f"{c['recusada']} recusada(s)" if c['recusada'] else '']
    return f'Das {len(efeito)} decisões anteriores: ' + ', '.join(p for p in partes if p) + '.'


def item_criado(cfg, iid):
    for g in pauta_atual(cfg).get('criados', []):
        for it in g['itens']:
            if it['id'] == iid:
                return it
    return None


def ciencia(cfg, aviso=True):
    pauta = pauta_atual(cfg)
    if pauta.get('semana', '-') == '-':
        return None
    quando = acompanhar.dar_ciencia(cfg, pauta['semana'])
    dec = ler(config.dados(cfg) / 'decisoes.json', {})
    n = sum(1 for i in pauta['itens'] if not (dec.get(i['id']) or {}).get('decisao'))
    if aviso:
        avisar.avisar(cfg, f"✅ Ciência da pauta {pauta['semana']} registrada. {n} proposta(s) ainda sem decisão.")
    return {'ok': True, 'quando': quando}


def decidir(cfg, corpo):
    pauta = pauta_atual(cfg)
    it = next((i for i in pauta.get('itens', []) if i['id'] == corpo.get('id')), None)
    if not it or corpo.get('decisao') not in VALIDAS:
        return None
    arq = config.dados(cfg) / 'decisoes.json'
    dec = ler(arq, {})
    if corpo['decisao'] == '' and not corpo.get('nota'):
        dec.pop(it['id'], None)
    else:
        ant = dec.get(it['id'], {})
        dec[it['id']] = {'decisao': corpo['decisao'], 'nota': str(corpo.get('nota', ''))[:2000],
                         'quando': dt.datetime.now().isoformat(timespec='minutes'), 'semana': pauta['semana'],
                         'via': 'chat' if corpo.get('via') == 'chat' else 'painel',
                         'fonte': it['fonte'], 'titulo': it['titulo'], 'proposta': it['proposta'],
                         **({'enviado': ant['enviado']} if ant.get('enviado') and ant.get('decisao') == corpo['decisao'] else {})}
    arq.write_text(json.dumps(dec, ensure_ascii=False, indent=1))
    return {'ok': True}


def fabrica(cfg):
    class H(BaseHTTPRequestHandler):
        def _resp(self, corpo, tipo, code=200):
            self.send_response(code)
            self.send_header('Content-Type', tipo)
            self.send_header('Content-Length', str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def _json(self, obj, code=200):
            self._resp(json.dumps(obj, ensure_ascii=False).encode(), 'application/json; charset=utf-8', code)

        def do_GET(self):
            if self.path not in ('/', '/index.html'):
                return self._json({'erro': 'não existe'}, 404)
            dados = json.dumps(dados_do_painel(cfg), ensure_ascii=False)
            self._resp(HTML.read_text().replace('__DADOS__', dados.replace('</', '<\\/')).encode(),
                       'text/html; charset=utf-8')

        def do_POST(self):
            try:
                corpo = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0) or 0)) or b'{}')
            except ValueError:
                return self._json({'erro': 'json inválido'}, 400)
            with TRAVA:
                if self.path == '/api/decidir':
                    r = decidir(cfg, corpo)
                    return self._json(r or {'erro': 'item ou decisão inválida'}, 200 if r else 400)
                if self.path == '/api/fechar':
                    return self._json(fechar(cfg))
                if self.path == '/api/comentar':
                    r = acompanhar.comentar(cfg, corpo, lambda i: item_criado(cfg, i))
                    return self._json(r or {'erro': 'item ou reação inválida'}, 200 if r and r.get('ok') else 400)
                if self.path == '/api/ciencia':
                    r = ciencia(cfg)
                    return self._json(r or {'erro': 'não há pauta'}, 200 if r else 400)
            self._json({'erro': 'não existe'}, 404)

        def log_message(self, *a):
            pass
    return H


def servir(cfg):
    porta, H, servidores = cfg['painel']['porta'], fabrica(cfg), []
    for end in cfg['painel']['enderecos']:
        try:
            servidores.append(ThreadingHTTPServer((end, porta), H))
        except OSError as e:
            print(f'painel: {end}:{porta} indisponível ({e})', file=sys.stderr)
    if not servidores:
        return 1
    for s in servidores[1:]:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    print('painel em ' + ', '.join(f'http://{s.server_address[0]}:{porta}/' for s in servidores), flush=True)
    servidores[0].serve_forever()
    return 0
