# ABOUTME: A loja das Aulas 5 a 7 com os três sinais: traces (OpenTelemetry), métricas RED (/metrics) e logs JSON.
# ABOUTME: Roda com opentelemetry-instrument; cada linha de log leva o trace_id e o span_id do span ativo.
#
# Este arquivo é material de estudo: os comentários explicam o que cada parte faz e por quê.
# Comparado ao gabarito da Aula 5, ele acrescenta três coisas:
#
#   1. Métricas RED (Rate, Errors, Duration) com o prometheus_client, servidas em /metrics numa
#      porta só delas, a 8000. O Prometheus vem buscar (pull).
#   2. Logs estruturados em JSON no stdout, uma linha por requisição e uma por evento importante.
#      Toda linha escrita durante uma requisição leva o trace_id e o span_id: é a "chave" que liga
#      o log ao trace no Grafana. O Alloy lê o stdout do container e manda ao Loki.
#   3. Um problema para investigar: de vez em quando a transportadora não responde a tempo
#      (timeout), o checkout falha com 500 e o log de erro é genérico. Quem mostra onde olhar
#      é o trace.
#
# Os traces continuam como na Aula 5: o opentelemetry-instrument configura o SDK pelas variáveis
# OTEL_* e o app envia os spans por OTLP ao Alloy (push).

import json
import logging
import random
import sqlite3
import sys
import time
from datetime import datetime, timezone

from flask import Flask, g, jsonify, request
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode, format_span_id, format_trace_id
from prometheus_client import Counter, Histogram, start_http_server

BANCO = "/tmp/loja.db"

# quanto tempo a loja espera a transportadora responder antes de desistir
LIMITE_FRETE_S = 2.0

PORTA_LOJA = 8080
PORTA_METRICAS = 8000


# ---------------------------------------------------------------------------------------------
# Logs: JSON no stdout, com trace_id e span_id
# ---------------------------------------------------------------------------------------------
#
# Usamos o módulo logging do próprio Python, com um formatador que transforma cada registro numa
# linha JSON. Assim, qualquer log do processo sai no mesmo formato: os da loja, o erro que o Flask
# escreve quando uma exceção escapa da rota, e os avisos do próprio OpenTelemetry (por exemplo,
# quando o Alloy está fora do ar).
#
# Por que JSON? Porque no Loki dá para separar os campos com `| json` e filtrar por eles
# (level="ERROR", rota="/checkout"), em vez de procurar texto solto.
#
# Por que o trace_id? O trace_id é o mesmo para todos os spans de uma requisição. Se o log também
# tiver o trace_id, dá para pular de uma linha de log para o trace inteiro daquela requisição, e do
# trace para as linhas de log dela. Os dois sinais passam a falar da mesma requisição.


class FormatoJson(logging.Formatter):
    def format(self, registro):
        linha = {
            "timestamp": datetime.fromtimestamp(registro.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": registro.levelname,
            "logger": registro.name,
            "message": registro.getMessage(),
        }

        # o span ativo neste momento: durante uma requisição, é o span do Flask (GET /checkout)
        # ou um span manual aberto no código. Fora de uma requisição (na subida, por exemplo),
        # não há span ativo e o contexto é inválido: aí a linha sai sem trace_id.
        contexto = trace.get_current_span().get_span_context()
        if contexto.is_valid:
            # o OpenTelemetry guarda os IDs como números; format_trace_id e format_span_id
            # devolvem o formato em hexadecimal que o Tempo e o Grafana mostram (32 e 16 caracteres)
            linha["trace_id"] = format_trace_id(contexto.trace_id)
            linha["span_id"] = format_span_id(contexto.span_id)

        # campos extras do evento, passados com extra={"campos": {...}} na chamada do log
        linha.update(getattr(registro, "campos", {}))

        # se o log veio com uma exceção (log.exception ou o erro do Flask), o stack trace vai junto,
        # num campo só, para a linha continuar sendo um JSON de uma linha
        if registro.exc_info:
            linha["exception"] = self.formatException(registro.exc_info)

        # separators=(",", ":") tira os espaços depois de "," e ":". A linha fica menor e o
        # trace_id sai sempre como "trace_id":"...", o formato que o Grafana procura no log
        return json.dumps(linha, ensure_ascii=False, separators=(",", ":"))


saida = logging.StreamHandler(sys.stdout)
saida.setFormatter(FormatoJson())

# o handler vai no logger raiz: todo logger do processo (loja, flask, opentelemetry) passa por ele.
# addHandler, e não basicConfig: se o SDK do OpenTelemetry já tiver colocado um handler no raiz
# (quando os logs também são exportados por OTLP), o basicConfig não faria nada
raiz = logging.getLogger()
raiz.addHandler(saida)
raiz.setLevel(logging.INFO)

# o servidor de desenvolvimento do Flask (werkzeug) escreve a própria linha de acesso, em texto.
# Nós já escrevemos uma linha de acesso em JSON por requisição (veja registrar_requisicao),
# então a dele só duplicaria a informação
logging.getLogger("werkzeug").setLevel(logging.WARNING)

log = logging.getLogger("loja")


# ---------------------------------------------------------------------------------------------
# Métricas RED: Rate (quantas), Errors (quantas falharam), Duration (quanto demoraram)
# ---------------------------------------------------------------------------------------------
#
# Com estas duas métricas dá para responder, por rota:
#   - Rate:     sum by (route) (rate(http_requests_total[1m]))
#   - Errors:   a mesma conta, só com status=~"5..", dividida pelo total
#   - Duration: histogram_quantile(0.95, sum by (le, route) (rate(http_request_duration_seconds_bucket[1m])))
#
# Labels com POUCOS valores possíveis (baixa cardinalidade): cada combinação de labels vira uma
# série no Prometheus. Por isso o label route guarda o molde da rota ("/checkout"), e nunca o
# caminho com query string ("/checkout?produto=3&cep=50000-000"), o CEP ou o ID do pedido.
# Detalhe por requisição é papel do log e do trace, não da métrica.

REQUISICOES = Counter(
    "http_requests_total",
    "Requisições HTTP atendidas, por rota e status",
    ["route", "status"],
)

# os buckets cobrem as durações da loja: /produtos em milissegundos, /relatorio perto de 0,5 s,
# /checkout entre 0,8 e 1,5 s e o timeout da transportadora logo acima de 2 s (os 2 s de espera
# mais o resto da requisição). Bucket demais vira série demais; bucket de menos deixa o p95
# impreciso, porque o histogram_quantile interpola dentro do bucket
DURACAO = Histogram(
    "http_request_duration_seconds",
    "Duração das requisições HTTP em segundos, por rota",
    ["route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 2.5, 3, 5),
)


# ---------------------------------------------------------------------------------------------
# O app Flask
# ---------------------------------------------------------------------------------------------

app = Flask(__name__)
tracer = trace.get_tracer("loja")


@app.before_request
def marcar_inicio():
    # o Flask chama esta função antes de cada rota; o g guarda valores só desta requisição
    g.inicio = time.perf_counter()


@app.after_request
def registrar_requisicao(resposta):
    # o Flask chama esta função depois de cada rota, inclusive quando ela devolve erro.
    # É o lugar de medir a requisição inteira: um ponto só, em vez de repetir em cada rota
    duracao = time.perf_counter() - g.inicio

    # request.url_rule é a regra que casou ("/checkout"). Caminho que não existe não casa com
    # nenhuma regra: vira "outra", para um robô chamando URLs aleatórias não criar séries novas
    rota = request.url_rule.rule if request.url_rule else "outra"

    REQUISICOES.labels(route=rota, status=str(resposta.status_code)).inc()
    DURACAO.labels(route=rota).observe(duracao)

    # a linha de acesso: uma por requisição. O nível acompanha o status, para um filtro
    # level="ERROR" no Loki trazer as requisições que falharam do lado do servidor
    if resposta.status_code >= 500:
        nivel = logging.ERROR
    elif resposta.status_code >= 400:
        nivel = logging.WARNING
    else:
        nivel = logging.INFO
    log.log(nivel, "requisição concluída", extra={"campos": {
        "metodo": request.method,
        "rota": rota,
        "status": resposta.status_code,
        "duracao_ms": round(duracao * 1000, 1),
    }})
    return resposta


class PagamentoRecusado(Exception):
    pass


def preparar_banco():
    conexao = sqlite3.connect(BANCO)
    conexao.executescript("""
        DROP TABLE IF EXISTS pedidos;
        DROP TABLE IF EXISTS produtos;
        CREATE TABLE produtos (id INTEGER PRIMARY KEY, nome TEXT, preco REAL);
        CREATE TABLE pedidos (id INTEGER PRIMARY KEY, produto_id INTEGER, total REAL);
        INSERT INTO produtos (nome, preco) VALUES
            ('Camiseta', 59.90), ('Caneca', 34.90), ('Boné', 49.90),
            ('Adesivo', 9.90), ('Moletom', 189.90);
    """)
    conexao.close()


def abrir_banco():
    conexao = sqlite3.connect(BANCO)
    conexao.row_factory = sqlite3.Row
    return conexao


def listar_produtos():
    with abrir_banco() as conexao:
        cursor = conexao.cursor()
        cursor.execute("SELECT id, nome, preco FROM produtos")
        return [dict(linha) for linha in cursor.fetchall()]


def buscar_produto(produto_id):
    with abrir_banco() as conexao:
        cursor = conexao.cursor()
        cursor.execute("SELECT id, nome, preco FROM produtos WHERE id = ?", (produto_id,))
        return dict(cursor.fetchone())


@tracer.start_as_current_span("calcular_frete")
def calcular_frete(cep):
    span = trace.get_current_span()
    span.set_attribute("loja.frete.transportadora", "Entrega Rápida")
    # só a região (primeiro dígito do CEP): o CEP inteiro é dado pessoal e tem cardinalidade alta
    span.set_attribute("loja.frete.regiao", cep[:1])

    # simula a chamada à API da transportadora: costuma levar ~1 s, mas 1 em cada 10 vezes
    # ela "trava" e levaria de 3 a 6 s para responder
    if random.random() < 0.1:
        demora = random.uniform(3, 6)
    else:
        demora = random.uniform(0.8, 1.2)

    # como um cliente HTTP com timeout: a loja espera no máximo LIMITE_FRETE_S e desiste.
    # A exceção escapa deste span, então o OpenTelemetry registra nele um evento "exception"
    # (tipo, mensagem e stack trace) e marca o span como erro, sem nenhuma linha a mais aqui
    time.sleep(min(demora, LIMITE_FRETE_S))
    if demora > LIMITE_FRETE_S:
        raise TimeoutError(f"a transportadora não respondeu em {LIMITE_FRETE_S} s")

    valor = 19.90
    span.add_event("cotacao_recebida", {"loja.frete.valor": valor})
    return valor


@tracer.start_as_current_span("cobrar_cartao")
def cobrar_cartao(valor):
    span = trace.get_current_span()
    span.set_attribute("loja.pagamento.valor", valor)
    # simula a chamada ao gateway de pagamento; 1 em cada 5 cartões é recusado
    time.sleep(random.uniform(0.05, 0.15))
    if random.random() < 0.2:
        raise PagamentoRecusado("cartão recusado pela operadora")


def salvar_pedido(produto_id, total):
    with abrir_banco() as conexao:
        cursor = conexao.cursor()
        cursor.execute("INSERT INTO pedidos (produto_id, total) VALUES (?, ?)", (produto_id, total))
        return cursor.lastrowid


def gerar_relatorio():
    # relatório pesado de propósito: o SQLite gera 2 milhões de "vendas" e monta o ranking por produto
    with abrir_banco() as conexao:
        cursor = conexao.cursor()
        cursor.execute("""
            WITH RECURSIVE vendas(n) AS (
                SELECT 1
                UNION ALL
                SELECT n + 1 FROM vendas WHERE n < 2000000
            )
            SELECT p.nome, COUNT(*) AS quantidade, SUM(p.preco) AS faturamento
            FROM vendas AS v
            JOIN produtos AS p ON p.id = v.n % 5 + 1
            GROUP BY p.nome
            ORDER BY faturamento DESC
        """)
        return [dict(linha) for linha in cursor.fetchall()]


@app.get("/produtos")
def produtos():
    return jsonify(listar_produtos())


@app.get("/checkout")
def checkout():
    span = trace.get_current_span()
    produto = buscar_produto(request.args.get("produto", 1, type=int))
    span.set_attribute("loja.produto.id", produto["id"])
    try:
        frete = calcular_frete(request.args.get("cep", "01001-000"))
        total = produto["preco"] + frete
        cobrar_cartao(total)
        pedido_id = salvar_pedido(produto["id"], total)
    except PagamentoRecusado as erro:
        # a exceção foi tratada aqui, então ninguém mais a registra: o span da requisição precisa saber
        span.record_exception(erro)
        span.set_status(Status(StatusCode.ERROR, str(erro)))
        log.warning("pagamento recusado", extra={"campos": {"produto_id": produto["id"], "motivo": str(erro)}})
        return jsonify(erro=str(erro)), 402
    except Exception:
        # ATENÇÃO: este except é um exemplo RUIM, de propósito, e muito comum em código real.
        # Ele pega qualquer erro e escreve uma mensagem genérica, sem dizer o que falhou nem onde.
        # Quem lê só o log sabe que algo deu errado, mas não sabe o porquê.
        # Como a linha leva o trace_id, o trace desta requisição mostra o resto: qual span
        # demorou e qual exceção foi registrada nele.
        # (Melhor seria log.exception(...), que anexa o stack trace na linha.)
        log.error("falha ao finalizar pedido", extra={"campos": {"produto_id": produto["id"]}})
        return jsonify(erro="não foi possível finalizar o pedido"), 500
    span.set_attribute("loja.pedido.total", round(total, 2))
    log.info("pedido finalizado", extra={"campos": {"pedido_id": pedido_id, "total": round(total, 2)}})
    return jsonify(pedido=pedido_id, total=round(total, 2))


@app.get("/relatorio")
def relatorio():
    return jsonify(gerar_relatorio())


if __name__ == "__main__":
    preparar_banco()

    # o /metrics fica num servidor HTTP do próprio prometheus_client, numa porta separada,
    # rodando ao lado do Flask. O Flask nem recebe essas requisições: por isso o scrape do
    # Prometheus (a cada 5 s) não vira trace, não entra nas métricas RED e não escreve linha de
    # acesso. A auto-instrumentação do OpenTelemetry só enxerga o que passa pelo Flask
    start_http_server(PORTA_METRICAS)

    log.info("loja iniciada", extra={"campos": {"porta": PORTA_LOJA, "porta_metricas": PORTA_METRICAS}})
    app.run(host="0.0.0.0", port=PORTA_LOJA)
