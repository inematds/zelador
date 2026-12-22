"""Decidir pelo chat: lista curta e numerada, resposta em linguagem comum, nada gravado sem entender."""
import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from zelador import config, decidir, painel, pauta

SEM = '2026-12-21'


class Decidir(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        env = mock.patch.dict(os.environ, {'HOME': str(self.home), 'ZELADOR_CONFIG': str(self.home / 'nao-existe.toml')})
        env.start()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(env.stop)
        self.cfg = config.carregar()
        self.cfg['geral'].update(raizes=[str(self.home / 'projetos')], dados=str(self.home / 'dados'))
        (self.home / 'projetos/hub').mkdir(parents=True)
        self.cfg['geral']['hub'] = str(self.home / 'projetos/hub')
        self.itens = [self.item(f'loja: melhoria {n}', g, s) for n, g, s in  # letras: o id do item não diferencia números
                      [('a', 'baixa', 3), ('b', 'alta', 1), ('c', 'média', 1), ('d', 'alta', 2), ('e', 'baixa', 1), ('f', 'baixa', 1)]]
        self.itens.append({**self.item('do agente', 'alta', 9), 'faixa': 'conserta'})
        self.gravar()
        m = mock.patch('zelador.avisar.avisar', side_effect=lambda cfg, msg: self.avisos.append(msg) or 'ok')
        self.avisos = []
        m.start()
        self.addCleanup(m.stop)

    def item(self, titulo, gravidade, semanas):
        return {**pauta.item('ordem de grandeza', titulo, 'fazer ' + titulo, ['ev'], gravidade), 'faixa': 'voce',
                'semanas_pendente': semanas}

    def gravar(self, semana=SEM):
        (config.dados(self.cfg, 'pautas') / f'{semana}.json').write_text(json.dumps({'semana': semana, 'itens': self.itens}))

    def decisoes(self):
        return {d['titulo'][-1]: d['decisao'] for d in json.loads((config.dados(self.cfg) / 'decisoes.json').read_text()).values()}

    def test_titulo_curto_sem_marcacao(self):
        self.assertEqual(decidir._curto('**03/12** — trocar o `gerar_cena.py` por ficha', 200), '03/12 — trocar o gerar_cena.py por ficha')
        self.assertTrue(decidir._curto('palavra ' * 40, 50).endswith('palavra…'))

    def test_lista_curta_so_do_que_depende_da_pessoa(self):
        lista = decidir.montar(self.cfg)
        self.assertEqual([i['titulo'][-1] for i in lista['itens']], ['d', 'b', 'c', 'a', 'e'])
        msg = decidir.texto(self.cfg, lista)
        self.assertIn('Responda assim: zelador 1 sim, 2 não, 3 depois', msg)
        self.assertIn('Sem resposta, nada é feito', msg)
        self.assertIn('Outras 1 estão no painel', msg)
        self.assertNotIn('do agente', msg)
        self.itens.reverse()
        self.gravar()                                                         # pauta refeita na mesma semana
        self.assertEqual(decidir.montar(self.cfg)['itens'], lista['itens'])    # os números não mudam

    def test_responder_grava_e_manda_para_as_pendencias_sem_avisar(self):
        decidir.montar(self.cfg)
        r = decidir.aplicar(self.cfg, 'zelador 1 sim, 2 não, 3 depois')
        self.assertEqual(self.decisoes(), {'d': 'aprovar', 'b': 'recusar', 'c': 'adiar'})
        self.assertIn('Sem decisão: 4, 5', r)
        pend = painel.arquivo_pendencias(self.cfg).read_text()
        self.assertIn('Fazer [ordem de grandeza] loja: melhoria d', pend)
        self.assertNotIn('melhoria b', pend)
        self.assertEqual(self.avisos, [])
        self.assertIn('Anotado', decidir.aplicar(self.cfg, '4 e 5 sim'))       # completa depois
        self.assertEqual(painel.arquivo_pendencias(self.cfg).read_text().count('Fazer [ordem de grandeza] loja: melhoria d'), 1)

    def test_jeitos_de_escrever(self):
        i = lambda t, n=5: decidir.interpretar(t, list(range(1, n + 1)))
        self.assertEqual(i('1 sim 2 não 3 depois')[0], {1: 'aprovar', 2: 'recusar', 3: 'adiar'})
        self.assertEqual(i('Zelador: 1, 3 sim; 2 não')[0], {1: 'aprovar', 3: 'aprovar', 2: 'recusar'})
        self.assertEqual(i('todos depois')[0], dict.fromkeys(range(1, 6), 'adiar'))
        self.assertEqual(i('1 e 2 pode\n4: analisar')[0], {1: 'aprovar', 2: 'aprovar', 4: 'analisar'})
        self.assertEqual(i('sim', 1)[0], {1: 'aprovar'})
        self.assertEqual(i('1 yes, 2 no, 3 later')[0], i('1 sí, 2 no, 3 después')[0])
        self.assertEqual(i('1 yes, 2 no, 3 later')[0], {1: 'aprovar', 2: 'recusar', 3: 'adiar'})

    def test_na_duvida_nao_grava(self):
        i = lambda t: decidir.interpretar(t, [1, 2, 3])
        self.assertEqual(i('sim'), ({}, ['sim']))                               # sim para qual?
        self.assertEqual(i('1 talvez, 2 sim'), ({2: 'aprovar'}, ['1 talvez']))
        self.assertEqual(i('9 sim'), ({}, ['item 9 (não está na lista)']))
        self.assertEqual(i('1, 2'), ({}, ['item 1 sem decisão', 'item 2 sem decisão']))
        self.assertEqual(i('1, talvez, 2 sim'), ({2: 'aprovar'}, ['item 1 sem decisão', 'talvez']))
        self.assertEqual(i('1 não, 1 sim'), ({}, ['item 1 com duas respostas diferentes']))
        self.assertEqual(i('1 sim, 1 talvez')[0], {})
        self.assertEqual(i('1 sim, 1, talvez')[0], {})
        self.assertEqual(i('1 sim, 2 não, 1')[0], {2: 'recusar'})
        self.assertEqual(i('1 sim, 1 não sei, 2 não')[0], {2: 'recusar'})
        decidir.montar(self.cfg)
        self.assertIn('Nada foi gravado', decidir.aplicar(self.cfg, 'qual é o 1?'))
        self.assertFalse((config.dados(self.cfg) / 'decisoes.json').exists())

    def test_aviso_da_semana(self):
        self.cfg['pauta']['decidir_no_aviso'] = 2
        self.cfg['triagem']['ligada'] = True
        triada = mock.patch('zelador.triagem.aplicar', side_effect=lambda c, its, h: ({'contagem': {}}, ''))
        with triada, mock.patch('zelador.pauta.de_pendencias', return_value=self.itens):
            r = pauta.gerar(self.cfg, avisar_link=True, sem_ia=True, hoje=dt.date(2026, 12, 28))
        self.assertEqual(r['aviso'], 'ok')
        self.assertEqual(len(self.avisos), 1)
        self.assertIn('2 coisa(s) que só você decide (pauta de 28/12)', self.avisos[0])
        self.avisos.clear()                                                    # semana sem nada para a pessoa: nenhuma mensagem
        with triada, mock.patch('zelador.pauta.de_pendencias', return_value=[]), \
                mock.patch('zelador.acompanhar.carregar_pendentes', return_value=[]):
            r = pauta.gerar(self.cfg, avisar_link=True, sem_ia=True, hoje=dt.date(2027, 1, 4))
        self.assertEqual(self.avisos, [])
        self.cfg['triagem']['ligada'] = False                                  # sem triagem não há "só você": vale o aviso antigo
        with mock.patch('zelador.pauta.de_pendencias', return_value=self.itens):
            pauta.gerar(self.cfg, avisar_link=True, sem_ia=True, hoje=dt.date(2027, 1, 11))
        self.assertIn('Pauta da semana', self.avisos[0])

    def test_resposta_atrasada_cai_no_item_que_a_pessoa_leu(self):
        antiga = decidir.montar(self.cfg)
        self.itens = [self.item('outra coisa z', 'alta', 1)]
        self.gravar('2026-12-28')
        nova = decidir.montar(self.cfg)
        self.assertEqual(nova['itens'][0]['n'], 6)                             # os números não se repetem
        self.assertIn('Responda assim: zelador 6 sim', decidir.texto(self.cfg, nova))
        r = decidir.aplicar(self.cfg, '1 sim')
        self.assertIn('já tinha saído da pauta: ' + antiga['itens'][0]['titulo'], r)
        self.assertFalse((config.dados(self.cfg) / 'decisoes.json').exists())
        decidir.aplicar(self.cfg, 'todos sim')                                 # "todos" = a lista mais nova
        self.assertEqual(self.decisoes(), {'z': 'aprovar'})

    def test_decisao_do_painel_nao_e_trocada_pelo_chat(self):
        lista = decidir.montar(self.cfg)
        painel.decidir(self.cfg, {'id': lista['itens'][0]['id'], 'decisao': 'recusar', 'nota': 'já tenho outra coisa'})
        r = decidir.aplicar(self.cfg, '1 sim, 2 sim')
        self.assertIn('não mudei, já está decidido no painel', r)
        self.assertEqual(self.decisoes(), {'d': 'recusar', 'b': 'aprovar'})
        self.assertIn('já tenho outra coisa', (config.dados(self.cfg) / 'decisoes.json').read_text())
        decidir.aplicar(self.cfg, '2 não')                                     # mudar o que ele mesmo disse no chat: pode
        self.assertEqual(self.decisoes()['b'], 'recusar')
        painel.decidir(self.cfg, {'id': lista['itens'][1]['id'], 'decisao': 'recusar', 'nota': 'confirmei no painel'})
        decidir.aplicar(self.cfg, '2 sim')                                     # confirmado no painel: o chat não passa por cima
        self.assertEqual(self.decisoes()['b'], 'recusar')
        self.gravar('2026-12-28')                                              # semana seguinte: repetir no chat não muda o dono
        decidir.aplicar(self.cfg, '2 não')
        decidir.aplicar(self.cfg, '2 sim')
        self.assertEqual(self.decisoes()['b'], 'recusar')

    def test_mesmo_item_com_dois_numeros_e_respostas_diferentes_nao_grava(self):
        decidir.montar(self.cfg)
        self.gravar('2026-12-28')
        self.assertEqual(decidir.montar(self.cfg)['itens'][0]['titulo'][-1], 'd')   # o item 1 voltou como 6
        self.assertIn('itens 1 e 6 são o mesmo', decidir.aplicar(self.cfg, '1 não, 6 sim'))
        decidir.aplicar(self.cfg, '1 não, 1 sim, 6 sim')
        decidir.aplicar(self.cfg, '1 talvez, 6 sim')
        self.assertFalse((config.dados(self.cfg) / 'decisoes.json').exists())
        self.assertIn('Anotado', decidir.aplicar(self.cfg, '1 sim, 6 sim'))

    def test_numeros_nunca_recomecam_e_formato_antigo_e_lido(self):
        arq = config.dados(self.cfg) / 'decidir.json'
        arq.write_text(json.dumps({'semana': '2026-12-14', 'itens': [{'n': 250, 'id': 'velho', 'titulo': 'x', 'resumo': ''}]}))
        self.assertEqual(decidir.montar(self.cfg)['itens'][0]['n'], 251)
        velha = {'semana': SEM, 'itens': [{'n': 3, 'id': 'velho', 'titulo': 'x', 'resumo': ''}]}
        self.assertIn('3. x', decidir.texto(self.cfg, velha))
        self.assertIn('já tinha saído da pauta', decidir.aplicar(self.cfg, '250 sim'))

    def test_consertado_com_pergunta_continua_na_lista(self):
        a, b = self.itens[3]['id'], self.itens[1]['id']
        (config.dados(self.cfg) / 'consertos.json').write_text(json.dumps(
            {a: {'consertado': {'quando': '2026-12-21'}, 'subiu': {'motivo': 'falta você decidir'}}, b: {'consertado': {'quando': '2026-12-21'}}}))
        titulos = [i['titulo'][-1] for i in decidir.montar(self.cfg)['itens']]
        self.assertIn('d', titulos)
        self.assertNotIn('b', titulos)

    def test_nunca_mais_de_cinco(self):
        self.assertEqual(len(decidir.montar(self.cfg, 8)['itens']), 5)
        (config.dados(self.cfg) / 'decidir.json').unlink()
        self.assertEqual(decidir.montar(self.cfg, -2)['itens'], [])


if __name__ == '__main__':
    unittest.main()
