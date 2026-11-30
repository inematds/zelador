"""Madrugadas por projeto, críticas, lições e o que foi criado."""
import datetime as dt
import json
import os
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from zelador import acompanhar, config, painel, pauta

HOJE = dt.date(2026, 11, 30)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.proj = self.home / 'projetos'
        (self.proj / 'loja').mkdir(parents=True)
        self.env = mock.patch.dict(os.environ, {'HOME': str(self.home),
                                                'ZELADOR_CONFIG': str(self.home / 'nao-existe.toml')})
        self.env.start()
        self.cfg = config.carregar()
        self.cfg['geral']['raizes'] = [str(self.proj)]
        self.cfg['geral']['dados'] = str(self.home / 'dados')
        self.aviso = mock.patch('zelador.avisar.avisar', return_value='ok')
        self.aviso.start()

    def tearDown(self):
        self.aviso.stop()
        self.env.stop()
        self.tmp.cleanup()

    def pauta_itens(self):
        p = json.loads((config.dados(self.cfg, 'pautas') / f'{HOJE:%F}.json').read_text())
        return p


class Madrugadas(Base):
    def test_agrupa_por_projeto_e_rebaixa_o_avulso(self):
        log = self.proj / 'loja/logs/sync.log'
        log.parent.mkdir()
        log.write_text('x')
        itens = [
            pauta.item('madrugadas', 'tarefa agendada (sync.log): N linha(s) com erro', 'p', ['30/11: a'], 'alta',
                       vezes=2, origem={'arquivo': str(log)}),
            pauta.item('madrugadas', 'tarefa agendada (outro.log): N linha(s) com erro', 'p', ['30/11: b'], 'média',
                       vezes=1, origem={'arquivo': str(self.proj / 'loja/logs/outro.log')}),
            pauta.item('madrugadas', 'algo solto sem origem', 'p', ['30/11: c'], 'média', vezes=1),
            pauta.item('limites', 'outra coisa', 'p', [], 'média'),
        ]
        out = pauta.agrupar_madrugadas(self.cfg, itens)
        grupo = next(i for i in out if i.get('membros'))
        self.assertEqual(grupo['titulo'], 'loja: 2 aviso(s) da madrugada')
        self.assertEqual((grupo['vezes'], grupo['gravidade']), (3, 'alta'))
        solto = next(i for i in out if i['titulo'] == 'algo solto sem origem')
        self.assertEqual(solto['gravidade'], 'baixa', 'uma noite só, sem grupo = ruído')
        self.assertEqual(len(out), 3)


CRITICAS = """# Reprovações

## 2026-11-30 20:20 · ciencia · amostras · sem nota · 🧑 crítica do Nei

- **Motivo:** amostras sem áudio
- **Detalhes:**

  Nei: 'o que me chamou atenção não teve áudio'.
- **Correção:** pendente

## 2026-11-29 10:00 · portal · capa · nota 6 · 🧑 crítica do Nei

- **Motivo:** capa escura
- **Detalhes:** Nei: 'escuro demais'
- **Correção:** refeita clara (abc123)

## 2026-11-29 09:00 · guia · x · nota 5

- **Motivo:** do revisor, não do Nei
- **Correção:** pendente

## 2026-11-01 09:00 · velho · x · sem nota · 🧑 crítica do Nei

- **Motivo:** fora da semana
- **Correção:** pendente
"""


class Criticas(Base):
    def setUp(self):
        super().setUp()
        arq = self.home / 'revisor.md'
        arq.write_text(CRITICAS)
        self.cfg['pauta']['criticas'] = [{'nome': 'críticas', 'arquivo': str(arq), 'marca': 'crítica do Nei', 'dias': 7}]

    def test_le_so_as_da_pessoa_na_semana_com_o_que_foi_feito(self):
        cs = pauta.de_criticas(self.cfg, HOJE)
        self.assertEqual(len(cs), 2)
        pend = next(c for c in cs if 'amostras' in c['titulo'])
        self.assertEqual((pend['gravidade'], pend['correcao']), ('alta', 'pendente'))
        self.assertIn("o que me chamou atenção", pend['evidencia'][0])
        feita = next(c for c in cs if 'capa' in c['titulo'])
        self.assertEqual(feita['correcao'], 'refeita clara (abc123)')
        self.assertNotEqual(pend['id'], feita['id'])

    def test_reabrir_vai_para_pendencias_e_corrigida_nao(self):
        pauta.gerar(self.cfg, sem_ia=True, hoje=HOJE)
        cs = {i['titulo']: i for i in self.pauta_itens()['itens'] if i.get('conferir')}
        a = next(v for k, v in cs.items() if 'amostras' in k)
        b = next(v for k, v in cs.items() if 'capa' in k)
        painel.decidir(self.cfg, {'id': a['id'], 'decisao': 'analisar', 'nota': 'continua sem áudio'})
        painel.decidir(self.cfg, {'id': b['id'], 'decisao': 'aprovar'})
        r = painel.fechar(self.cfg)
        self.assertEqual(r['enviados'], 1)
        txt = Path(r['arquivo']).read_text()
        self.assertIn('Reabrir crítica', txt)
        self.assertNotIn('capa escura', txt)

    def test_so_a_pendente_acumula(self):
        pauta.gerar(self.cfg, sem_ia=True, hoje=HOJE)
        (self.home / 'revisor.md').write_text('# vazio\n')
        pauta.gerar(self.cfg, sem_ia=True, hoje=HOJE + dt.timedelta(days=7))
        p = json.loads((config.dados(self.cfg, 'pautas') / f'{HOJE + dt.timedelta(days=7):%F}.json').read_text())
        titulos = [i['titulo'] for i in p['itens'] if i.get('conferir')]
        self.assertEqual(len(titulos), 1)
        self.assertIn('amostras', titulos[0])


class Licoes(Base):
    def test_licao_da_semana_entra_e_nao_acumula(self):
        (self.proj / 'loja/LESSONS.md').write_text(
            '- 28/11/2026 confira o print da página inteira antes de publicar, não só o topo\n'
            '- 01/10/2026 lição antiga que não entra mais nesta semana\n')
        pauta.gerar(self.cfg, sem_ia=True, hoje=HOJE)
        ls = [i for i in self.pauta_itens()['itens'] if i.get('licao')]
        self.assertEqual(len(ls), 1)
        self.assertIn('print da página inteira', ls[0]['titulo'])
        painel.decidir(self.cfg, {'id': ls[0]['id'], 'decisao': 'recusar', 'nota': 'óbvio demais'})
        self.assertIn('Tirar a lição', Path(painel.fechar(self.cfg)['arquivo']).read_text())
        (self.proj / 'loja/LESSONS.md').write_text('')
        pauta.gerar(self.cfg, sem_ia=True, hoje=HOJE + dt.timedelta(days=7))
        p = json.loads((config.dados(self.cfg, 'pautas') / f'{HOJE + dt.timedelta(days=7):%F}.json').read_text())
        self.assertFalse([i for i in p['itens'] if i.get('licao')])
        evo = painel.dados_do_painel(self.cfg)['evolucao']
        self.assertTrue(all(e['novos'] == 0 for e in evo), 'lição não conta como problema no gráfico')


class Criados(Base):
    def test_repos_sqlite_jsonl_e_critica_com_comando(self):
        repo = self.proj / 'novo'
        repo.mkdir()
        g = ['git', '-C', str(repo)]
        subprocess.run(g + ['init', '-q'], check=True)
        subprocess.run(g + ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '--allow-empty', '-m', 'x'],
                       check=True, env={**os.environ, 'GIT_COMMITTER_DATE': '2026-11-29T10:00:00',
                                        'GIT_AUTHOR_DATE': '2026-11-29T10:00:00'})
        subprocess.run(g + ['remote', 'add', 'origin', 'https://github.com/dono/novo.git'], check=True)
        banco = self.home / 'pub.db'
        con = sqlite3.connect(banco)
        con.execute('CREATE TABLE e (titulo, url, quando, canal)')
        con.executemany('INSERT INTO e VALUES (?,?,?,?)', [('vídeo novo', 'https://v/1', '2026-11-29 10:00', 'c1'),
                                                          ('vídeo velho', 'https://v/0', '2026-10-01 10:00', 'c1')])
        con.commit()
        con.close()
        jl = self.home / 'hist.jsonl'
        jl.write_text(json.dumps({'data': '2026-11-28T09:00:00', 'titulo': 'curto', 'url': 'https://v/2', 'canal': 'c2'}) +
                      '\n' + json.dumps({'data': '2026-09-01T09:00:00', 'titulo': 'antigo', 'url': 'u', 'canal': 'c2'}) + '\n')
        self.cfg['pauta'].update(criados_repos=True, criados=[
            {'nome': 'fila', 'banco': str(banco), 'consulta': "SELECT titulo, url, quando, 'vídeos ' || canal FROM e WHERE quando >= ?"},
            {'nome': 'pub', 'jsonl': str(jl), 'titulo': 'titulo', 'link': 'url', 'quando': 'data', 'grupo': 'canal'}])
        grupos, erros = acompanhar.criados(self.cfg, HOJE)
        self.assertEqual(erros, [])
        por = {g['grupo']: g['itens'] for g in grupos}
        self.assertEqual(por['repositórios novos'][0]['link'], 'https://github.com/dono/novo')
        self.assertEqual([i['titulo'] for i in por['vídeos c1']], ['vídeo novo'])
        self.assertEqual([i['titulo'] for i in por['pub · c2']], ['curto'])
        # crítica: grava e roda o comando com os campos trocados
        saida = self.home / 'critica.txt'
        self.cfg['painel']['critica_comando'] = ['python3', '-c', 'import sys; open(sys.argv[1], "w").write(sys.argv[2])',
                                                 str(saida), '{grupo}|{titulo}|{texto}']
        pauta.gerar(self.cfg, sem_ia=True, hoje=HOJE)
        iid = por['vídeos c1'][0]['id']
        self.assertIsNone(acompanhar.comentar(self.cfg, {'id': 'nada', 'reacao': 'critica', 'texto': 'x'},
                                              lambda i: painel.item_criado(self.cfg, i)))
        self.assertEqual(acompanhar.comentar(self.cfg, {'id': iid, 'reacao': 'critica', 'texto': ''},
                                             lambda i: painel.item_criado(self.cfg, i)), {'erro': 'escreva a crítica'})
        r = acompanhar.comentar(self.cfg, {'id': iid, 'reacao': 'critica', 'texto': 'capa feia'},
                                lambda i: painel.item_criado(self.cfg, i))
        self.assertTrue(r['ok'] and r['registrado'])
        self.assertEqual(saida.read_text(), 'vídeos c1|vídeo novo|capa feia')
        self.assertEqual(painel.dados_do_painel(self.cfg)['comentarios'][iid]['reacao'], 'critica')


class Comando(Base):
    def test_fonte_por_comando_recebe_a_data_e_le_linhas_json(self):
        script = self.home / 'lista.py'
        script.write_text('import sys, json\nprint(json.dumps({"titulo": "guia novo", "link": "https://g", '
                          '"quando": sys.argv[1], "grupo": "projetos"}))\nprint("lixo que não é json")\n')
        self.cfg['pauta']['criados'] = [{'nome': 'portal', 'comando': ['python3', str(script)], 'titulo': 'titulo',
                                         'link': 'link', 'quando': 'quando', 'grupo': 'grupo'}]
        grupos, erros = acompanhar.criados(self.cfg, HOJE)
        self.assertEqual(erros, [])
        self.assertEqual(grupos[0]['grupo'], 'portal · projetos')
        self.assertEqual(grupos[0]['itens'][0]['quando'], f'{HOJE - dt.timedelta(days=7):%F}')
        self.cfg['pauta']['criados'][0]['comando'] = ['false']
        self.assertTrue(acompanhar.criados(self.cfg, HOJE)[1], 'comando que falha aparece como erro da fonte')


class Efeito(Base):
    def test_mostra_o_que_mudou_com_as_decisoes_anteriores(self):
        noite = config.dados(self.cfg, 'noite')
        (noite / '2026-11-23.json').write_text(json.dumps({'grave': ['backup falhou', 'disco cheio'], 'atencao': []}))
        s1, s2 = dt.date(2026, 11, 23), dt.date(2026, 11, 30)
        pauta.gerar(self.cfg, sem_ia=True, hoje=s1)
        ids = {i['titulo']: i['id'] for i in json.loads((config.dados(self.cfg, 'pautas') / f'{s1:%F}.json').read_text())['itens']}
        painel.decidir(self.cfg, {'id': ids['backup falhou'], 'decisao': 'aprovar'})
        painel.decidir(self.cfg, {'id': ids['disco cheio'], 'decisao': 'aprovar'})
        self.assertEqual(painel.dados_do_painel(self.cfg)['efeito'], [], 'decisão da própria semana ainda não tem efeito')
        (noite / '2026-11-30.json').write_text(json.dumps({'grave': ['disco cheio'], 'atencao': []}))
        with mock.patch('zelador.avisar.avisar', return_value='ok') as av:
            pauta.gerar(self.cfg, avisar_link=True, sem_ia=True, hoje=s2)
        ef = {e['titulo']: e['situacao'] for e in painel.dados_do_painel(self.cfg)['efeito']}
        self.assertEqual(ef, {'backup falhou': 'resolvida', 'disco cheio': 'voltou'})
        self.assertIn('Das 2 decisões anteriores: 1 resolvida(s), 1 voltaram.', av.call_args[0][1])


if __name__ == '__main__':
    unittest.main()
