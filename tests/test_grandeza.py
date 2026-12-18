"""Análise de ordem de grandeza: escolha do alvo sem IA, evidência, cartões estáveis, uma chamada por semana."""
import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from zelador import config, grandeza, pauta

HOJE = dt.date(2026, 12, 21)
RESPOSTA = {'resumo': 'O maior ganho é tirar a IA da conferência.', 'reconstrucao': 'Uma fila só.',
            'oportunidades': [
                {'titulo': 'Trocar a conferência por regra fixa', 'categoria': 4, 'simples': 'Você deixa de pagar a IA.',
                 'proposta': 'regex no lugar do modelo', 'evidencia': 'FALHAS.md linha 2', 'metrica_atual': '3 falhas/semana',
                 'ganho': '-90% de tokens', 'comprovado': False, 'custo': '2 h', 'riscos': 'falso negativo',
                 'validacao': 'rodar as duas por 1 semana', 'reversao': 'chave liga/desliga', 'prioridade': 'alta'},
                {'titulo': 'Cache do download', 'categoria': 3, 'prioridade': 'xyz'}]}


class Grandeza(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.proj = self.home / 'projetos'
        for n in ('loja', 'blog'):
            (self.proj / n).mkdir(parents=True)
        (self.proj / 'loja/README.md').write_text('# Loja\n\n## O processo, do início ao fim\n\n1. baixa\n2. confere\n\n## Outra\nx\n')
        (self.proj / 'loja/FALHAS.md').write_text('| 2026-12-20 | conferência travou token=abc123segredo | teto | infra |\n')
        (self.proj / 'loja/app.py').write_text('print(1)\n' * 30)
        (self.proj / 'loja/node_modules').mkdir()
        (self.proj / 'loja/node_modules/x.js').write_text('a\n' * 999)
        self.env = mock.patch.dict(os.environ, {'HOME': str(self.home),
                                                'ZELADOR_CONFIG': str(self.home / 'nao-existe.toml')})
        self.env.start()
        self.cfg = config.carregar()
        self.cfg['geral']['raizes'] = [str(self.proj)]
        self.cfg['geral']['dados'] = str(self.home / 'dados')
        self.script = self.home / 'ia.py'
        self.log = self.home / 'chamadas.txt'
        self.script.write_text('import sys,json\nopen(%r,"a").write(sys.stdin.read()+"\\n=====\\n")\n'
                               'print(json.dumps({"status":"ok","texto":%r}))\n' % (str(self.log), json.dumps(RESPOSTA)))
        self.cfg['grandeza']['comando'] = ['python3', str(self.script)]
        self.itens = [pauta.item('madrugadas', 'loja: 3 aviso(s) da madrugada', 'ver log', ['x'], 'alta', projetos=['loja']),
                      pauta.item('limites', 'blog barrou no deploy', 'destravar', ['blog/LIMITES.md'], 'baixa')]

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def chamadas(self):
        return self.log.read_text().count('=====') if self.log.is_file() else 0

    def test_escolhe_pelo_peso_e_pula_o_recente(self):
        self.assertEqual(grandeza.escolher(self.cfg, self.itens, HOJE, {})[0], 'loja')
        self.assertEqual(grandeza.escolher(self.cfg, self.itens, HOJE, {'loja': ['2026-12-14']})[0], 'blog')
        self.assertIsNone(grandeza.escolher(self.cfg, [], HOJE, {}))
        self.cfg['grandeza']['ignorar'] = ['loja']
        self.assertEqual(grandeza.escolher(self.cfg, self.itens, HOJE, {})[0], 'blog')
        critica = pauta.item('críticas', 'blog ficou feio', 'ver', [], 'alta', conferir=True)
        self.cfg['grandeza']['ignorar'] = []
        self.assertEqual(grandeza.escolher(self.cfg, [critica, critica, self.itens[0]], HOJE, {})[0], 'loja')

    def test_evidencia_tem_processo_falhas_e_oculta_segredo(self):
        ev = grandeza.evidencia(self.cfg, 'loja', self.proj / 'loja', self.itens, HOJE)
        self.assertIn('O processo, do início ao fim', ev)
        self.assertNotIn('## Outra', ev)
        self.assertIn('conferência travou', ev)
        self.assertNotIn('abc123segredo', ev)
        self.assertIn('Código: 30 linhas', ev)  # node_modules fica fora do tamanho
        self.assertIn('loja: 3 aviso(s) da madrugada', ev)

    def test_uma_chamada_por_semana_e_cartoes_estaveis(self):
        out, erro = grandeza.fonte(self.cfg, self.itens, HOJE, pauta.item)
        self.assertEqual(erro, '')
        self.assertEqual(self.chamadas(), 1)
        self.assertIn('Analise profundamente este sistema', self.log.read_text())
        self.assertEqual(len(out), 2)
        c = out[0]
        self.assertEqual(c['fonte'], grandeza.FONTE)
        self.assertEqual(c['gravidade'], 'alta')
        self.assertEqual(out[1]['gravidade'], 'média')  # prioridade inválida vira média
        self.assertTrue(any('estimativa' in e for e in c['evidencia']))
        self.assertTrue(Path(c['evidencia'][-1].split(': ', 1)[1]).is_file())  # relatório .md gravado
        # dois dias depois: não chama de novo, mas os cartões continuam na fonte com o mesmo id
        out2, _ = grandeza.fonte(self.cfg, self.itens, HOJE + dt.timedelta(days=2), pauta.item)
        self.assertEqual(self.chamadas(), 1)
        self.assertEqual([i['id'] for i in out2], [i['id'] for i in out])
        # semana seguinte: analisa o próximo (blog), e os cartões da loja seguem valendo
        out3, _ = grandeza.fonte(self.cfg, self.itens, HOJE + dt.timedelta(days=7), pauta.item)
        self.assertEqual(self.chamadas(), 2)
        self.assertEqual({i['projetos'][0] for i in out3}, {'loja', 'blog'})
        # depois de repetir_semanas, a análise velha sai da fonte
        self.cfg['grandeza']['comando'] = []
        out4, _ = grandeza.fonte(self.cfg, self.itens, HOJE + dt.timedelta(days=29), pauta.item)
        self.assertEqual({i['projetos'][0] for i in out4}, {'blog'})

    def test_desligado_e_sem_ia_nao_chamam(self):
        self.cfg['grandeza']['comando'] = []
        self.assertEqual(grandeza.fonte(self.cfg, self.itens, HOJE, pauta.item), ([], ''))
        self.cfg['grandeza']['comando'] = ['python3', str(self.script)]
        self.assertEqual(grandeza.fonte(self.cfg, self.itens, HOJE, pauta.item, sem_ia=True), ([], ''))
        self.assertEqual(self.chamadas(), 0)

    def test_falha_da_ia_nao_derruba_a_pauta(self):
        self.cfg['grandeza']['comando'] = ['false']
        out, erro = grandeza.fonte(self.cfg, self.itens, HOJE, pauta.item)
        self.assertEqual(out, [])
        self.assertIn('loja', erro)
        self.assertFalse((config.dados(self.cfg, 'grandeza') / 'historico.json').is_file())  # tenta de novo depois

    def test_pauta_inteira_traz_os_cartoes_sem_mandar_ao_explicar(self):
        (self.proj / 'loja/LIMITES.md').write_text('| 2026-12-01 | loja travou | cota | esperar | pedir mais | aberto |\n')
        self.cfg['explicar']['comando'] = ['false']
        with mock.patch('zelador.avisar.avisar', return_value='ok'):
            pauta.gerar(self.cfg, hoje=HOJE)
        p = json.loads((config.dados(self.cfg, 'pautas') / f'{HOJE:%F}.json').read_text())
        g = [i for i in p['itens'] if i['fonte'] == grandeza.FONTE]
        self.assertEqual(len(g), 2)
        self.assertEqual(g[0]['explicacao']['causa'], 'Tipo: IA trocada por regra fixa')
        self.assertEqual(self.chamadas(), 1)
        from zelador import acompanhar, painel
        evo = acompanhar.evolucao(self.cfg, acompanhar.carregar_historico(self.cfg))
        self.assertEqual(evo[-1]['novos'], 1)  # só o limite; as oportunidades ficam fora do gráfico
        self.assertIn('efeito', painel.dados_do_painel(self.cfg))


if __name__ == '__main__':
    unittest.main()
