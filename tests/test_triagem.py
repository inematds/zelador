"""Triagem em faixas (fase 1, simulação): regras por fonte, prova com o histórico, nada muda na pauta."""
import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from zelador import acompanhar, config, pauta, triagem

HOJE = dt.date(2026, 12, 21)
T = {'fecha_dias_sem_voltar': 21, 'madrugada_dias_fora': 7, '_grupos': [{'nome': 'loja-grupo'}], '_relatorios': []}


def it(fonte, titulo='x', **k):
    return pauta.item(fonte, titulo, 'proposta', k.pop('evidencia', ['ev']), k.pop('gravidade', 'média'), **k)


class Regras(unittest.TestCase):
    def faixa(self, i):
        return triagem.classificar(i, HOJE, T)[0]

    def test_decisoes_vao_para_voce(self):
        self.assertEqual(self.faixa(it('ordem de grandeza')), 'voce')
        self.assertEqual(self.faixa(it('pendências paradas')), 'voce')
        self.assertEqual(self.faixa(it('limites', 'HeyGen deslogou no estúdio')), 'voce')
        self.assertEqual(self.faixa(it('limites', 'porta ocupada')), 'investiga')

    def test_proposta_generica_nao_vira_login(self):
        i = it('retentativas', 'heygen: tentar de novo salvou 9 de 153')
        i['proposta'] = 'tratar a causa (login, arquivo faltando, limite)'
        self.assertEqual(self.faixa(i), 'conserta')

    def test_falha_que_volta_so_fecha_com_prova(self):
        segurou = [{'data': '2026-11-20', 'segurou': True}]
        self.assertEqual(self.faixa(it('falhas que voltam', vezes=5, consertos=segurou)), 'fecha')
        recente = [{'data': '2026-12-19', 'segurou': True}]
        self.assertEqual(self.faixa(it('falhas que voltam', vezes=5, consertos=recente)), 'conserta')
        nao = [{'data': '2026-11-20', 'segurou': False}]
        self.assertEqual(self.faixa(it('falhas que voltam', vezes=71, consertos=nao)), 'conserta')
        self.assertEqual(self.faixa(it('falhas que voltam', vezes=2, consertos=nao)), 'investiga')

    def test_nao_fecha_o_que_voltou_com_outro_nome(self):
        """Caso real: o mesmo erro anotado com outras palavras fica em outro grupo, e o grupo velho parecia resolvido."""
        item = it('falhas que voltam', 'catalogo.json regravado com indentação reformatou o arquivo inteiro', vezes=5,
                  consertos=[{'data': '2026-11-20', 'segurou': True}],
                  evidencia=['2026-11-20 · loja/FALHAS.md:9 — catalogo.json regravado com indentação → correção: trava'])
        reg = lambda dia, texto: {'arquivo': '/x/loja/FALHAS.md', 'linha': 3, 'texto': texto, 'dia': dt.date.fromisoformat(dia)}
        outro = 'publicação da loja: catalogo.json gravado com indentação, a trava barrou o arquivo reformatado'
        def faixa(*regs):
            return triagem.classificar(item, HOJE, {**T, '_regs': list(regs)})
        f, m = faixa(reg('2026-12-20', outro))
        self.assertEqual(f, 'conserta')
        self.assertIn('voltou com outro nome em 2026-12-20 (loja/FALHAS.md:3)', m)
        # a ocorrência com outro nome também já faz mais de 21 dias: fecha, contando os dias a partir dela
        self.assertEqual(faixa(reg('2026-11-25', outro)), ('fecha', 'o último conserto segurou e não voltou há 26 dias'))
        # citar o mesmo arquivo num assunto diferente não é o mesmo erro; assunto parecido sem o arquivo também não
        self.assertEqual(faixa(reg('2026-12-20', 'tradução do rodapé: catalogo.json ganhou um campo opcional novo'))[0], 'fecha')
        self.assertEqual(faixa(reg('2026-12-20', 'relatório regravado com indentação reformatou o arquivo'))[0], 'fecha')

    def test_nome_que_todo_projeto_tem_so_vale_com_a_pasta(self):
        r = triagem.recorrencia
        self.assertTrue(r.mesmo_erro('app.py caiu sem memória ao abrir', 'app.py caiu sem memória ao abrir'))
        self.assertTrue(r.mesmo_erro('app.py travou', 'app.py travou'))
        self.assertFalse(r.mesmo_erro('app.py travou', 'app.py lento'))
        self.assertFalse(r.mesmo_erro('app.py caiu sem memória ao abrir', 'app.py sem botão de salvar na tela ao abrir'))
        self.assertTrue(r.mesmo_erro('catalogo.json duplicou produtos', 'catalogo.json produtos duplicados'))
        self.assertFalse(r.mesmo_erro('catalogo.json duplicou produtos', 'catalogo.json sem o campo preço'))
        self.assertTrue(r.mesmo_erro('api/app.py caiu sem memória ao abrir', '~/x/api/app.py caiu sem memória de novo ao abrir'))
        self.assertFalse(r.mesmo_erro('api/app.py caiu sem memória ao abrir', 'web/app.py caiu sem memória ao abrir'))

    def test_madrugadas(self):
        self.assertEqual(self.faixa(it('madrugadas', noites=1, vezes=1)), 'fecha')
        self.assertEqual(self.faixa(it('madrugadas', noites=7, vezes=7)), 'investiga')
        self.assertEqual(self.faixa(it('madrugadas', 'memória da máquina: 2 aviso(s)', noites=1, vezes=1,
                                       carregado=True, fora_da_fonte_desde='2026-12-01')), 'investiga')
        self.assertEqual(self.faixa(it('madrugadas', noites=3, vezes=3, carregado=True,
                                       fora_da_fonte_desde='2026-12-10')), 'fecha')

    def test_criticas_licoes_grupos(self):
        self.assertEqual(self.faixa(it('críticas', conferir=True, correcao='pendente')), 'conserta')
        f, m = triagem.classificar(it('críticas', conferir=True, correcao='refeito'), HOJE, T)
        self.assertEqual(f, 'fecha')
        self.assertIn('revisor independente', m)
        self.assertEqual(self.faixa(it('lições', licao=True)), 'fecha')
        self.assertEqual(self.faixa(it('loja-grupo')), 'investiga')
        self.assertEqual(self.faixa(it('fonte-nova')), 'sem regra')


class NaPauta(unittest.TestCase):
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

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def grava(self, semana, itens):
        (config.dados(self.cfg, 'pautas') / f'{semana}.json').write_text(json.dumps({'semana': semana, 'itens': itens}))

    def test_prova_com_historico(self):
        um = it('madrugadas', 'rotina x falhou', noites=1, vezes=1)
        outro = it('madrugadas', 'rotina y falhou', noites=1, vezes=1)
        hist = it('falhas que voltam', 'erro antigo', vezes=5, consertos=[{'data': '2026-11-01', 'segurou': True}])
        self.grava('2026-11-30', [um, outro, hist])
        hist2 = dict(hist, consertos=[{'data': '2026-11-01', 'segurou': True}])  # reaparece sem ocorrência nova
        self.grava('2026-12-07', [outro, hist2])
        v = triagem.validar(self.cfg, acompanhar.pautas(self.cfg), '2026-11-30')
        self.assertEqual((v['fecharia'], v['reapareceram']), (3, 1))
        self.assertEqual(v['exemplos'], ['rotina y falhou'])

    def test_desligada_nao_anota_e_ligada_so_anota(self):
        (self.home / 'projetos/loja/LIMITES.md').write_text('| 2026-12-01 | porta ocupada | x | y | z | aberto |\n')
        with mock.patch('zelador.avisar.avisar', return_value='ok'):
            r = pauta.gerar(self.cfg, hoje=HOJE, sem_ia=True)
        p = json.loads(Path(r['pauta']).read_text())
        self.assertNotIn('faixa', p['itens'][0])
        self.cfg['triagem']['ligada'] = True
        avisos = []
        with mock.patch('zelador.avisar.avisar', side_effect=lambda c, t: avisos.append(t) or 'ok'):
            r2 = pauta.gerar(self.cfg, avisar_link=True, hoje=HOJE, sem_ia=True)
        p2 = json.loads(Path(r2['pauta']).read_text())
        self.assertEqual([i['id'] for i in p2['itens']], [i['id'] for i in p['itens']])  # nada muda além da anotação
        self.assertEqual(r2['itens'], r['itens'])
        self.assertEqual(p2['itens'][0]['faixa'], 'investiga')
        self.assertTrue(Path(p2['triagem']['arquivo']).is_file())
        self.assertIn('Triagem (só simulação, nada mudou)', avisos[0])


    def test_fase2_fecha_reabre_e_nao_fecha_de_novo(self):
        self.cfg['triagem'].update(ligada=True, fechar=True)
        itens = [it('madrugadas', 'rotina z falhou', noites=1, vezes=1, evidencia=['20/12: erro']),
                 it('críticas', 'video feio', conferir=True, correcao='refeito'),
                 it('lições', 'use teto', licao=True),
                 it('limites', 'porta ocupada')]
        res, linha = triagem.aplicar(self.cfg, itens, HOJE)
        self.assertEqual({i['titulo'] for i in itens}, {'video feio', 'porta ocupada'})  # crítica espera revisor
        self.assertEqual(len(res['fechados']), 2)
        self.assertIn('2 fechado(s) sozinho(s)', linha)
        # semana seguinte: a mesma noite listada de novo não reabre; a lição igual também não
        prox = HOJE + dt.timedelta(days=7)
        itens2 = [it('madrugadas', 'rotina z falhou', noites=1, vezes=1, evidencia=['20/12: erro']),
                  it('lições', 'use teto', licao=True)]
        triagem.aplicar(self.cfg, itens2, prox)
        self.assertEqual(itens2, [])
        # depois: aconteceu de novo (noite nova) → reabre em "investiga" e não fecha sozinho outra vez
        itens3 = [it('madrugadas', 'rotina z falhou', noites=1, vezes=1, evidencia=['03/01: erro'])]
        res3, _ = triagem.aplicar(self.cfg, itens3, prox + dt.timedelta(days=7))
        self.assertEqual(res3['reabertos'], ['rotina z falhou'])
        self.assertEqual(itens3[0]['faixa'], 'investiga')
        itens4 = [it('madrugadas', 'rotina z falhou', noites=1, vezes=1, evidencia=['10/01: erro'])]
        triagem.aplicar(self.cfg, itens4, prox + dt.timedelta(days=14))
        self.assertEqual(itens4[0]['faixa'], 'investiga')

    def test_fase2_falha_que_volta_reabre_so_com_ocorrencia_nova(self):
        self.cfg['triagem'].update(ligada=True, fechar=True)
        velho = [{'data': '2026-11-20', 'segurou': True}]
        itens = [it('falhas que voltam', 'erro antigo', vezes=5, consertos=velho)]
        triagem.aplicar(self.cfg, itens, HOJE)
        self.assertEqual(itens, [])
        igual = [it('falhas que voltam', 'erro antigo', vezes=5, consertos=velho)]
        triagem.aplicar(self.cfg, igual, HOJE + dt.timedelta(days=7))
        self.assertEqual(igual, [])
        novo = [it('falhas que voltam', 'erro antigo', vezes=6, consertos=velho + [{'data': '2026-12-25', 'segurou': False}])]
        triagem.aplicar(self.cfg, novo, HOJE + dt.timedelta(days=14))
        self.assertEqual(len(novo), 1)
        self.assertEqual(novo[0]['faixa'], 'investiga')


class ReabreFechado(NaPauta):
    ANTIGO = {'quando': '2026-11-30', 'fonte': 'falhas que voltam', 'titulo': 'catalogo.json regravado com indentação reformatou tudo',
              'ultima': '2026-11-05', 'evidencia': ['2026-11-05 · catalogo.json regravado com indentação'], 'motivo': 'x'}
    NOVO = {'arquivo': '/x/loja/FALHAS.md', 'linha': 3, 'dia': dt.date(2026, 12, 20),
            'texto': 'publicação da loja: catalogo.json regravado com indentação, a trava viu que reformatou o arquivo'}

    def fechar(self, *itens):
        (config.dados(self.cfg) / 'fechados.json').write_text(json.dumps({'velho': dict(self.ANTIGO)}))
        with mock.patch('zelador.recorrencia.todos', return_value=[self.NOVO]):
            return triagem.fechar(self.cfg, list(itens), HOJE)

    def test_fechado_que_saiu_da_pauta_reabre(self):
        mantidos, _, reabertos = self.fechar()
        self.assertEqual([i['id'] for i in reabertos], ['velho'])
        self.assertIn('voltou com outro nome em 2026-12-20', mantidos[0]['motivo_faixa'])

    def test_so_deixa_de_reabrir_se_outro_item_aberto_ja_representa(self):
        novo = it('falhas que voltam', self.NOVO['texto'], vezes=4)
        self.assertEqual(self.fechar({**novo, 'faixa': 'conserta', 'motivo_faixa': 'm'})[2], [])
        mantidos, fechados, reabertos = self.fechar({**novo, 'faixa': 'fecha', 'motivo_faixa': 'm'})
        self.assertEqual((len(fechados), [i['id'] for i in reabertos]), (1, ['velho']))


if __name__ == '__main__':
    unittest.main()
