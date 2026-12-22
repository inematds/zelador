"""Falhas que voltam: agrupa registros parecidos dos FALHAS/LIÇÕES e diz que tipo de proteção falta.

Se `pauta.recorrencia` aponta para o agente-que-aprende, usa o motor dele (degraus e sugestões);
senão usa o agrupamento interno abaixo, mais simples.
"""
import functools
import re
import sys
import unicodedata
from pathlib import Path

from . import controle

PARADAS = set('''para pela pelo pelos pelas com sem uma umas uns dos das nos nas que por mas mais menos como quando
onde porque isso esse essa este esta isto aqui entao tambem ainda sempre nunca depois antes cada todo toda todos
todas muito outro outra sobre entre desde seu sua seus suas nao sim foi era ser ter tem tinha vai vez vezes ficou
fica deve pode faz fazer feito usar usa usou the and for with without this that from into when then have has was
were are not but also only just'''.split())

# Em linguagem simples: onde a correção está hoje e o que cada proteção faria.
HOJE = {
    'texto': 'só anotada num arquivo — depende de alguém lembrar de ler',
    'checklist': 'numa lista de conferência que alguém precisa seguir',
    'teste': 'coberta por um teste automático',
    'sonda': 'coberta por uma medição automática',
    'gancho/validador': 'barrada por uma trava automática',
    'servidor/arquitetura': 'resolvida no próprio sistema',
}
PROPOSTA = {
    'teste': 'Criar um teste automático que repete a situação do erro. Se alguém (pessoa ou agente) quebrar de novo, '
             'o teste fica vermelho antes de publicar: o erro é pego na máquina, não pelo público.',
    'sonda': 'Criar uma medição automática que confere o resultado (tamanho, duração, limite) e acusa quando passa '
             'do teto, antes de seguir.',
    'gancho/validador': 'Criar uma trava automática: antes de executar o passo, um verificador olha o comando ou o '
                        'arquivo e barra se for o erro conhecido, mostrando a lição. O erro deixa de depender de memória.',
    'servidor/arquitetura': 'Mudar o próprio sistema para fazer o passo sozinho (ou gerar o que falta). Em vez de alguém '
                            'lembrar de fazer, o sistema faz — o erro deixa de existir.',
    'checklist': 'Pôr a lição numa lista de conferência obrigatória do fluxo.',
}
SUGESTAO = [  # (padrão no texto, proteção, como)
    (r'pkill|rm -rf|git push|sudo |command not found|matou o pr[oó]prio', 'gancho/validador',
     'gancho que bloqueia o comando antes de rodar, com a mensagem da lição'),
    (r'aus[eê]nt|faltou|pulou|esqueceu|n[aã]o rodou|missing|skipped', 'servidor/arquitetura',
     'o script faz o passo sozinho (ou gera o que falta)'),
    (r'confer|checar|antes de|verificar', 'gancho/validador', 'validador que para antes de seguir'),
    (r'cort|vaz|sobrep|tamanho|limite|teto|caracter|dura[cç]', 'sonda', 'medição automática com o limite'),
]


def sem_acento(t):
    return ''.join(c for c in unicodedata.normalize('NFD', t) if unicodedata.category(c) != 'Mn')


def tokens(t):
    return {w for w in re.findall(r'[a-z0-9_]{4,}', sem_acento(t.lower())) if w not in PARADAS}


def jaccard(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


ARQUIVO_CITADO = re.compile(r'[\w./-]*[\w-]+\.(?:py|sh|mjs|cjs|js|ts|tsx|jsonl?|html|css|toml|ya?ml|sql|service|timer)\b', re.I)
NOMES_COMUNS = {'index.html', 'package.json', 'package-lock.json', 'config.toml', 'config.json', 'config.yaml', 'settings.json',
                'tsconfig.json', 'main.py', 'app.py', 'server.js', 'style.css', 'styles.css', 'script.js', 'docker-compose.yml'}


def citacoes(texto):
    """Nomes de arquivo citados: é o que não muda quando o mesmo erro volta escrito de outro jeito. Nome que todo
    projeto tem (main.py) só vale junto com a pasta (api/main.py)."""
    out = set()
    for x in ARQUIVO_CITADO.findall(texto):
        partes = [p for p in x.lower().split('/') if p not in ('', '.', '..', '~')]
        if partes and (partes[-1] not in NOMES_COMUNS or len(partes) > 1):
            out.add('/'.join(partes[-2:]) if partes[-1] in NOMES_COMUNS else partes[-1])
    return out


@functools.lru_cache(maxsize=20000)
def _chaves(texto):
    nomes = frozenset(x.split('/')[-1].lower() for x in ARQUIVO_CITADO.findall(texto))
    return citacoes(texto), frozenset(tokens(ARQUIVO_CITADO.sub(' ', texto))), nomes


def mesmo_erro(a, b):
    """Os dois textos falam do mesmo erro: citam dois arquivos em comum, ou um arquivo e palavras parecidas.

    Calibrado em 10 fechamentos reais: um arquivo só, sem outras palavras em comum, é coincidência (assuntos
    diferentes sobre o mesmo arquivo); o nome do arquivo não conta como palavra. Limite conhecido: o mesmo erro contado
    sem nenhuma palavra em comum ("duplicou produtos" / "itens repetidos") escapa.
    """
    (ca, ta, na), (cb, tb, nb) = _chaves(a), _chaves(b)
    comuns = ca & cb
    if len(comuns) >= 2:
        return True
    parecido, menor = jaccard(ta, tb), min(len(ta), len(tb))
    if not comuns:  # main.py sem dizer de qual pasta: só quando os textos são quase iguais
        return bool(na & nb) and not (ca or cb) and (parecido >= 0.6 if menor >= 2 else bool(ta) and ta == tb)
    minimo = 3 if menor >= 6 else max(1, (menor + 1) // 2)  # descrição curta não tem três palavras para repetir
    return len(ta & tb) >= minimo and parecido >= 0.10


def todos(cfg):
    """Todos os registros de falhas e lições, com `dia` (date) quando dá para saber."""
    regs = [r for f in controle.achar(cfg, 'falhas') + controle.achar(cfg, 'licoes') for r in controle.registros(f)]
    for r in regs:
        r['dia'] = controle.data_de(r.get('data') or '') or controle.data_de(r['texto'])
    return regs


def texto_do_item(it):
    return ' '.join([it.get('titulo', '')] + [str(e) for e in it.get('evidencia', [])])


def com_outro_nome(regs, it, depois):
    """Registro mais novo que `depois` (AAAA-MM-DD) com o mesmo erro do item, ou None. O agrupamento por texto
    parecido separa o mesmo erro em grupos; olhar só o próprio grupo fazia fechar falha que tinha voltado."""
    texto = texto_do_item(it)
    if not citacoes(texto):
        return None
    achados = [r for r in regs if r.get('dia') and r['dia'].isoformat() > (depois or '') and mesmo_erro(r['texto'], texto)]
    return max(achados, key=lambda r: r['dia']) if achados else None


def sugerir(texto):
    t = sem_acento(texto.lower())
    for padrao, alvo, como in SUGESTAO:
        if re.search(sem_acento(padrao), t):
            return alvo, como
    return 'teste', 'teste que reproduz o erro e falha se ele voltar'


def agrupar(regs, limite=0.34):
    toks = [tokens(r['texto']) for r in regs]
    pai = list(range(len(regs)))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    idx = {}
    for i, ts in enumerate(toks):
        for w in ts:
            idx.setdefault(w, []).append(i)
    comuns = {w for w, l in idx.items() if len(l) > max(8, len(regs) // 40)}
    for w, lista in idx.items():
        if w in comuns:
            continue
        for a in range(len(lista)):
            for b in range(a + 1, len(lista)):
                if jaccard(toks[lista[a]], toks[lista[b]]) >= limite:
                    pai[raiz(lista[a])] = raiz(lista[b])
    grupos = {}
    for i in range(len(regs)):
        grupos.setdefault(raiz(i), []).append(regs[i])
    return list(grupos.values())


def candidatos(cfg):
    """Lista de (vezes, grupo, atual, alvo, como), mais repetido primeiro."""
    arquivos = controle.achar(cfg, 'falhas') + controle.achar(cfg, 'licoes')
    motor = cfg['pauta']['recorrencia']
    if motor and motor != 'interna' and Path(motor).expanduser().is_dir():
        sys.path.insert(0, str(Path(motor).expanduser()))
        from aprende.comum import NOME, candidatos as cand_externo, ler_registros  # noqa
        regs = [r for f in arquivos for r in ler_registros(f)]
        return [(v, g, NOME[a], NOME[b], como) for _, g, a, b, como, v in cand_externo(regs)], 'agente-que-aprende'
    regs = [r for f in arquivos for r in controle.registros(f)]
    out = []
    for g in agrupar(regs):
        if len(g) < 2:
            continue
        alvo, como = sugerir(' '.join(r['texto'] for r in g))
        out.append((len(g), g, 'texto', alvo, como))
    out.sort(key=lambda x: -x[0])
    return out, 'interna'


def ancora(grupo):
    """Registro que não muda quando o erro volta: o mais antigo (data, depois arquivo/linha)."""
    def chave(r):
        d = controle.data_de(r.get('data') or '') or controle.data_de(r['texto'])
        return (d.isoformat() if d else '9999', r['arquivo'], -r['linha'])
    return min(grupo, key=chave)
