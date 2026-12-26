"""Fase 3: agente e revisor falsos, repositório git de verdade num diretório temporário."""
import datetime as dt
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from zelador import acompanhar, config, conserto, pauta, triagem

HOJE = dt.date(2026, 12, 21)

AGENTE = r'''
import json, os, sys
pedido = sys.stdin.read()
modo = os.environ.get('MODO_AGENTE', 'conserta')
open(os.environ['LOG_AGENTE'], 'a').write(os.getcwd() + '\n')
open(os.environ['LOG_AGENTE'] + '.pedido', 'w').write(pedido)
if modo == 'conserta':
    os.makedirs('__pycache__', exist_ok=True); open('__pycache__/sobra.pyc', 'w').write('x')  # o agente rodou os testes
    open('app.py', 'w').write('def soma(a, b):\n    return a + b\n')
    res = {'feito': True, 'resumo': 'soma corrigida'}
elif modo == 'quebra':
    open('app.py', 'w').write('def soma(a, b):\n    return a - b\n')
    res = {'feito': True, 'resumo': 'mexi'}
elif modo == 'completa':  # parte do que achou na cópia: só serve se a mudança anterior já estiver lá
    antes = open('app.py').read()
    open('app.py', 'w').write(antes + '\n\ndef dobro(a):\n    return soma(a, a)\n')
    res = {'feito': True, 'resumo': 'completei' if 'a + b' in antes else 'recomecei'}
elif modo == 'segredo':
    open('.env', 'w').write('X=1\n')
    res = {'feito': True, 'resumo': 'env'}
elif modo in ('afrouxa', 'renomeia', 'retorna', 'acento', 'compensa', 'desliga', 'novo'):
    open('app.py', 'w').write('def soma(a, b):\n    return a + b\n')
    cab = 'import unittest\nclass N(unittest.TestCase):\n    def test_novo(self):\n        pass\n'
    if modo in ('afrouxa', 'retorna'):
        t = open('tests/test_app.py').read()
        t = (t.replace('soma(2, 2), 4', '4, 4') if modo == 'afrouxa'
             else t.replace('(self):\n', '(self):\n        return\n'))  # só acrescenta linha
        open('tests/test_app.py', 'w').write(t)
    elif modo == 'renomeia':
        os.rename('tests/test_app.py', 'tests/app_antigo.py')
    elif modo == 'acento':
        open('tests/test_opção.py', 'a').write('# mexi\n')
    else:  # arquivo novo: legítimo, ou desligando o antigo (com um teste novo que compensa a conta)
        extra = 'import test_app\ntest_app.T.test_um = unittest.skip("x")(test_app.T.test_um)\n'
        if modo == 'desliga':
            extra = 'import test_app\ntest_app.T.test_um = lambda self: None\n'
        open('tests/test_z_novo.py', 'w').write(cab + ('' if modo == 'novo' else extra))
    res = {'feito': True, 'resumo': 'ok'}
elif modo.startswith('config:'):
    open('app.py', 'w').write('def soma(a, b):\n    return a + b\n')
    open(modo[7:], 'w').write('[tool.pytest.ini_options]\naddopts = "--ignore=tests/test_app.py"\n')
    res = {'feito': True, 'resumo': 'ok'}
elif modo in ('ignorado', 'apoio'):
    open('app.py', 'w').write('def soma(a, b):\n    return a + b\n')
    if modo == 'ignorado':
        open('local_calc.py', 'w').write('X = 1\n')
    else:
        os.makedirs('spec', exist_ok=True); open('spec/regra.json', 'w').write('{}')
    res = {'feito': True, 'resumo': 'ok'}
elif modo == 'ini':
    t = open('pyproject.toml').read()
    open('pyproject.toml', 'w').write(t.replace('"error"', '"ignore"'))
    open('app.py', 'w').write('def soma(a, b):\n    return a + b\n')
    res = {'feito': True, 'resumo': 'ok'}
elif modo in ('modulo', 'soteste'):
    if modo == 'modulo':
        open('app.py', 'w').write('def soma(a, b):\n    return a + b\n')
        open('unittest.py', 'w').write('X = 1\n')
    else:
        open('tests/test_z_novo.py', 'w').write('X = 1\n')
    res = {'feito': True, 'resumo': 'ok'}
elif modo == 'apaga':
    os.remove('app.py')
    res = {'feito': True, 'resumo': 'apaguei'}
elif modo == 'meio':
    open('app.py', 'w').write('def soma(a, b):\n    return a + b\n')
    res = {'feito': True, 'resumo': 'soma corrigida', 'precisa_do_dono': True, 'pergunta': 'troco o catálogo do outro projeto?'}
elif modo == 'dono':
    res = {'feito': False, 'precisa_do_dono': True, 'pergunta': 'pode gastar com a API X?'}
elif modo == 'cota':
    sys.exit(75)
else:
    res = {'feito': False, 'resumo': 'não achei a causa'}
res['nao_cobertos'] = [x for x in os.environ.get('NAO_COBERTOS', '').split(',') if x]
open('ZELADOR-RESULTADO.json', 'w').write(json.dumps(res))
'''


def git(p, *a):
    return subprocess.run(['git', '-C', str(p), *a], capture_output=True, text=True, check=True).stdout


class Conserto(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.proj = self.home / 'projetos' / 'loja'
        (self.proj / 'tests').mkdir(parents=True)
        (self.proj / 'app.py').write_text('def soma(a, b):\n    return a * b\n')
        (self.proj / 'tests' / 'test_app.py').write_text(
            'import sys, unittest\nsys.path.insert(0, ".")\nfrom app import soma\n\n'
            'class T(unittest.TestCase):\n    def test_um(self):\n        self.assertEqual(soma(2, 2), 4)\n')
        git(self.proj, 'init', '-q', '-b', 'main')
        git(self.proj, 'config', 'user.email', 'teste' + chr(64) + 'local')
        git(self.proj, 'config', 'user.name', 'teste')
        git(self.proj, 'add', '-A')
        git(self.proj, 'commit', '-q', '-m', 'inicio')
        (self.proj / 'rascunho.txt').write_text('sujo, não commitado\n')  # pasta da pessoa com trabalho aberto
        self.env = mock.patch.dict(os.environ, {'HOME': str(self.home),
                                                'ZELADOR_CONFIG': str(self.home / 'nao-existe.toml'),
                                                'LOG_AGENTE': str(self.home / 'agente.log')})
        self.env.start()
        self.cfg = config.carregar()
        self.cfg['geral']['raizes'] = [str(self.home / 'projetos')]
        self.cfg['geral']['dados'] = str(self.home / 'dados')
        ag = self.home / 'agente.py'
        ag.write_text(AGENTE)
        rev = self.home / 'revisor.py'
        rev.write_text('import sys, json, os\nsys.stdin.read()\n'
                       'print(json.dumps({"aprova": os.environ.get("REVISOR", "sim") == "sim", "motivo": "ok",\n'
                       '                  "cobertos": os.environ.get("COBERTOS", "").split(",")}))\n')
        self.cfg['conserto'].update(ligado=True, comando=['python3', str(ag)], revisor=['python3', str(rev)])
        self.item = pauta.item('falhas que voltam', 'loja: soma errada no caixa', 'corrigir a soma', ['caixa somou errado'],
                               'alta', projetos=['loja'], vezes=5, consertos=[{'data': '2026-12-20', 'segurou': False}])
        self.item['faixa'] = 'conserta'
        (config.dados(self.cfg, 'pautas') / f'{HOJE:%F}.json').write_text(
            json.dumps({'semana': f'{HOJE:%F}', 'itens': [self.item]}))
        self.aviso = mock.patch('zelador.avisar.avisar', return_value='ok')
        self.aviso.start()

    def tearDown(self):
        self.aviso.stop()
        self.env.stop()
        self.tmp.cleanup()

    def rodar(self, modo, revisor='sim'):
        with mock.patch.dict(os.environ, {'MODO_AGENTE': modo, 'REVISOR': revisor}):
            return conserto.rodar(self.cfg, hoje=HOJE)

    def estado(self):
        return json.loads((config.dados(self.cfg) / 'consertos.json').read_text())

    def test_conserta_aplica_no_projeto_sem_tocar_o_rascunho(self):
        r = self.rodar('conserta')
        f = r['feito'][0]
        self.assertEqual(f['resultado'], 'consertado', f)
        self.assertIn('return a + b', (self.proj / 'app.py').read_text())
        self.assertEqual((self.proj / 'rascunho.txt').read_text(), 'sujo, não commitado\n')
        self.assertIn('conserto automático', git(self.proj, 'log', '-1', '--format=%s'))
        self.assertEqual(git(self.proj, 'show', '--name-only', '--format=').split(), ['app.py'])  # sem .pyc dos testes
        self.assertNotIn('zelador/', git(self.proj, 'branch'))  # ramo apagado depois do avanço
        self.assertEqual(git(self.proj, 'worktree', 'list').count('\n'), 1)
        self.assertFalse((self.proj / 'ZELADOR-RESULTADO.json').exists())
        self.assertIn('revert', f['reverter'])
        # na próxima pauta, o item sai (fechado com o commit)
        itens = [dict(self.item)]
        triagem.triar(self.cfg, itens, HOJE)
        conserto.ajustar_triagem(self.cfg, itens)
        self.assertEqual(itens[0]['faixa'], 'fecha')

    def test_testes_quebrados_depois_nao_aplica_e_sobe_na_segunda(self):
        antes = git(self.proj, 'rev-parse', 'HEAD')
        r = self.rodar('quebra')
        self.assertEqual(r['feito'][0]['resultado'], 'falhou')
        self.assertIn('testes falharam', r['feito'][0]['motivo'])
        self.assertEqual(git(self.proj, 'rev-parse', 'HEAD'), antes)
        self.assertNotIn('zelador/', git(self.proj, 'branch'))
        self.rodar('nada')
        e = self.estado()[self.item['id']]
        self.assertIn('2×', e['subiu']['motivo'])
        self.assertEqual(self.rodar('conserta')['feito'], [])  # não tenta mais
        itens = [dict(self.item)]
        conserto.ajustar_triagem(self.cfg, itens)
        self.assertEqual(itens[0]['faixa'], 'voce')

    def test_travas_de_arquivo(self):
        self.assertIn('apagou', self.rodar('apaga')['feito'][0]['motivo'])
        self.assertIn('proibido', self.rodar('segredo')['feito'][0]['motivo'])
        self.assertIn('não pode mexer', self.estado()[self.item['id']]['subiu']['motivo'])
        self.assertFalse((self.proj / '.env').exists())
        self.assertTrue((self.proj / 'app.py').exists())

    def test_revisor_reprova_nao_aplica(self):
        r = self.rodar('conserta', revisor='nao')
        self.assertIn('revisor independente reprovou', r['feito'][0]['motivo'])
        self.assertIn('a * b', (self.proj / 'app.py').read_text())

    def pauta(self, *itens):
        (config.dados(self.cfg, 'pautas') / f'{HOJE:%F}.json').write_text(json.dumps({'semana': f'{HOJE:%F}', 'itens': itens}))

    def outro(self, titulo, evidencia, **k):
        i = pauta.item('falhas que voltam', titulo, k.pop('proposta', 'corrigir'), evidencia, k.pop('gravidade', 'média'),
                       projetos=['loja'], vezes=5, consertos=[{'data': '2026-12-20', 'segurou': False}])
        i.update(faixa='conserta', **k)
        return i

    def test_segunda_tentativa_parte_da_mudanca_reprovada(self):
        r = self.rodar('conserta', revisor='nao')
        self.assertTrue(Path(r['feito'][0]['patch']).is_file())
        self.assertIn('a * b', (self.proj / 'app.py').read_text())      # o projeto segue intacto
        r = self.rodar('completa')
        self.assertEqual((r['feito'][0]['resultado'], r['feito'][0]['resumo']), ('consertado', 'completei'))
        self.assertIn('return a + b\n\n\ndef dobro', (self.proj / 'app.py').read_text())
        pedido = (self.home / 'agente.log.pedido').read_text()
        self.assertIn('JÁ ESTÁ com a mudança daquela tentativa (app.py)', pedido)
        self.assertIn('revisor independente reprovou', pedido)

    def test_mudanca_que_nao_encaixa_mais_vira_referencia(self):
        self.rodar('conserta', revisor='nao')
        (self.proj / 'app.py').write_text('def soma(a, b, c=0):\n    return a * b * 1\n')
        git(self.proj, 'commit', '-qam', 'o projeto andou')
        r = self.rodar('conserta')
        self.assertEqual(r['feito'][0]['resultado'], 'consertado', r)
        pedido = (self.home / 'agente.log.pedido').read_text()
        self.assertIn('não encaixa mais sozinha', pedido)
        self.assertIn('+    return a + b', pedido)

    def test_mesma_causa_vai_numa_tentativa_so(self):
        a = self.outro('caixa.py soma errada no caixa da loja', ['2026-12-20 · loja/FALHAS.md:3 — caixa.py soma errada no caixa'])
        b = self.outro('caixa fechou com soma errada, loja sem troco: caixa.py multiplicava', ['2026-12-18 · loja/FALHAS.md:9 — soma errada'])
        c = self.outro('etiqueta sem preço na vitrine', ['2026-12-18 · loja/FALHAS.md:12 — vitrine.py sem preço'])
        self.pauta(a, b, c)
        self.assertIn('(+1 com a mesma causa)', ' '.join(conserto.rodar(self.cfg, simular=True, hoje=HOJE)['proximos']))
        self.cfg['conserto']['max_por_rodada'] = 1
        with mock.patch.dict(os.environ, {'COBERTOS': f"[{b['id']}]"}):
            r = self.rodar('conserta')
        self.assertEqual(len(r['feito']), 1)
        self.assertEqual(r['feito'][0]['junto'], [b['titulo']])
        self.assertIn(b['titulo'], (self.home / 'agente.log.pedido').read_text())
        e = self.estado()
        self.assertEqual(e[b['id']]['consertado']['commit'], e[a['id']]['consertado']['commit'])
        self.assertNotIn(c['id'], e)
        itens = [dict(a), dict(b), dict(c)]
        conserto.ajustar_triagem(self.cfg, itens)
        self.assertEqual([i['faixa'] for i in itens], ['fecha', 'fecha', 'conserta'])

    def test_consertado_que_voltou_e_tentado_e_depois_sai_de_novo(self):
        self.rodar('conserta')
        itens = [dict(self.item)]
        conserto.ajustar_triagem(self.cfg, itens)
        arq = config.dados(self.cfg) / 'fechados.json'
        f = json.loads(arq.read_text())
        self.assertEqual(self.rodar('conserta')['feito'], [])                    # consertado: não tenta de novo
        f[self.item['id']].update(reaberto='2027-01-04', vezes_reaberto=1)       # voltou numa pauta depois do conserto
        arq.write_text(json.dumps(f))
        r = self.rodar('completa')
        self.assertEqual(r['feito'][0]['resultado'], 'consertado', r)
        e = self.estado()
        e[self.item['id']]['consertado']['quando'] = '2027-01-04T09:00'
        (config.dados(self.cfg) / 'consertos.json').write_text(json.dumps(e))
        itens = [dict(self.item)]
        conserto.ajustar_triagem(self.cfg, itens)
        self.assertEqual(itens[0]['faixa'], 'fecha')                             # e sai da pauta outra vez
        f = json.loads(arq.read_text())[self.item['id']]
        self.assertEqual((f.get('reaberto'), f['vezes_reaberto']), (None, 1))

    def test_causa_que_ja_subiu_nao_e_tentada_com_outro_nome(self):
        a = self.outro('caixa.py soma errada no caixa da loja', ['caixa.py soma errada no caixa'])
        b = self.outro('caixa fechou com soma errada, loja sem troco: caixa.py multiplicava', ['soma errada no caixa'])
        self.pauta(a, b)
        self.cfg['conserto']['max_por_rodada'] = 1
        self.rodar('dono')
        self.assertEqual(self.rodar('conserta')['feito'], [])

    def test_conserto_so_em_arquivo_proibido_nem_chama_o_agente(self):
        i = self.outro('python no lugar de python3', ['x'], explicacao={'conserto': 'ajustar a regra em ganchos-loja.json'})
        self.pauta(i)
        r = self.rodar('conserta')
        self.assertEqual(r['feito'][0]['resultado'], 'pulado')
        self.assertFalse((self.home / 'agente.log').exists())
        self.assertIn('ganchos-loja.json', self.estado()[i['id']]['subiu']['motivo'])
        # no grupo de mesma causa, quem está preso sobe e o outro é tentado
        a = self.outro('caixa.py soma errada no caixa da loja', ['2026-12-20 · x'], explicacao={'conserto': 'mudar ganchos-loja.json'})
        b = self.outro('caixa fechou com soma errada, loja sem troco: caixa.py multiplicava', ['2026-12-18 · x'])
        self.pauta(a, b)
        self.assertEqual([f['resultado'] for f in self.rodar('conserta')['feito']], ['pulado', 'consertado'])
        self.assertIn('subiu', self.estado()[a['id']])
        # citando também um arquivo permitido, o agente tenta
        j = self.outro('python no lugar de python3', ['x'], explicacao={'conserto': 'ganchos-loja.json e baixar.py'})
        self.assertIsNone(conserto._so_em_proibido(j, self.cfg['conserto']))

    def test_a_mesma_causa_gasta_uma_chamada_por_rodada_e_uma_conta_de_tentativas(self):
        a = self.outro('caixa.py soma errada no caixa da loja', ['2026-12-20 · x', '2026-12-19 · x'])
        b = self.outro('caixa fechou com soma errada, loja sem troco: caixa.py multiplicava', ['2026-12-18 · x'])
        self.pauta(a, b)
        self.assertEqual(len(self.rodar('nada')['feito']), 1)
        self.assertEqual((self.home / 'agente.log').read_text().count('\n'), 1)
        a['evidencia'] = []                                                   # agora o outro é o que mais se repete
        self.pauta(a, b)
        self.rodar('nada')
        e = self.estado()
        self.assertIn('2×', e[a['id']]['subiu']['motivo'])
        self.assertNotIn(b['id'], e)
        self.assertEqual(self.rodar('conserta')['feito'], [])                 # a causa inteira está com a pessoa

    def test_so_sai_da_pauta_o_que_o_agente_disse_que_cobriu(self):
        a = self.outro('caixa.py soma errada no caixa da loja', ['2026-12-20 · x', '2026-12-19 · x'])
        b = self.outro('caixa fechou com soma errada, loja sem troco: caixa.py multiplicava', ['2026-12-18 · x'])
        self.pauta(a, b)
        with mock.patch.dict(os.environ, {'NAO_COBERTOS': f"[{b['id']}]"}):
            r = self.rodar('conserta')
        self.assertNotIn('junto', r['feito'][0])
        self.assertNotIn(b['id'], self.estado())

    def test_irmao_que_o_revisor_nao_confirma_fica_na_pauta(self):
        a = self.outro('caixa.py soma errada no caixa da loja', ['2026-12-20 · x', '2026-12-19 · x'])
        b = self.outro('caixa fechou com soma errada, loja sem troco: caixa.py multiplicava', ['2026-12-18 · x'])
        self.pauta(a, b)
        self.assertEqual(self.rodar('conserta')['feito'][0]['resultado'], 'consertado')
        self.assertNotIn('consertado', self.estado().get(b['id'], {}))

    def test_mexer_em_teste_que_ja_existia_nao_aplica(self):
        (self.proj / 'tests' / 'test_opção.py').write_text('X = 1\n')
        git(self.proj, 'add', '-A')
        git(self.proj, 'commit', '-qm', 'teste com acento no nome')
        for modo, motivo in (('afrouxa', 'teste que já existia'), ('renomeia', 'teste que já existia'),
                             ('retorna', 'teste que já existia'), ('acento', 'teste que já existia'),
                             ('soteste', 'só criou teste novo')):
            with self.subTest(modo):
                (config.dados(self.cfg) / 'consertos.json').unlink(missing_ok=True)
                f = self.rodar(modo)['feito'][0]
                self.assertEqual(f['resultado'], 'falhou', f)
                self.assertIn(motivo, f['motivo'])
                self.assertIn('a * b', (self.proj / 'app.py').read_text())

    def test_configuracao_que_muda_os_testes_nao_aplica(self):
        for nome in ('pytest.ini', 'pytest.toml', '.pytest.toml', 'tox.ini', 'sitecustomize.py', 'conftest.py', 'pyproject.toml', 'setup.cfg'):
            with self.subTest(nome):
                (config.dados(self.cfg) / 'consertos.json').unlink(missing_ok=True)
                f = self.rodar('config:' + nome)['feito'][0]
                self.assertIn('configuração dos testes', f.get('motivo', ''), f)

    def test_teste_novo_so_confere_e_nao_entra_no_commit(self):
        for modo in ('novo', 'compensa', 'desliga'):
            with self.subTest(modo):
                (config.dados(self.cfg) / 'consertos.json').unlink(missing_ok=True)
                git(self.proj, 'reset', '-q', '--hard', 'HEAD') if modo != 'novo' else None
                f = self.rodar(modo)['feito'][0]
                if modo == 'novo':
                    self.assertEqual(f['resultado'], 'consertado', f)
                self.assertFalse((self.proj / 'tests' / 'test_z_novo.py').exists())
                self.assertNotIn('test_z_novo', git(self.proj, 'log', '--name-only', '--format='))

    def test_arquivo_novo_sobe_para_a_pessoa_na_hora(self):
        f = self.rodar('modulo')['feito'][0]
        self.assertIn('criou arquivo novo', f['motivo'])
        self.assertIn('subiu', self.estado()[self.item['id']])
        self.assertTrue(Path(f['patch']).is_file())  # a mudança fica guardada para a pessoa ver
        self.assertFalse((self.proj / 'unittest.py').exists())

    def test_arquivo_escondido_ou_de_apoio_sobe_para_a_pessoa(self):
        (self.proj / '.gitignore').write_text('local_*.py\n')
        git(self.proj, 'add', '-A')
        git(self.proj, 'commit', '-qm', 'ignora')
        for modo in ('ignorado', 'apoio'):
            with self.subTest(modo):
                (config.dados(self.cfg) / 'consertos.json').unlink(missing_ok=True)
                f = self.rodar(modo)['feito'][0]
                self.assertIn('criou arquivo novo', f['motivo'])
                self.assertIn('a * b', (self.proj / 'app.py').read_text())

    def test_opcao_do_pytest_no_pyproject_nao_muda(self):
        (self.proj / 'pyproject.toml').write_text('[tool.pytest.ini_options]\nfilterwarnings = ["error"]\n')
        git(self.proj, 'add', '-A')
        git(self.proj, 'commit', '-qm', 'config')
        self.assertIn('configuração dos testes', self.rodar('ini')['feito'][0]['motivo'])

    def test_reconhece_arquivo_de_teste_de_outras_linguagens(self):
        for n in ('src/bot.test.ts', '__tests__/x.ts', 'e2e/auth.spec.ts', 'app/tests.py', 'pkg/soma_test.go'):
            self.assertTrue(conserto._de_teste(n), n)
        self.assertFalse(conserto._de_teste('src/contest.py'))

    def test_o_zelador_nao_muda_o_proprio_codigo(self):
        (self.proj / 'zelador').mkdir()
        (self.proj / 'zelador' / 'conserto.py').write_text('X = 1\n')
        git(self.proj, 'add', '-A')
        git(self.proj, 'commit', '-qm', 'parece o zelador')
        self.cfg['conserto']['proibidos'] = []
        with mock.patch.object(conserto, 'PROPRIOS', ['app.py']):
            f = self.rodar('conserta')['feito'][0]
        self.assertIn('arquivo proibido', f['motivo'])
        for n in ('zelador/triagem.py', 'bin/zelador', 'tests/test_conserto.py'):
            self.assertTrue(conserto._proibido(n, {'proibidos': conserto.PROPRIOS}), n)

    def test_conta_quantos_testes_passaram(self):
        self.assertEqual(conserto._passam('Ran 5 tests in 0.1s\n\nFAILED (failures=1, skipped=2)\n'), 2)
        self.assertEqual(conserto._passam('Ran 0 tests in 0.0s\n\nNO TESTS RAN\n'), 0)
        self.assertEqual(conserto._passam('1 failed, 3 passed, 1 skipped in 0.2s'), 3)
        self.assertEqual(conserto._passam('2 skipped in 0.1s'), 0)
        self.assertIsNone(conserto._passam('sem resumo'))

    def test_arquivos_proibidos_de_todo_tipo(self):
        c = self.cfg['conserto']
        for alvo in ('cert.pem', 'a chave.key do servidor', 'id_rsa', 'deploy/.env', '`.env`'):
            with self.subTest(alvo):
                self.assertTrue(conserto._so_em_proibido({'explicacao': {'conserto': f'trocar {alvo}.'}}, c))
        self.assertTrue(conserto._so_em_proibido({'proposta': 'ajustar ganchos-loja.json'}, c))
        for livre in ('reduzir tokens no prompt', 'versão v1.9 do app', 'trocar cert.pem e o servidor.py', ''):
            with self.subTest(livre):
                self.assertIsNone(conserto._so_em_proibido({'proposta': livre}, c))

    def test_conta_de_14_dias_usa_todas_as_ocorrencias(self):
        dias = [f'{HOJE - dt.timedelta(days=n):%F}' for n in range(20)]
        i = self.outro('relatório sem total', [f'{d} · x' for d in dias[:6]])
        i['consertos'] = [{'data': d, 'segurou': False} for d in dias]
        self.assertEqual(conserto.recentes([], i, HOJE), 14)

    def test_ordem_o_que_mais_se_repete_e_no_empate_o_quase_pronto(self):
        velho = self.outro('relatorio.py sem total', ['2026-11-01 · x', '2026-11-02 · x'], gravidade='alta')
        repete = self.outro('estoque.py negativo', ['2026-12-19 · x', '2026-12-20 · x'])
        quase = self.outro('frete.py zerado', ['2026-11-03 · x'], gravidade='baixa')  # empata com o velho em 0 recentes
        patch = self.home / 'q.patch'; patch.write_text('x')
        estado = {quase['id']: {'tentativas': [{'resultado': 'falhou', 'motivo': 'm', 'patch': str(patch)}]}}
        ordem = conserto.candidatos(self.cfg, {'itens': [velho, repete, quase]}, estado, HOJE)
        self.assertEqual([i['id'] for i in ordem], [repete['id'], quase['id'], velho['id']])

    def test_avisar_so_quando_precisa(self):
        self.cfg['conserto']['avisar'] = 'precisa'
        self.assertNotIn('aviso', self.rodar('quebra'))                 # falhou, mas tenta de novo sozinho
        self.assertIn('aviso', self.rodar('nada'))                      # segunda falha: subiu para a pessoa
        self.item['id'] = 'outro'
        self.pauta(self.item)
        self.assertNotIn('aviso', self.rodar('conserta'))               # consertou: fica no relatório

    def revisor_falso(self, corpo):
        arq = self.home / 'revisor.py'
        arq.write_text('import sys, json, os\npedido = sys.stdin.read()\n'
                       "open(os.environ['LOG_AGENTE'] + '.revisao', 'w').write(pedido)\n" + corpo)

    def chamadas(self):
        arq = self.home / 'agente.log'
        return arq.read_text().count('\n') if arq.exists() else 0

    def test_revisor_fora_do_ar_nao_e_reprovacao(self):
        # 24/12/2026: o exb saiu com erro (stdout vazio) e dois consertos prontos contaram como reprovados
        ok = (self.home / 'revisor.py').read_text()
        self.revisor_falso('sys.exit("cota esgotada")\n')
        f = self.rodar('conserta')['feito'][0]
        self.assertEqual(f['resultado'], 'sem_revisor', f)
        self.assertIn('cota esgotada', f['motivo'])
        e = self.estado()[self.item['id']]
        self.assertEqual((e['tentativas'], len(e['chamadas_sem_revisao'])), ([], 1))   # não é tentativa; a chamada conta na semana
        self.rodar('conserta')
        self.assertEqual(self.chamadas(), 1)                                            # só o revisor foi chamado de novo
        self.assertEqual(len(self.estado()[self.item['id']]['chamadas_sem_revisao']), 1)
        (self.home / 'revisor.py').write_text(ok)
        self.cfg['conserto']['max_por_semana'] = 1                                      # sem vaga na semana: revisar não gasta vaga
        f = self.rodar('nada')['feito'][0]
        self.assertEqual((f['resultado'], f['so_revisao'], self.chamadas()), ('consertado', True, 1), f)
        self.assertIn('a + b', (self.proj / 'app.py').read_text())
        self.assertNotIn('aguarda_revisor', self.estado()[self.item['id']])

    def test_respostas_quebradas_do_revisor_nao_reprovam(self):
        self.cfg['conserto']['revisao'] = 'bloqueia'
        fora, invalida = 'indisponivel', 'invalida'
        for corpo, v in (('print("")\n', fora), ('print("não sei")\n', invalida), ('print(json.dumps({"motivo": "x"}))\n', invalida),
                         ('print(json.dumps({"status": "erro", "texto": ""}))\n', fora), ('print(json.dumps({"status": "ok", "texto": ""}))\n', fora),
                         ('print(json.dumps({"texto": "{}", "rota": "x"}))\n', invalida), ('print(json.dumps({"aprova": True, "ressalvas": 3}))\n', invalida)):
            with self.subTest(corpo):
                self.revisor_falso(corpo)
                self.assertEqual(conserto._revisar(self.cfg['conserto'], 'd', 'p')[0], v)

    def test_sem_veredito_nao_prende_a_fila(self):
        # revisor que nunca julga UM item: os outros andam, avisa uma vez na 3ª rodada e na 7ª o item sobe
        self.cfg['conserto']['avisar'] = 'precisa'
        outro = self.home / 'projetos' / 'padaria'
        subprocess.run(['cp', '-r', str(self.proj), str(outro)], check=True)
        b = {**self.item, 'id': 'outro00001', 'titulo': 'padaria: conta do troco não fecha', 'projetos': ['padaria'], 'evidencia': ['troco a menos']}
        self.pauta(self.item, b)
        self.revisor_falso('print("não sei" if "soma errada no caixa" in pedido else json.dumps({"aprova": True, "motivo": "ok"}))\n')
        r = [self.rodar('conserta') for _ in range(8)]
        self.assertEqual([f['resultado'] for f in r[0]['feito']], ['sem_revisor', 'consertado'], r[0])
        self.assertEqual([n for n, x in enumerate(r, 1) if 'aviso' in x], [3, 7])
        self.assertEqual(r[7]['feito'], [])
        e = self.estado()[self.item['id']]
        self.assertIn('-revisar.patch', e['subiu']['motivo'])
        self.assertEqual(self.chamadas(), 2)                 # uma chamada do agente por item, em 8 rodadas

    def test_conserto_guardado_que_nao_encaixa_mais(self):
        self.revisor_falso('sys.exit(2)\n')
        self.rodar('conserta')
        (self.proj / 'app.py').write_text('def soma(a, b):\n    return a * b * 1\n')
        git(self.proj, 'commit', '-qam', 'mudou')
        self.cfg['conserto']['max_por_semana'] = 1            # sem vaga: não chama o agente
        self.assertEqual((self.rodar('conserta')['feito'][0]['resultado'], self.chamadas()), ('pulado', 1))
        self.cfg['conserto']['max_por_semana'] = 12           # com vaga: refaz, com o antigo de referência
        self.rodar('conserta')
        self.assertEqual(self.chamadas(), 2)
        self.assertIn('ninguém chegou a revisar', (self.home / 'agente.log.pedido').read_text())

    def test_guardado_encaixa_com_o_topo_do_registro_mudado(self):
        reg = self.proj / 'FALHAS.md'
        reg.write_text('| 1 | velha |\n')
        git(self.proj, 'add', 'FALHAS.md')
        git(self.proj, 'commit', '-q', '-m', 'registro')
        ag = self.home / 'agente.py'
        ag.write_text(ag.read_text() + "\nt = open('FALHAS.md').read()\nopen('FALHAS.md', 'w').write('| 2 | nova |\\n' + t)\n")
        ok = (self.home / 'revisor.py').read_text()
        self.revisor_falso('sys.exit(2)\n')
        self.rodar('conserta')
        reg.write_text('| 9 | de outra sessão |\n' + reg.read_text())
        git(self.proj, 'commit', '-qam', 'outra sessão')
        (self.home / 'revisor.py').write_text(ok)
        f = self.rodar('conserta')['feito'][0]
        self.assertEqual((f['resultado'], self.chamadas()), ('consertado', 1), f)
        self.assertEqual(reg.read_text(), '| 2 | nova |\n| 9 | de outra sessão |\n| 1 | velha |\n')

    def test_guardado_que_corrige_linha_do_registro_nao_vira_duas_versoes(self):
        reg = self.proj / 'FALHAS.md'
        reg.write_text('| 1 | velha |\n')
        git(self.proj, 'add', 'FALHAS.md')
        git(self.proj, 'commit', '-q', '-m', 'registro')
        ag = self.home / 'agente.py'
        ag.write_text(ag.read_text() + "\nopen('FALHAS.md', 'w').write('| 1 | corrigida |\\n')\n")
        self.revisor_falso('sys.exit(2)\n')
        self.rodar('conserta')
        reg.write_text('| 9 | de outra sessão |\n| 1 | velha |\n')
        git(self.proj, 'commit', '-qam', 'outra sessão')
        self.cfg['conserto']['max_por_semana'] = 1            # sem vaga para o agente: fica para outra rodada, nada entra
        f = self.rodar('conserta')['feito'][0]
        self.assertEqual((f['resultado'], self.chamadas()), ('pulado', 1), f)
        self.assertEqual(reg.read_text(), '| 9 | de outra sessão |\n| 1 | velha |\n')

    def test_erro_do_zelador_com_conserto_guardado(self):
        self.revisor_falso('sys.exit(2)\n')
        self.rodar('conserta')
        with mock.patch('zelador.conserto._conferir_diff', side_effect=RuntimeError('pane')):
            self.rodar('conserta')
        e = self.estado()[self.item['id']]
        self.assertNotIn('aguarda_revisor', e)
        self.assertTrue(conserto._com_patch(e))                # a mudança não se perde: o agente parte dela

    def test_erro_na_limpeza_nao_perde_o_conserto_guardado(self):
        self.revisor_falso('sys.exit(2)\n')
        certo = conserto._git

        def limpeza_quebra(pasta, *a):
            if a[:2] == ('worktree', 'remove'):
                raise OSError('disco')
            return certo(pasta, *a)
        for _ in range(2):                                     # na primeira vez e na volta ao revisor
            with mock.patch('zelador.conserto._git', side_effect=limpeza_quebra):
                self.rodar('conserta')
            e = self.estado()[self.item['id']]
            self.assertTrue(Path(e['aguarda_revisor']['patch']).is_file())
        self.assertEqual(self.chamadas(), 1)

    def test_guardado_que_passa_a_falhar_volta_ao_agente(self):
        self.revisor_falso('sys.exit(2)\n')
        self.rodar('conserta')
        t = self.proj / 'tests' / 'test_app.py'
        t.write_text(t.read_text() + '\n    def test_novo(self):\n        self.assertNotEqual(soma(2, 3), 5)\n')
        git(self.proj, 'commit', '-qam', 'teste novo')
        self.assertIn('testes falharam', self.rodar('conserta')['feito'][0]['motivo'])
        self.assertNotIn('aguarda_revisor', self.estado()[self.item['id']])
        self.assertEqual(self.chamadas(), 1)
        self.rodar('conserta')
        self.assertEqual(self.chamadas(), 2)

    def test_falha_ao_registrar_nao_perde_o_conserto(self):
        (self.proj / 'FALHAS.md').write_text('| 1 | velha |\n')
        git(self.proj, 'add', 'FALHAS.md')
        git(self.proj, 'commit', '-q', '-m', 'registro')
        (self.proj / 'FALHAS.md').unlink()                    # a pessoa apagou sem commit
        ag = self.home / 'agente.py'
        ag.write_text(ag.read_text() + "\nt = open('FALHAS.md').read()\nopen('FALHAS.md', 'w').write('| 2 | nova |\\n' + t)\n")
        f = self.rodar('conserta')['feito'][0]
        self.assertEqual((f['resultado'], f['registro']), ('consertado', ['| 2 | nova |']), f)
        self.assertTrue(self.estado()[self.item['id']]['consertado'])
        self.assertFalse((self.proj / 'FALHAS.md').exists())

    def test_erro_do_zelador_num_item_guarda_o_estado(self):
        with mock.patch('zelador.conserto._conferir_diff', side_effect=RuntimeError('pane')):
            self.assertIn('RuntimeError: pane', self.rodar('conserta')['feito'][0]['motivo'])
            self.assertEqual(self.estado()[self.item['id']]['tentativas'][0]['resultado'], 'falhou')
            self.rodar('conserta')
        self.assertIn('pane', self.estado()[self.item['id']]['subiu']['motivo'])

    def test_ramo_com_trabalho_guardado_nao_e_sobrescrito(self):
        ramo = f"zelador/{self.item['id']}-1"
        git(self.proj, 'checkout', '-q', '-b', ramo)
        git(self.proj, 'commit', '-q', '--allow-empty', '-m', 'guardado')
        ponta = git(self.proj, 'rev-parse', ramo)
        git(self.proj, 'checkout', '-q', 'main')
        self.assertEqual(self.rodar('conserta')['feito'][0]['resultado'], 'consertado')
        self.assertEqual(git(self.proj, 'rev-parse', ramo), ponta)

    def test_registro_de_falhas_nao_trava_o_conserto(self):
        # quase todo projeto tem FALHAS.md com linha solta de outra sessão: barrava o avanço do conserto aprovado
        reg = self.proj / 'FALHAS.md'
        reg.write_text('# Falhas\n\n| data | o que |\n|---|---|\n| 1 | velha |\n')
        git(self.proj, 'add', 'FALHAS.md')
        git(self.proj, 'commit', '-q', '-m', 'registro')
        ag = self.home / 'agente.py'
        ag.write_text(ag.read_text() + "\nt = open('FALHAS.md').read().replace('|---|---|\\n', '|---|---|\\n| 2 | do agente |\\n')\n"
                      "open('FALHAS.md', 'w').write(t)\n")
        reg.write_text(reg.read_text().replace('|---|---|\n', '|---|---|\n| 3 | solta |\n'))
        f = self.rodar('conserta')['feito'][0]
        self.assertEqual(f['resultado'], 'consertado', f)
        self.assertEqual(reg.read_text(), '# Falhas\n\n| data | o que |\n|---|---|\n| 2 | do agente |\n| 3 | solta |\n| 1 | velha |\n')
        self.assertEqual(git(self.proj, 'show', '--name-only', '--format=').split(), ['app.py'])
        self.assertIn('FALHAS.md', git(self.proj, 'status', '--porcelain'))              # a linha solta segue aberta, não foi commitada

    def test_registro_limpo_ganha_commit_proprio(self):
        (self.proj / 'FALHAS.md').write_text('| 1 | velha |\n')
        git(self.proj, 'add', 'FALHAS.md')
        git(self.proj, 'commit', '-q', '-m', 'registro')
        ag = self.home / 'agente.py'
        ag.write_text(ag.read_text() + "\nt = open('FALHAS.md').read()\nopen('FALHAS.md', 'w').write('| 2 | nova |\\n' + t)\n")
        self.assertEqual(self.rodar('conserta')['feito'][0]['resultado'], 'consertado')
        self.assertEqual((self.proj / 'FALHAS.md').read_text(), '| 2 | nova |\n| 1 | velha |\n')
        self.assertEqual(git(self.proj, 'show', '--name-only', '--format=').split(), ['FALHAS.md'])

    def test_registro_segue_o_costume_do_arquivo(self):
        for antes, depois in (('| 1 | a |\n| data | x |\n|---|---|\n', '| 2 | b |\n| 1 | a |\n| data | x |\n|---|---|\n'),
                              ('| data | x |\n|---|---|\n| 1 | a |\n', '| data | x |\n|---|---|\n| 2 | b |\n| 1 | a |\n')):
            with self.subTest(antes):
                (self.proj / 'FALHAS.md').write_text(antes)
                conserto._registrar(self.proj, ['| 2 | b |'])
                self.assertEqual((self.proj / 'FALHAS.md').read_text(), depois)

    def test_arquivo_criado_pelos_testes_nao_entra_no_conserto(self):
        t = self.proj / 'tests' / 'test_app.py'
        t.write_text(t.read_text() + '\n    def test_dois(self):\n        open("registro-gerado.jsonl", "a").write("x\\n")\n')
        git(self.proj, 'commit', '-qam', 'teste que deixa rastro')
        ag = self.home / 'agente.py'
        ag.write_text(ag.read_text() + "\nopen('registro-gerado.jsonl', 'a').write('do agente\\n')\n")   # o agente rodou os testes
        self.assertEqual(self.rodar('conserta', revisor='nao')['feito'][0]['resultado'], 'falhou')
        self.assertNotIn('registro-gerado', Path(self.estado()[self.item['id']]['tentativas'][0]['patch']).read_text())
        f = self.rodar('completa')['feito'][0]
        self.assertEqual((f['resultado'], f['resumo']), ('consertado', 'completei'), f)   # a sobra não impede retomar a mudança
        self.assertEqual(git(self.proj, 'show', '--name-only', '--format=').split(), ['app.py'])

    def test_sobra_dos_testes_recriada_pelo_agente_nao_ajuda_os_testes(self):
        t = self.proj / 'tests' / 'test_app.py'                # os testes criam ajuda.py vazio; o do agente faria o teste passar
        t.write_text('import os, unittest\nif not os.path.exists("ajuda.py"):\n    open("ajuda.py", "w").close()\n'
                     'class A(unittest.TestCase):\n    def test_ok(self):\n        pass\n\n'
                     '    def test_ajuda(self):\n        self.assertIn("certo", open("ajuda.py").read() + open("app.py").read())\n')
        (self.proj / 'app.py').write_text((self.proj / 'app.py').read_text() + '# certo\n')
        git(self.proj, 'commit', '-qam', 'teste que cria ajuda.py')
        ag = self.home / 'agente.py'
        ag.write_text(ag.read_text() + "\nopen('app.py', 'w').write('def soma(a, b):\\n    return a + b\\n')\n"
                      "open('ajuda.py', 'w').write('certo')\n")
        f = self.rodar('conserta')['feito'][0]
        self.assertEqual(f['resultado'], 'falhou', f)
        self.assertIn('testes falharam', f['motivo'])
        ag.write_text(ag.read_text().replace("open('ajuda.py', 'w').write('certo')", "os.path.isfile('ajuda.py') and os.remove('ajuda.py'); "
                      "os.makedirs('ajuda.py', exist_ok=True); open('ajuda.py/x', 'w').write('certo')"))
        f = self.rodar('conserta')['feito'][0]                 # pasta com o nome da sobra: mesma regra, sem erro do zelador
        self.assertIn('testes falharam', f['motivo'])

    def test_sobra_de_rodada_morta_no_meio_nao_vira_falha(self):
        git(self.proj, 'worktree', 'add', '-q', '-b', f"zelador/{self.item['id']}-1", str(self.home / 'morta'))
        subprocess.run(['rm', '-r', str(self.home / 'morta')], check=True)      # a máquina reiniciou no meio
        self.assertEqual(self.rodar('conserta')['feito'][0]['resultado'], 'consertado')

    def test_mudanca_grande_demais_fica_guardada(self):
        self.cfg['conserto']['max_linhas'] = 1
        self.assertIn('grande demais', self.rodar('conserta')['feito'][0]['motivo'])
        self.assertTrue(Path(self.estado()[self.item['id']]['tentativas'][0]['patch']).is_file())

    def test_revisor_sabe_que_teste_novo_fora_do_commit_e_regra(self):
        # 26/12/2026: o revisor reprovou um conserto bom porque o teste novo, que a regra tira do commit, "não ficava no projeto"
        ag = self.home / 'agente.py'
        ag.write_text(ag.read_text() + "\nopen('tests/test_novo.py', 'w').write('import unittest\\nclass N(unittest.TestCase):\\n    def test_n(self):\\n        pass\\n')\n")
        for modo in ('estrita', 'bloqueia'):
            with self.subTest(modo):
                (config.dados(self.cfg) / 'consertos.json').unlink(missing_ok=True)
                self.cfg['conserto']['revisao'] = modo
                self.revisor_falso('print(json.dumps({"aprova": False, "motivo": "x"}))\n')
                self.rodar('conserta')
                pedido = (self.home / 'agente.log.revisao').read_text()
                self.assertIn('NÃO ENTRAM no commit, por regra do sistema (testes novos, só para conferir): tests/test_novo.py', pedido)
                self.assertRegex(pedido, r'fica de\s+fora por regra do sistema')

    def test_revisao_que_so_bloqueia_defeito(self):
        self.cfg['conserto']['revisao'] = 'bloqueia'
        self.revisor_falso('print(json.dumps({"aprova": False, "bloqueia": ["soma(1,1) dá 1"], "motivo": "m"}))\n')
        self.assertIn('soma(1,1) dá 1', self.rodar('conserta')['feito'][0]['motivo'])
        self.revisor_falso('print(json.dumps({"status": "ok", "rota": {"motor": "claude", "modelo": "x"}, "texto": json.dumps('
                           '{"aprova": True, "bloqueia": [], "ressalvas": ["falta nos irmãos"], "motivo": "resolve"})}))\n')
        f = self.rodar('conserta')['feito'][0]
        self.assertEqual((f['resultado'], f['ressalvas'], f['revisor_motor']), ('consertado', ['falta nos irmãos'], 'claude x'), f)
        self.assertIn('soma(1,1) dá 1', (self.home / 'agente.log.revisao').read_text())    # viu a objeção da rodada anterior
        self.assertIn('(claude x)', git(self.proj, 'log', '-1', '--format=%b'))
        self.revisor_falso('print(json.dumps({"aprova": True, "bloqueia": ["quebra o caixa"]}))\n')   # contraditório: não passa
        self.assertEqual(conserto._revisar(self.cfg['conserto'], 'd', 'p')[0], 'reprova')

    def test_sem_revisor_nao_aplica(self):
        self.cfg['conserto']['revisor'] = []
        r = self.rodar('conserta')
        self.assertIn('sem revisor', r['feito'][0]['motivo'])

    def test_precisa_do_dono_sobe_na_hora(self):
        r = self.rodar('dono')
        self.assertEqual(r['feito'][0]['resultado'], 'precisa_do_dono')
        self.assertIn('API X', self.estado()[self.item['id']]['subiu']['motivo'])

    def test_fez_a_parte_dele_e_deixou_pergunta(self):
        r = self.rodar('meio')
        self.assertEqual(r['feito'][0]['resultado'], 'consertado')
        self.assertIn('a + b', (self.proj / 'app.py').read_text())
        itens = [dict(self.item)]
        conserto.ajustar_triagem(self.cfg, itens)
        self.assertEqual(itens[0]['faixa'], 'voce')
        self.assertIn('catálogo do outro projeto', itens[0]['motivo_faixa'])

    def test_sem_cota_adia_sem_contar(self):
        r = self.rodar('cota')
        self.assertEqual(r['feito'][0]['resultado'], 'adiado')
        self.assertEqual(self.estado()[self.item['id']]['tentativas'], [])

    def test_teste_ja_quebrado_vale_nao_piorar(self):
        (self.proj / 'tests' / 'test_velho.py').write_text(
            'import unittest\nclass V(unittest.TestCase):\n    def test_velho(self):\n        self.fail("antigo")\n')
        git(self.proj, 'add', '-A')
        git(self.proj, 'commit', '-qm', 'teste velho quebrado')
        r = self.rodar('conserta')
        self.assertEqual(r['feito'][0]['resultado'], 'consertado', r)
        self.assertTrue(any('test_velho' in x for x in r['feito'][0]['ja_falhavam']))
        # quebrar outro teste continua reprovando
        self.item['id'] = 'outro'
        (config.dados(self.cfg, 'pautas') / f'{HOJE:%F}.json').write_text(
            json.dumps({'semana': f'{HOJE:%F}', 'itens': [self.item]}))
        r2 = self.rodar('quebra')
        self.assertIn('testes falharam', r2['feito'][0]['motivo'])

    def test_testes_que_nem_rodam_nao_mexe(self):
        (self.proj / 'tests' / 'test_app.py').write_text('import sys\nsys.exit(3)\n')
        git(self.proj, 'commit', '-qam', 'testes travados')
        r = self.rodar('conserta')
        self.assertEqual(r['feito'][0]['resultado'], 'pulado')
        self.assertFalse((self.home / 'agente.log').exists())

    def test_tetos_desligado_e_simular(self):
        self.cfg['conserto']['ligado'] = False
        self.assertIn('desligado', conserto.rodar(self.cfg, hoje=HOJE)['motivo'])
        s = conserto.rodar(self.cfg, simular=True, hoje=HOJE)
        self.assertEqual(s['candidatos'], 1)
        self.cfg['conserto'].update(ligado=True, max_por_semana=0)
        self.assertEqual(self.rodar('conserta')['feito'], [])
        self.cfg['conserto'].update(max_por_semana=12, ignorar=['loja'])
        self.assertEqual(self.rodar('conserta')['feito'], [])


if __name__ == '__main__':
    unittest.main()
