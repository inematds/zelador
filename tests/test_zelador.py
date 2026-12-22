import collections
import datetime as dt
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from zelador import config, controle, iniciar, noite, painel, pauta


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / 'home'
        self.proj = self.home / 'projetos'
        self.proj.mkdir(parents=True)
        self.env = mock.patch.dict(os.environ, {'HOME': str(self.home),
                                                'ZELADOR_CONFIG': str(self.home / '.config/zelador/zelador.toml')})
        self.env.start()
        self.cfg = config.carregar()
        self.cfg['geral']['raizes'] = [str(self.proj)]
        self.cfg['geral']['dados'] = str(self.home / 'dados')

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def estados(self, achados):
        return {(a['peca'], a['estado']) for a in achados}


class PastaVazia(Base):
    def test_propoe_criar_e_so_escreve_com_aplicar(self):
        achados = iniciar.diagnosticar(self.cfg)
        for tipo in ('falhas', 'licoes', 'limites', 'pendencias'):
            self.assertIn((tipo, 'criar'), self.estados(achados))
        self.assertEqual(list(self.proj.iterdir()), [], 'diagnóstico não pode escrever nada')
        iniciar.aplicar(self.cfg, achados)
        self.assertTrue((self.proj / 'FALHAS.md').is_file())
        self.assertTrue((self.proj / 'LIMITES.md').is_file())
        self.assertTrue(Path(self.cfg['_arquivo']).is_file())
        config.carregar()  # o TOML gravado precisa ser válido

    def test_nunca_sobrescreve(self):
        achados = iniciar.diagnosticar(self.cfg)
        (self.proj / 'FALHAS.md').write_text('meu conteúdo')
        iniciar.aplicar(self.cfg, achados)
        self.assertEqual((self.proj / 'FALHAS.md').read_text(), 'meu conteúdo')


class NomesDiferentes(Base):
    def setUp(self):
        super().setUp()
        (self.proj / 'loja/.git').mkdir(parents=True)
        (self.proj / 'loja/ERRORS.md').write_text(
            '| 2026-11-10 | deploy caiu: falta variavel PORT no servidor | conferir env | infra |\n'
            '| 2026-11-14 | deploy caiu de novo: falta variavel PORT no servidor | conferir env antes | infra |\n')
        (self.proj / 'loja/TODO.md').write_text('- [ ] **01/10/2026 — trocar o banco** detalhe\n')

    def test_propoe_mapear_sem_criar_gemeo(self):
        achados = iniciar.diagnosticar(self.cfg)
        self.assertIn(('falhas', 'proposta'), self.estados(achados))
        self.assertNotIn(('falhas', 'criar'), self.estados(achados))
        self.assertNotIn(('pendencias', 'criar'), self.estados(achados))
        iniciar.aplicar(self.cfg, achados)
        self.assertFalse((self.proj / 'FALHAS.md').exists())
        cfg = config.carregar()
        self.assertIn('ERRORS.md', cfg['arquivos']['falhas'])
        self.assertIn('TODO.md', cfg['arquivos']['pendencias'])

    def test_pauta_acha_repeticao_e_pendencia_parada(self):
        self.cfg['arquivos']['falhas'].append('ERRORS.md')
        self.cfg['arquivos']['pendencias'].append('TODO.md')
        res = pauta.gerar(self.cfg, sem_ia=True, hoje=dt.date(2026, 11, 17))
        itens = json.loads(Path(res['pauta']).read_text())['itens']
        fontes = {i['fonte'] for i in itens}
        self.assertEqual(fontes, {'falhas que voltam', 'pendências paradas'})
        self.assertTrue(all(i['proposta_simples'] for i in itens))

    def test_id_estavel_quando_o_erro_volta(self):
        self.cfg['arquivos']['falhas'].append('ERRORS.md')
        antes = pauta.de_recorrencia(self.cfg)[0]['id']
        f = self.proj / 'loja/ERRORS.md'
        f.write_text('| 2026-11-16 | deploy caiu outra vez: falta variavel PORT no servidor | conferir env | infra |\n'
                     + f.read_text())
        self.assertEqual(pauta.de_recorrencia(self.cfg)[0]['id'], antes)


class NoiteSemFontes(Base):
    def test_nao_diz_limpa_sobre_o_que_nao_olhou(self):
        msgs = []
        with mock.patch('zelador.noite.shutil.which', return_value=None), \
                mock.patch('zelador.avisar.avisar', side_effect=lambda c, m: msgs.append(m) or 'ok'):
            r = noite.rodar(self.cfg)
        self.assertEqual(sorted(r['nao_verificado']), ['cron', 'journal'])
        self.assertNotIn('limpa', msgs[0])
        self.assertIn('Não consegui verificar', msgs[0])


class NoiteCronSemLog(Base):
    def test_tarefa_sem_log_aparece_como_nao_verificada(self):
        msgs = []

        def falso(cmd, timeout=120):
            return '0 3 * * * /bin/backup\n' if cmd[0] == 'crontab' else ''
        with mock.patch('zelador.noite.sh', side_effect=falso), \
                mock.patch('zelador.noite.journal', return_value=({}, {}, {}, [], True, {})) as j, \
                mock.patch('zelador.avisar.avisar', side_effect=lambda c, m: msgs.append(m) or 'ok'):
            import collections
            j.return_value = (collections.Counter(), collections.Counter(), {}, [], True, {})
            r = noite.rodar(self.cfg)
        self.assertIn('cron', r['nao_verificado'])
        self.assertNotIn('limpa', msgs[0])


class NoiteLogs(Base):
    def test_erro_em_portugues_no_log_com_variavel_e_aviso_mostra(self):
        log = self.home / 'backup.log'
        log.write_text('Erro: falha ao copiar\n')
        msgs = []

        def falso(cmd, timeout=120):
            return '0 3 * * * /bin/backup >> $HOME/backup.log 2>&1\n' if cmd[0] == 'crontab' else ''
        vazio = (collections.Counter(), collections.Counter(), {}, [], True, {})
        with mock.patch('zelador.noite.sh', side_effect=falso), mock.patch('zelador.noite.journal', return_value=vazio), \
                mock.patch('zelador.noite.oom_kernel', return_value=[]), \
                mock.patch('zelador.noite.shutil.which', return_value='/bin/x'), \
                mock.patch('zelador.avisar.avisar', side_effect=lambda c, m: msgs.append(m) or 'ok'):
            noite.rodar(self.cfg)
        self.assertIn('backup.log', msgs[0])
        self.assertNotIn('Não consegui verificar', msgs[0])


class SemTrechos(Base):
    def test_trechos_desligados_nao_saem_no_aviso(self):
        self.cfg['noite']['trechos'] = False
        log = self.home / 'a.log'
        log.write_text('Erro: paciente Maria sem cadastro\n')
        msgs = []

        def falso(cmd, timeout=120):
            return f'0 3 * * * /bin/x >> {log} 2>&1\n' if cmd[0] == 'crontab' else ''
        vazio = (collections.Counter(), collections.Counter(), {}, [], True, {})
        with mock.patch('zelador.noite.sh', side_effect=falso), mock.patch('zelador.noite.journal', return_value=vazio), \
                mock.patch('zelador.noite.shutil.which', return_value='/bin/x'), \
                mock.patch('zelador.avisar.avisar', side_effect=lambda c, m: msgs.append(m) or 'ok'):
            r = noite.rodar(self.cfg)
        self.assertIn('a.log', msgs[0])
        self.assertNotIn('Maria', msgs[0])
        self.assertNotIn('Maria', Path(r['relatorio']).read_text())


class RotinaParada(Base):
    def falso(self, timers):
        def sh(cmd, timeout=120):
            if '--output=json' in cmd:
                return json.dumps(timers)
            if 'list-unit-files' in cmd:
                return 'backup.timer enabled enabled\n'
            return ''
        return sh

    def test_avisa_na_primeira_execucao_perdida_e_respeita_fim_de_semana(self):
        dia, agora = 86400, 10_000_000
        diaria = [agora - n * dia for n in (6, 5, 4, 3, 2, 1)]
        timer = [{'unit': 'backup.timer', 'activates': 'backup.service', 'last': diaria[-1] * 1_000_000}]
        with mock.patch('zelador.noite.sh', side_effect=self.falso(timer)):
            ok = noite.rotinas_paradas({}, diaria[-1] + dia + 600, {'backup.service': diaria})
            ruim = noite.rotinas_paradas({}, diaria[-1] + dia + 7200, {'backup.service': diaria})
            util = [agora - n * dia for n in (8, 7, 4, 3, 2, 1)]  # com folga de 3 dias no meio
            fds = noite.rotinas_paradas({}, diaria[-1] + 2 * dia, {'backup.service': util})
        self.assertEqual(ok, [])
        self.assertEqual(ruim[0][0], 'backup')
        self.assertEqual(fds, [])

    def calendario(self, ultimo, agora, estado='inactive', folga='0', proximo='2026-12-21 08:00:00', ritmo=None):
        """Timer de dia útil (sexta 17:50 → segunda 08:00), com as respostas que o systemd dá."""
        def sh(cmd, timeout=120):
            if '--output=json' in cmd:
                return json.dumps([{'unit': 'oferta.timer', 'activates': 'oferta.service', 'last': int(ultimo * 1e6)}])
            if 'list-unit-files' in cmd:
                return 'oferta.timer enabled enabled\n'
            if cmd[0] == 'systemd-analyze':
                return f'  Next elapse: Mon {proximo} -03\n     (in UTC): Mon 2026-12-21 11:00:00 UTC\n'
            if any('ActiveState' in x for x in cmd):
                return f'Id=oferta.service\nActiveState={estado}\n'
            if 'show' in cmd:
                return ('Id=oferta.timer\nRandomizedDelayUSec=' + folga + '\nTimersCalendar={ OnCalendar=Mon..Fri *-*-* '
                        '08..17:00/10:00 ; next_elapse=Mon 2026-12-21 08:00:00 -03 }\n')
            return ''
        ritmo = ritmo or [ultimo - n * 3600 for n in (4, 3, 2, 1, 0)]  # o ritmo diria "a cada 1 hora"
        with mock.patch('zelador.noite.sh', side_effect=sh):
            return noite.rotinas_paradas({}, agora, {'oferta.service': ritmo})

    def test_com_calendario_vale_o_horario_marcado(self):
        h = lambda s: dt.datetime.strptime(s, '%Y-%m-%d %H:%M').timestamp()
        sexta = h('2026-12-18 17:50')
        self.assertEqual(self.calendario(sexta, h('2026-12-20 04:20')), [])             # domingo: não é dia dela
        self.assertEqual(self.calendario(sexta, h('2026-12-21 08:30')), [])             # atrasou menos de uma hora
        parou = self.calendario(sexta, h('2026-12-21 12:00'))
        self.assertEqual((parou[0][0], round(parou[0][3] / 3600), parou[0][4]), ('oferta', 4, False))
        self.assertEqual(self.calendario(sexta, h('2026-12-21 12:00'), folga='4h'), [])  # dentro do sorteio de atraso

    def test_rodando_agora_nao_e_parada_mas_presa_ha_dias_e(self):
        h = lambda s: dt.datetime.strptime(s, '%Y-%m-%d %H:%M').timestamp()
        ini = h('2026-12-21 08:00')
        prox = '2026-12-21 08:30:00'
        self.assertEqual(self.calendario(ini, h('2026-12-21 12:00'), 'activating', proximo=prox), [])
        presa = self.calendario(ini, h('2026-12-23 12:00'), 'activating', proximo=prox)
        self.assertTrue(presa[0][4])

    def test_semanal_que_nao_termina_e_presa_antes_do_proximo_horario(self):
        h = lambda s: dt.datetime.strptime(s, '%Y-%m-%d %H:%M').timestamp()
        ini = h('2026-12-21 08:00')
        semana = '2026-12-28 08:00:00'
        self.assertTrue(self.calendario(ini, h('2026-12-22 11:00'), 'activating', proximo=semana)[0][4])
        self.assertTrue(self.calendario(ini, h('2026-12-22 11:00'), 'active', proximo=semana)[0][4])       # costuma terminar
        self.assertTrue(self.calendario(ini, h('2026-12-22 11:00'), 'active', proximo=semana, ritmo=[ini - 604800, ini]))
        self.assertEqual(self.calendario(ini, h('2026-12-22 11:00'), 'active', proximo=semana, ritmo=[ini]), [])  # fica no ar
        self.assertEqual(self.calendario(ini, h('2026-12-22 11:00'), 'active\nSubState=exited', proximo=semana), [])

    def test_sem_calendario_mas_ainda_rodando_nao_e_parada(self):
        agora = time.time()
        def sh(cmd, timeout=120):
            if '--output=json' in cmd:
                return json.dumps([{'unit': 'a.timer', 'activates': 'a.service', 'last': int((agora - 11000) * 1e6)}])
            if 'list-unit-files' in cmd:
                return 'a.timer enabled enabled\n'
            return 'Id=a.service\nActiveState=activating\n' if any('ActiveState' in x for x in cmd) else ''
        ritmo = {'a.service': [agora - 11000 - n * 3600 for n in (4, 3, 2, 1, 0)]}
        with mock.patch('zelador.noite.sh', side_effect=sh):
            self.assertEqual(noite.rotinas_paradas({}, agora, ritmo), [])

    def test_duracao_do_systemd(self):
        self.assertEqual([noite._segundos(x) for x in ('4min', '1h 30min', '0', '', '500ms')], [240, 5400, 0, 0, 0.5])

    def test_rotina_que_termina_bem_mas_escreveu_erro_aparece(self):
        msgs = []
        vazio = (collections.Counter(), collections.Counter(), {}, [], True, {'backup.service': (2, 'ERRO ao copiar')})

        def sh(cmd, timeout=120):
            return 'x y backup.timer backup.service\n' if 'list-timers' in cmd and '--output=json' not in cmd else ''
        with mock.patch('zelador.noite.sh', side_effect=sh), mock.patch('zelador.noite.journal', return_value=vazio), \
                mock.patch('zelador.noite.oom_kernel', return_value=[]), \
                mock.patch('zelador.avisar.avisar', side_effect=lambda c, m: msgs.append(m) or 'ok'):
            noite.rodar(self.cfg)
        self.assertIn('a rotina backup terminou, mas escreveu 2 linha(s) com erro', msgs[0])


class SoRelevante(Base):
    FALHA, DISCO = 'a rotina backup falhou 1×', 'disco / em 93%'

    def test_o_critico_na_hora_e_o_resto_so_se_persistir(self):
        r = noite.relevantes
        self.assertEqual(r([self.FALHA, self.DISCO], [], {}), [self.DISCO])                       # falha de uma noite só: não
        avisados = {noite._chave(self.DISCO): 'x'}
        self.assertEqual(r([self.FALHA, 'disco / em 95%'], [self.FALHA], avisados), [self.FALHA])  # persistiu; disco já avisado
        self.assertEqual(r(['a rotina backup falhou 3×'], [self.FALHA], {noite._chave(self.FALHA): 'x'}), [])

    def test_numero_do_nome_diferencia_o_problema(self):
        self.assertNotEqual(noite._chave('a rotina backup1 falhou 2×'), noite._chave('a rotina backup2 falhou 2×'))
        self.assertNotEqual(noite._chave('a rotina grade@top-5 falhou'), noite._chave('a rotina grade@top-10 falhou'))
        self.assertEqual(noite._chave('a rotina x falhou 2×, há 3 dia(s)'), noite._chave('a rotina x falhou 13×, há 4 dia(s)'))

    def test_ontem_e_so_ontem(self):
        pasta = config.dados(self.cfg, 'noite')
        (pasta / '2026-12-20.json').write_text(json.dumps({'grave': [self.FALHA]}))
        self.assertEqual(noite._noite_anterior(pasta, '2026-12-21'), [self.FALHA])
        self.assertEqual(noite._noite_anterior(pasta, '2026-12-22'), [])

    def ronda(self, grave, saiu=True, sem_aviso=False):
        """Uma noite inteira com fontes falsas; devolve o que foi mandado."""
        self.cfg['noite'].update(avisar='relevante', journal=False, cron=False)
        mandou = []
        with mock.patch('zelador.noite.rotinas', return_value=[]), mock.patch('zelador.noite.rotinas_paradas', return_value=[]), \
                mock.patch('zelador.noite.relevantes', side_effect=lambda g, a, v: [x for x in grave if noite._chave(x) not in v]), \
                mock.patch('zelador.avisar.enviar', side_effect=lambda c, m: mandou.append(m) or (saiu, 'x')):
            noite.rodar(self.cfg, sem_aviso=sem_aviso)
        return mandou

    def avisados(self):
        return json.loads((config.dados(self.cfg) / 'estado-noite.json').read_text()).get('avisados', {})

    def test_so_conta_como_avisado_o_que_saiu(self):
        muitos = [f'disco / em 9{n}% no volume dados{n}' for n in range(9)] + ['falta de memória no serviço z']
        self.ronda(muitos, sem_aviso=True)
        self.assertEqual(self.avisados(), {})
        self.assertEqual(len(self.ronda(muitos, saiu=False)), 1)
        self.assertEqual(self.avisados(), {})
        self.assertEqual(self.ronda(muitos)[0].count('•'), 8)
        self.assertEqual(len(self.avisados()), 8)


class RegistroParaIA(Base):
    def test_oculta_senha_e_respeita_desligado(self):
        log = self.home / 'r.log'
        chave = 'sk-' + 'abcdefghijklmnop'
        log.write_text(f'senha=abc123 Bearer xyz {chave} falhou\n')
        it = {'origem': {'arquivo': str(log)}}
        txt = pauta.registros_do_item(self.cfg, it)
        self.assertIn('falhou', txt)
        for segredo in ('abc123', 'xyz', chave):
            self.assertNotIn(segredo, txt)
        self.cfg['explicar']['ler_registros'] = False
        self.assertEqual(pauta.registros_do_item(self.cfg, it), '')


class PistasDoProjeto(Base):
    def test_pega_erro_do_log_recente_do_projeto(self):
        p = self.proj / 'loja/logs'
        p.mkdir(parents=True)
        (p / 'rodada.log').write_text('tudo certo\nErro: planilha nao encontrada\n')
        (self.proj / 'loja/velho.log').write_text('Erro antigo\n')
        os.utime(self.proj / 'loja/velho.log', (1, 1))
        txt = pauta.pistas_em_logs(self.proj / 'loja')
        self.assertIn('planilha nao encontrada', txt)
        self.assertNotIn('Erro antigo', txt)


class SemPastaDeProjetos(Base):
    def test_diagnostico_continua_e_nao_cria_nada(self):
        self.cfg['geral']['raizes'] = [str(self.home / 'nao-existe')]
        achados = iniciar.diagnosticar(self.cfg)
        pecas = {a['peca'] for a in achados}
        self.assertIn('journal', pecas)
        self.assertNotIn('falhas', pecas)
        iniciar.aplicar(self.cfg, achados)
        self.assertFalse((self.home / 'nao-existe').exists())


class Ocultar(unittest.TestCase):
    def test_formas_comuns_de_senha(self):
        for txt in ('postgres://admin:' + 'Segredo1@db/x', 'curl -u marcos:' + 'Segredo1 http://x',
                    'Authorization: Basic ' + 'Segredo1', '--password=' + 'Segredo1'):
            self.assertNotIn('Segredo1', controle.ocultar(txt), txt)


class ErroNoLog(unittest.TestCase):
    def test_frase_negada_nao_e_erro(self):
        for ok in ('backup concluido sem erro', 'nenhum erro encontrado', 'nenhuma falha', '0 failed', 'no errors'):
            self.assertFalse(noite.tem_erro(ok), ok)
        for ruim in ('Erro: falha ao copiar', 'ERROR disk', 'backup falhou'):
            self.assertTrue(noite.tem_erro(ruim), ruim)


class JaTemPadrao(Base):
    def test_parecido_vira_so_sugestao_quando_ja_tem_o_padrao(self):
        (self.proj / 'a').mkdir()
        (self.proj / 'a/FALHAS.md').write_text('| 2026-11-10 | x quebrou feio | y | infra |\n')
        (self.proj / 'b').mkdir()
        (self.proj / 'b/bugs.md').write_text('coisas')
        achados = iniciar.diagnosticar(self.cfg)
        sug = [a for a in achados if a['peca'] == 'falhas' and a['estado'] == 'proposta']
        self.assertTrue(sug and all(a['acao'] is None for a in sug))
        iniciar.aplicar(self.cfg, achados)
        self.assertNotIn('bugs.md', config.carregar()['arquivos']['falhas'])


class Painel(NomesDiferentes):
    def test_decidir_recusar_some_e_fechar_vai_para_pendencias(self):
        self.cfg['arquivos']['falhas'].append('ERRORS.md')
        self.cfg['arquivos']['pendencias'].append('TODO.md')
        hoje = dt.date.today()
        pauta.gerar(self.cfg, sem_ia=True, hoje=hoje)
        itens = painel.pauta_atual(self.cfg)['itens']
        falha = next(i for i in itens if i['fonte'] == 'falhas que voltam')
        pend = next(i for i in itens if i['fonte'] == 'pendências paradas')
        self.assertIsNone(painel.decidir(self.cfg, {'id': 'nao-existe', 'decisao': 'aprovar'}))
        self.assertIsNone(painel.decidir(self.cfg, {'id': falha['id'], 'decisao': 'apagar-tudo'}))
        painel.decidir(self.cfg, {'id': falha['id'], 'decisao': 'aprovar', 'nota': 'fazer o teste'})
        painel.decidir(self.cfg, {'id': pend['id'], 'decisao': 'recusar', 'nota': ''})
        r = painel.fechar(self.cfg)
        self.assertEqual(r['enviados'], 1)
        txt = (self.proj / 'loja/TODO.md').read_text()
        self.assertIn('Fazer [falhas que voltam]', txt)
        self.assertIn('fazer o teste', txt)
        self.assertEqual(painel.fechar(self.cfg)['enviados'], 0, 'fechar de novo não duplica')
        pauta.gerar(self.cfg, sem_ia=True, hoje=hoje)
        ids = {i['id'] for i in painel.pauta_atual(self.cfg)['itens']}
        self.assertNotIn(pend['id'], ids, 'recusado some da pauta')


class Explicar(NomesDiferentes):
    def test_comando_externo_e_cache(self):
        self.cfg['arquivos']['falhas'].append('ERRORS.md')
        script = self.home / 'explica.py'
        script.write_text('import sys,json\nitens=json.loads(sys.stdin.read().split("Itens:\\n",1)[1])\n'
                          'print(json.dumps({"status":"ok","texto":json.dumps({i["id"]:{"aconteceu":"a","importa":"b",'
                          '"muda":"c","causa":"d","conserto":"e"} for i in itens}),"rota":{"modelo":"falso"}}))\n')
        self.cfg['explicar']['comando'] = ['python3', str(script)]
        res = pauta.gerar(self.cfg, hoje=dt.date(2026, 11, 17))
        itens = json.loads(Path(res['pauta']).read_text())['itens']
        com = [i for i in itens if 'explicacao' in i]
        self.assertTrue(com and com[0]['explicacao']['modelo'] == 'falso')
        self.cfg['explicar']['comando'] = ['false']  # cache: não chama de novo
        res = pauta.gerar(self.cfg, hoje=dt.date(2026, 11, 17))
        self.assertEqual(res['erros'], [])


if __name__ == '__main__':
    unittest.main()
