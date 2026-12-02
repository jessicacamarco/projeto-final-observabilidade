# Projeto Final — Fundamentos de Observabilidade

**Integrantes do grupo:**
- Jessica Camarço
- Weynne Guimarães
- Diego Tavares

## 1. Introdução

Este projeto tem como objetivo implementar uma solução integrada de observabilidade para uma aplicação web de comércio eletrônico, utilizando os três pilares da observabilidade: métricas, logs e traces.

A solução foi desenvolvida com Docker Compose, permitindo inicializar a aplicação e toda a infraestrutura de observabilidade de maneira integrada e reproduzível.

A aplicação utilizada é uma loja desenvolvida em Python com Flask, que simula operações de consulta de produtos, checkout e geração de relatórios.

O projeto demonstra como os sinais de observabilidade podem ser coletados, armazenados, consultados e correlacionados para acompanhar o comportamento da aplicação, identificar gargalos de desempenho e facilitar a investigação de falhas.

## 2. Objetivos

- Implementar a coleta de métricas da aplicação utilizando Prometheus.
- Centralizar os logs da aplicação utilizando Grafana Alloy e Loki.
- Instrumentar a aplicação com OpenTelemetry para geração de traces.
- Armazenar e consultar traces utilizando Grafana Tempo.
- Integrar métricas, logs e traces no Grafana.
- Provisionar automaticamente as fontes de dados e dashboards.
- Demonstrar a correlação entre logs e traces nos dois sentidos.
- Investigar falhas e gargalos utilizando os dados coletados.
- Validar o funcionamento da solução por meio de testes e evidências.
- Garantir que a infraestrutura possa ser inicializada novamente por meio do Docker Compose.

## 3. Arquitetura da solução

A solução utiliza Docker Compose para executar oito serviços em containers, responsáveis pela aplicação, geração de tráfego, coleta, armazenamento e visualização dos dados.

### 3.1 Componentes

| Componente | Responsabilidade |
|---|---|
| Loja (Flask) | Aplicação monitorada |
| Gerador de tráfego | Simulação automatizada de requisições |
| Grafana Alloy | Coleta de logs e recebimento de traces via OTLP |
| Loki | Armazenamento e consulta de logs |
| Tempo | Armazenamento e consulta de traces |
| Prometheus | Coleta e armazenamento de métricas |
| Node Exporter | Exposição de métricas do ambiente |
| Grafana | Visualização e correlação dos sinais |
| OpenTelemetry | Instrumentação da aplicação e geração de traces |

O OpenTelemetry é utilizado como mecanismo de instrumentação da aplicação, não sendo um container independente na infraestrutura.

### 3.2 Fluxo dos sinais

**Métricas:**

Aplicação Flask (`/metrics`) → Prometheus → Grafana.

A aplicação expõe as métricas por meio do `prometheus_client`, em uma porta separada da aplicação web. O Prometheus realiza a coleta periódica dos dados.

**Logs:**

Aplicação Flask (stdout/stderr) → Grafana Alloy → Loki → Grafana.

Os registros são emitidos em formato JSON. O Alloy identifica os containers por meio dos labels configurados no Docker Compose e encaminha os logs ao Loki.

**Traces:**

Aplicação Flask (OpenTelemetry/OTLP HTTP) → Grafana Alloy → Tempo → Grafana.

A instrumentação automática captura as requisições HTTP do Flask, enquanto spans manuais registram operações internas relevantes da aplicação.

## 4. Tecnologias utilizadas

- Docker e Docker Compose
- Python e Flask
- OpenTelemetry
- Prometheus
- Grafana Alloy
- Grafana Loki
- Grafana Tempo
- Grafana
- Node Exporter
- prometheus_client

## 5. Decisões técnicas

### 5.1 Isolamento dos projetos Docker

Durante a inicialização da stack, foi identificado um conflito de nomes de containers com uma prática anterior que utilizava os mesmos nomes fixos.

Para preservar os containers e volumes existentes, foram removidas as declarações `container_name` do Compose do projeto final.

Com isso, o Docker Compose passou a gerenciar os nomes dos containers utilizando o nome do projeto, permitindo a coexistência dos dois ambientes sem conflitos de nomes.

Foi mantida uma cópia de segurança do arquivo original em `compose.yaml.bak`.

### 5.2 Coleta de métricas

A aplicação disponibiliza o endpoint `/metrics` na porta 8000, separado da porta 8080 utilizada pelas rotas HTTP.

O endpoint utiliza a biblioteca `prometheus_client`, responsável por expor as métricas no formato esperado pelo Prometheus.

Foram implementadas duas métricas principais:

- `http_requests_total`: contador de requisições HTTP, identificado por rota e status.
- `http_request_duration_seconds`: histograma da duração das requisições por rota.

O Prometheus realiza a coleta em intervalos de cinco segundos.

As métricas utilizam labels de baixa cardinalidade, como rota e status HTTP. Para evitar a criação excessiva de séries temporais, não são utilizados valores variáveis, como identificadores de pedidos ou CEPs, nas labels.

### 5.3 Coleta de logs

Os logs são emitidos em formato JSON no stdout da aplicação, utilizando o módulo `logging` do Python e um formatador personalizado.

Cada registro produzido durante uma requisição pode conter:

- Timestamp;
- Nível do log;
- Logger de origem;
- Mensagem;
- Método HTTP;
- Rota;
- Status HTTP;
- Duração da requisição;
- `trace_id`;
- `span_id`.

Os identificadores de trace e span permitem relacionar os registros de log à execução correspondente no Tempo.

O Alloy identifica os containers por meio do label `logging=alloy` e encaminha os registros ao Loki.

A classificação dos logs acompanha o resultado das requisições:

- INFO: operações concluídas normalmente.
- WARNING: respostas HTTP 4xx.
- ERROR: respostas HTTP 5xx.

### 5.4 Coleta de traces

A aplicação utiliza OpenTelemetry para instrumentação automática das requisições Flask e spans manuais para operações internas.

A configuração de exportação é realizada por meio das variáveis de ambiente `OTEL_*`, definidas no Docker Compose.

Os traces são enviados por OTLP/HTTP ao Alloy, que os encaminha ao Tempo utilizando OTLP/gRPC.

Foram instrumentadas operações internas relevantes, como:

- `calcular_frete`;
- `cobrar_cartao`.

Também são registrados atributos e eventos que permitem analisar o comportamento das operações, como região do frete, transportadora, valor do pagamento e informações de cotação.

Essa instrumentação permite visualizar a duração de cada etapa da requisição e identificar operações responsáveis por lentidão ou falhas.

## 6. Implementação e análise das métricas RED

A aplicação implementa os indicadores RED:

- **Rate:** quantidade de requisições processadas por intervalo de tempo.
- **Errors:** proporção de requisições que resultaram em erro.
- **Duration:** duração das requisições.

### 6.1 Resultados das consultas PromQL

Foram realizadas consultas no Prometheus para validar os indicadores RED.

As consultas permitiram acompanhar:

- Taxa de requisições por segundo, agrupada por rota.
- Proporção de respostas HTTP 5xx em relação ao total de requisições.
- Percentil 95 (p95) da duração das requisições.
- Percentil 99 (p99) da duração das requisições.

Os gráficos demonstraram diferenças de comportamento entre as rotas.

O checkout apresentou maior latência, enquanto produtos apresentou menores tempos na maior parte das observações.

As consultas utilizaram janelas de um minuto. Por esse motivo, os percentis podem apresentar oscilações em períodos com menor volume de requisições.

O histograma permite analisar a distribuição das durações das requisições, utilizando os buckets configurados na aplicação.

### 6.2 Investigação de falha utilizando traces

Durante a investigação de uma requisição de checkout com resposta HTTP 500, foi identificado o trace correspondente por meio do `trace_id` presente nos logs.

O trace apresentou a operação principal `GET /checkout`, com duração aproximada de 2,01 segundos e três spans.

A análise dos spans identificou que a operação `calcular_frete` concentrou praticamente toda a duração da requisição e terminou com status de erro.

Nos atributos do span foram identificados:

- Região do frete: 2.
- Transportadora: Entrega Rápida.
- Duração: aproximadamente 2 segundos.
- Exceção: `TimeoutError`.

A mensagem registrada foi: "a transportadora não respondeu em 2.0 s".

A consulta SQL observada no mesmo trace teve duração aproximada de 443,74 microssegundos, indicando que ela não representou o principal gargalo dessa execução.

A investigação demonstrou que o problema não estava relacionado à consulta ao banco de dados, mas à simulação de uma demora excessiva na resposta da transportadora.

O trace permitiu identificar a operação responsável pela falha, enquanto o log forneceu o contexto da requisição.

### 6.3 Análise de uma execução bem-sucedida

Também foi analisado um trace de checkout concluído com sucesso.

Em uma das execuções observadas no Tempo, a operação `GET /checkout` apresentou duração aproximada de 1,59 segundo e cinco spans:

- `GET /checkout`;
- `SELECT`;
- `calcular_frete`;
- `cobrar_cartao`;
- `INSERT`.

A visualização permitiu identificar o tempo consumido por cada operação e observar a sequência de execução do checkout.

Essa análise complementa a investigação de falhas, demonstrando que os traces também permitem compreender o comportamento de requisições bem-sucedidas.

### 6.4 Dashboard integrado no Grafana

Foi validado o dashboard provisionado automaticamente com o título **Loja: RED por rota**.

O dashboard reúne cinco painéis de métricas:

1. Rate: requisições por segundo, agrupadas por rota.
2. Errors: percentual de respostas HTTP 5xx.
3. Duration p95: percentil 95 da duração das requisições.
4. Duration p99: percentil 99 da duração das requisições.
5. Respostas por status: requisições por rota e código HTTP.

Além dos painéis de métricas, o dashboard apresenta uma seção de logs da loja, consultando o Loki e exibindo registros classificados como ERROR e WARNING.

Essa integração permite acompanhar métricas e logs em uma mesma interface, facilitando a identificação de comportamentos anormais e a investigação de falhas.

## 7. Integração e correlação entre logs e traces

Um dos principais resultados do projeto foi a implementação e validação da correlação entre logs e traces nos dois sentidos.

### 7.1 Correlação de logs para traces

Os logs da aplicação incluem o campo `trace_id`, que identifica a execução correspondente no OpenTelemetry.

A partir de um registro consultado no Loki, é possível utilizar a opção **Ver trace** para abrir o trace correspondente no Tempo.

Essa funcionalidade permite iniciar a investigação a partir de um evento registrado no log e visualizar a execução completa da requisição.

### 7.2 Correlação de traces para logs

No Tempo, a opção **Logs for this trace** permite consultar no Loki os registros associados ao trace selecionado.

A consulta utiliza o identificador do trace para localizar os eventos registrados durante a execução.

Essa funcionalidade permite analisar o contexto dos eventos relacionados a uma requisição sem precisar procurar manualmente os registros.

### 7.3 Resultado da correlação

A navegação entre os dois sinais foi validada na interface do Grafana.

Foi possível partir de um log da aplicação e abrir o trace correspondente, assim como selecionar um trace e visualizar os logs associados.

A integração demonstra como a utilização conjunta de logs e traces facilita a investigação de falhas, reduzindo o tempo necessário para localizar a operação responsável por determinado comportamento.

## 8. Validação da infraestrutura

Além dos testes individuais dos sinais, foi realizado um teste de reinicialização da infraestrutura para verificar a consistência da configuração do Docker Compose.

### 8.1 Validação da configuração e das imagens

O comando:

`docker compose config -q`

foi executado sem apresentar erros e retornou código de saída zero.

Em seguida, foi executado:

`docker compose pull`

As oito imagens utilizadas pela infraestrutura foram baixadas com sucesso.

### 8.2 Reinicialização da stack

Foi executado o comando:

`docker compose down`

Os oito containers e a rede do projeto foram removidos corretamente, sem excluir os volumes persistentes.

Em seguida, a infraestrutura foi inicializada novamente com:

`docker compose up -d`

O Docker Compose informou a inicialização dos oito serviços.

A consulta:

`docker compose ps`

confirmou que todos os containers estavam em execução, sem indicação de estado `Exited` ou `Restarting`.

### 8.3 Testes após a reinicialização

Após a recriação dos containers, foram realizados os seguintes testes:

| Teste | Resultado |
|---|---|
| Acesso à rota `/produtos` | HTTP 200 |
| Consulta ao endpoint `/metrics` | Métricas disponíveis |
| Targets do Prometheus | Três jobs UP |
| Consulta de logs no Loki | Logs recebidos |
| Pesquisa de traces no Tempo | Traces disponíveis |
| Visualização dos spans do checkout | Validada |
| Correlação Loki → Tempo | Validada |
| Correlação Tempo → Loki | Validada |

A validação demonstrou que os serviços retomaram suas funções após a reinicialização da stack.

O teste preservou os volumes existentes, não representando uma instalação em máquina totalmente limpa, mas comprovando a capacidade de recriação dos containers e recuperação dos fluxos de observabilidade.

## 9. Evidências

As capturas de tela dos testes estão armazenadas no diretório `evidencias/`, seguindo uma sequência numérica e nomes descritivos.

As evidências contemplam:

- Inicialização da infraestrutura e execução dos containers.
- Funcionamento da aplicação e do endpoint de métricas.
- Coleta de métricas no Prometheus.
- Consultas RED e análise de latência.
- Visualização dos logs no Loki.
- Investigação de falhas por meio dos traces no Tempo.
- Visualização dos atributos e eventos dos spans.
- Dashboard integrado no Grafana.
- Correlação entre logs e traces nos dois sentidos.

## 10. Considerações finais

O projeto implementou uma solução integrada de observabilidade para uma aplicação web, utilizando métricas, logs e traces para acompanhar seu comportamento e investigar falhas.

A utilização do Prometheus permitiu acompanhar os indicadores RED, enquanto o conjunto Alloy e Loki possibilitou centralizar e consultar os logs estruturados da aplicação.

A instrumentação OpenTelemetry, integrada ao Tempo, permitiu visualizar o fluxo de execução das requisições, analisar a duração das operações internas e identificar a origem de falhas.

A correlação entre logs e traces nos dois sentidos demonstrou a importância da integração dos sinais para uma investigação mais eficiente.

O dashboard provisionado no Grafana reuniu os principais indicadores e registros em uma interface centralizada.

Por fim, os testes de reinicialização demonstraram que a infraestrutura pode ser recriada por meio do Docker Compose e que os serviços retomam a coleta, o armazenamento e a visualização dos dados.

Dessa forma, os objetivos propostos para o projeto foram atendidos, com validação prática dos três pilares da observabilidade e da integração entre eles.