"""Aviso: roda o comando configurado com a mensagem como último argumento. Sem comando, não avisa."""
import subprocess


def enviar(cfg, mensagem):
    """(saiu, o que o comando disse). `saiu` = o comando existe e terminou com 0."""
    cmd = cfg['aviso']['comando']
    if not cmd:
        return False, 'sem comando de aviso configurado (só relatório)'
    try:
        r = subprocess.run([*cmd, mensagem[:3800]], capture_output=True, text=True, timeout=60)
        return r.returncode == 0, (r.stdout or r.stderr).strip()[:200] or f'saída {r.returncode}'
    except Exception as e:
        return False, f'aviso falhou: {e}'


def avisar(cfg, mensagem):
    return enviar(cfg, mensagem)[1]
