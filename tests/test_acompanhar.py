"""Acompanhamento entre semanas: pendente acumula, adiar volta, resolvida, voltou, consertos, retentativas, ciência."""
import datetime as dt
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from zelador import acompanhar, config, noite, painel, pauta

S1, S2, S3 = dt.date(2026, 11, 16), dt.date(2026, 11, 23), dt.date(2026, 11, 30)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        (self.home / 'projetos/loja').mkdir(parents=True)
        self.env = mock.patch.dict(os.environ, {'HOME': str(self.home),
                                                'ZELADOR_CONFIG': str(self.home / 'nao-existe.toml')})
        self.env.start()
        self.cfg = config.carregar()
        self.cfg['geral']['raizes'] = [str(self.home / 'projetos')]
        self.cfg['geral']['dados'] = str(self.home / 'dados')
        self.avisos = []
        self.aviso = mock.patch('zelador.avisar.avisar', side_effect=lambda c, m: self.avisos.append(m) or 'ok')
        self.aviso.start()

    def tearDown(self):
        self.aviso.stop()
        self.env.stop()
        self.tmp.cleanup()

    def madrugada(self, dia, graves):
        p = config.dados(self.cfg, 'noite')
        (p / f'{dia:%F}.json').write_text(json.dumps({'grave': graves, 'atencao': []}))

    def limites(self, linhas):
        (self.home / 'projetos/loja/LIMITES.md').write_text(
            '| data | tentei | barrou | contorno | proposta | status |\n|---|---|---|---|---|---|\n' +
            ''.join(f'| 2026-11-10 | {t} | cota | nada | pedir mais | aberto |\n' for t in linhas))

    def itens(self, dia):
        return {i['titulo']: i for i in json.loads((config.dados(self.cfg, 'pautas') / f'{dia:%F}.json').read_text())['itens']}


class Acumula(Base):
    def test_pendente_de_fonte_semanal_continua_ate_decidir(self):
        self.madrugada(S1, ['rotina backup falhou'])
        pauta.gerar(self.cfg, sem_ia=True, hoje=S1)
        # semana 2: a madrugada não repetiu, mas ninguém decidiu: o item continua, marcado
        pauta.gerar(self.cfg, sem_ia=True, hoje=S2)
        it = self.itens(S2)['rotina backup falhou']
        self.assertTrue(it['carregado'])
        self.assertEqual(it['fora_da_fonte_desde'], f'{S1:%F}')
        self.assertEqual(it['semanas_pendente'], 2)
        # semana 3 ainda lá; decidido, sai
        pauta.gerar(self.cfg, sem_ia=True, hoje=S3)
        it = self.itens(S3)['rotina backup falhou']
        self.assertEqual(it['semanas_pendente'], 3)
        painel.decidir(self.cfg, {'id': it['id'], 'decisao': 'aprovar'})
        pauta.gerar(self.cfg, sem_ia=True, hoje=S3 + dt.timedelta(days=7))
        self.assertNotIn('rotina backup falhou', self.itens(S3 + dt.timedelta(days=7)))

    def test_adiar_volta_na_semana_seguinte(self):
        self.madrugada(S1, ['disco cheio'])
        pauta.gerar(self.cfg, sem_ia=True, hoje=S1)
        it = self.itens(S1)['disco cheio']
        painel.decidir(self.cfg, {'id': it['id'], 'decisao': 'adiar'})
        pauta.gerar(self.cfg, sem_ia=True, hoje=S2)
        self.assertIn('adiado_em', self.itens(S2)['disco cheio'])

    def test_limite_fechado_na_fonte_vira_resolvida_e_nao_acumula(self):
        self.limites(['ler pdf'])
        pauta.gerar(self.cfg, sem_ia=True, hoje=S1)
        iid = next(iter(self.itens(S1).values()))['id']
        self.limites([])
        pauta.gerar(self.cfg, sem_ia=True, hoje=S2)
        self.assertEqual(self.itens(S2), {})
        d = painel.dados_do_painel(self.cfg)
        self.assertEqual(next(i for i in d['fora'] if i['id'] == iid)['situacao'], 'resolvida')


class Situacao(Base):
    def test_aprovada_que_reaparece_vira_voltou(self):
        self.madrugada(S1, ['ffmpeg sem memória'])
        pauta.gerar(self.cfg, sem_ia=True, hoje=S1)
        iid = self.itens(S1)['ffmpeg sem memória']['id']
        painel.decidir(self.cfg, {'id': iid, 'decisao': 'aprovar'})
        self.assertEqual(painel.dados_do_painel(self.cfg)['pauta']['itens'][0]['situacao'], 'aprovada')
        self.madrugada(S2, ['ffmpeg sem memória'])
        pauta.gerar(self.cfg, sem_ia=True, hoje=S2)
        it = next(i for i in painel.dados_do_painel(self.cfg)['pauta']['itens'] if i['id'] == iid)
        self.assertEqual(it['situacao'], 'voltou')

    def test_aprovada_que_some_vira_resolvida(self):
        self.madrugada(S1, ['ffmpeg sem memória'])
        pauta.gerar(self.cfg, sem_ia=True, hoje=S1)
        iid = self.itens(S1)['ffmpeg sem memória']['id']
        painel.decidir(self.cfg, {'id': iid, 'decisao': 'aprovar'})
        pauta.gerar(self.cfg, sem_ia=True, hoje=S2)
        fora = {i['id']: i for i in painel.dados_do_painel(self.cfg)['fora']}
        self.assertEqual(fora[iid]['situacao'], 'resolvida')

    def test_evolucao_bate_com_a_pauta(self):
        self.madrugada(S1, ['a falhou', 'b falhou'])
        pauta.gerar(self.cfg, sem_ia=True, hoje=S1)
        self.madrugada(S2, ['c falhou'])
        pauta.gerar(self.cfg, sem_ia=True, hoje=S2)
        evo = painel.dados_do_painel(self.cfg)['evolucao']
        self.assertEqual([e['novos'] for e in evo], [2, 1])
        self.assertEqual(evo[-1]['pendentes'], len(self.itens(S2)), 'esperando decisão = itens da pauta')


class Consertos(unittest.TestCase):
    def test_diz_qual_correcao_nao_segurou(self):
        g = [{'data': '2026-10-01', 'arquivo': 'a', 'linha': 1, 'correcao': 'primeira'},
             {'data': '2026-10-09', 'arquivo': 'a', 'linha': 2, 'correcao': 'segunda'},
             {'data': '2026-10-20', 'arquivo': 'b', 'linha': 1, 'correcao': 'terceira'}]
        c = acompanhar.consertos(g)
        self.assertEqual([x['segurou'] for x in c], [False, False, True])
        self.assertEqual(c[0]['voltou_em'], '2026-10-09')
        self.assertEqual(pauta.fatos_de_impacto({'consertos': c, 'vezes': 3}),
                         'aconteceu 3×, última vez em 2026-10-20, 2 de 3 correções não seguraram')


class Retentativas(Base):
    def test_le_banco_so_leitura_e_propoe_parar_de_repetir(self):
        banco = self.home / 'fila.db'
        con = sqlite3.connect(banco)
        con.execute('CREATE TABLE jobs (tarefa, tentativas, status, erro, criado_em)')
        agora = int(dt.datetime.combine(S3, dt.time()).timestamp())
        linhas = [('login', 2, 'failed', 'sessão expirada')] * 9 + [('login', 2, 'done', None)] + \
                 [('login', 1, 'done', None)] * 5 + [('render', 2, 'done', None)] * 4
        con.executemany('INSERT INTO jobs VALUES (?,?,?,?,?)', [(*l, agora) for l in linhas])
        con.commit()
        con.close()
        self.cfg['pauta']['retentativas'] = [{
            'nome': 'fila', 'banco': str(banco), 'dias': 30,
            'consulta': "SELECT tarefa, tentativas, status = 'done', erro FROM jobs WHERE criado_em >= ?"}]
        t = {x['tarefa']: x for x in acompanhar.retentativas(self.cfg, S3 + dt.timedelta(days=1))}
        self.assertEqual((t['login']['salvos'], t['login']['repetiu'], t['login']['taxa']), (1, 10, 10))
        self.assertEqual(t['login']['erro_comum'], 'sessão expirada')
        self.assertEqual(t['render']['taxa'], 100)
        pauta.gerar(self.cfg, sem_ia=True, hoje=S3 + dt.timedelta(days=1))
        p = json.loads(next(config.dados(self.cfg, 'pautas').glob('*.json')).read_text())
        fontes = [i['fonte'] for i in p['itens']]
        self.assertEqual(fontes.count('retentativas'), 1, 'só a tarefa em que repetir não adianta vira proposta')
        self.assertEqual(len(p['retentativas']), 2)


class Ciencia(Base):
    def test_vermelho_ate_dar_ciencia(self):
        self.madrugada(S1, ['x falhou'])
        r = pauta.gerar(self.cfg, avisar_link=True, sem_ia=True, hoje=S1)
        self.assertTrue(self.avisos[-1].startswith('🟥'))
        self.assertEqual(acompanhar.ciencia_pendente(self.cfg), f'{S1:%F}')
        self.assertIsNone(painel.dados_do_painel(self.cfg)['ciencia'])
        with mock.patch.object(noite, 'sh', return_value=''), \
                mock.patch.object(noite, 'rotinas_paradas', return_value=[]):
            self.cfg['noite'].update(journal=False, cron=False)
            noite.rodar(self.cfg, horas=1)
        self.assertIn('🟥 Pauta de 2026-11-16 ainda sem ciência', self.avisos[-1])
        self.assertTrue(painel.ciencia(self.cfg)['ok'])
        self.assertTrue(self.avisos[-1].startswith('✅'))
        self.assertIsNone(acompanhar.ciencia_pendente(self.cfg))
        self.assertTrue(painel.dados_do_painel(self.cfg)['ciencia'])
        self.assertEqual(r['itens'], 1)


if __name__ == '__main__':
    unittest.main()
