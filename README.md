# Projeto Final — Fundamentos de Observabilidade

**Integrantes do grupo:**
- Jessica Camarço
- Weynne Guimarães
- Diego Tavares

## 1. Visão geral

Este projeto implementa uma solução integrada de observabilidade para uma aplicação web de comércio eletrônico desenvolvida em Python com Flask.

A infraestrutura utiliza Docker Compose para inicializar a aplicação e os componentes responsáveis pela coleta, armazenamento e visualização de métricas, logs e traces.

A solução contempla os três pilares da observabilidade:

- **Métricas:** Prometheus.
- **Logs:** Grafana Alloy e Loki.
- **Traces:** OpenTelemetry, Grafana Alloy e Tempo.

A visualização e a correlação dos sinais são realizadas pelo Grafana.

## 2. Arquitetura

A solução é composta por oito serviços:

| Serviço | Responsabilidade |
|---|---|
| loja | Aplicação Flask monitorada |
| trafego | Geração automatizada de requisições |
| alloy | Coleta de logs e recebimento de traces |
| loki | Armazenamento e consulta de logs |
| tempo | Armazenamento e consulta de traces |
| prometheus | Coleta e armazenamento de métricas |
| node-exporter | Exposição de métricas do ambiente |
| grafana | Visualização e correlação dos sinais |

### Fluxo dos sinais

- **Métricas:** Loja (`/metrics`) → Prometheus → Grafana.
- **Logs:** Loja (stdout/stderr) → Alloy → Loki → Grafana.
- **Traces:** Loja (OpenTelemetry/OTLP) → Alloy → Tempo → Grafana.

## 3. Tecnologias utilizadas

- Docker e Docker Compose
- Python e Flask
- OpenTelemetry
- Prometheus
- Grafana Alloy
- Grafana Loki
- Grafana Tempo
- Grafana
- Node Exporter

## 4. Pré-requisitos

Antes de iniciar, é necessário possuir:

- Docker instalado e em execução.
- Docker Compose disponível pelo comando `docker compose`.
- Acesso à internet para baixar as imagens Docker.
- Portas 3000, 3100, 3200, 8000, 8080, 9090 e 12345 disponíveis no host.

As portas OTLP 4317 e 4318 são utilizadas na comunicação interna entre os containers e não precisam estar publicadas no host.

### 4.1 Verificar as versões instaladas

Execute:

```bash
docker --version
docker compose version
```

Confirme também que o Docker está em execução:

```bash
docker info
```

## 5. Preparação do projeto

Obtenha o repositório ou o arquivo compactado do projeto.

Acesse o diretório que contém o arquivo `compose.yaml`:

```bash
cd pratica-stack-completa
```

Confira a estrutura:

```bash
ls -la
```

A estrutura esperada do projeto é:

```text
pratica-stack-completa/
├── alloy/
│   └── config.alloy
├── app/
│   └── app.py
├── evidencias/
│   └── capturas dos testes e validações
├── loki/
│   └── loki-config.yml
├── prometheus/
│   └── prometheus.yml
├── provisioning/
│   ├── dashboards/
│   │   ├── dashboards.yml
│   │   └── loja-red.json
│   └── datasources/
│       └── datasources.yml
├── tempo/
│   └── tempo.yaml
├── trafego/
│   └── gerar-trafego.sh
├── documentacao/
│   └── relatorio-tecnico.md
├── compose.yaml
└── README.md
```

**Importante:** todos os arquivos de configuração são necessários para a inicialização da stack. Não execute os comandos de inicialização em outro diretório.

## 6. Validação e inicialização

### 6.1 Validar a configuração

Antes de iniciar os containers, valide o arquivo Compose:

```bash
docker compose config -q
```

Se a configuração estiver correta, o comando terminará sem apresentar mensagens de erro.

### 6.2 Iniciar a infraestrutura

Execute o comando:

```bash
docker compose up
```

Na primeira inicialização, o Docker poderá precisar baixar as imagens dos serviços. Aguarde a conclusão do processo.

O comando permanece em execução exibindo os logs dos containers. Para interromper a execução em primeiro plano, utilize `Ctrl + C`.

Como alternativa, a stack pode ser iniciada em segundo plano:

```bash
docker compose up -d
```

### 6.3 Verificar os serviços

Em outro terminal, acesse novamente o diretório do projeto e execute:

```bash
docker compose ps
```

Os oito serviços definidos no arquivo Compose devem apresentar estado de execução.

Para consultar os logs:

```bash
docker compose logs
```

Para acompanhar os logs continuamente:

```bash
docker compose logs -f
```

Caso algum serviço apresente erro, consulte seus logs individualmente:

```bash
docker compose logs loja
docker compose logs trafego
docker compose logs alloy
docker compose logs loki
docker compose logs tempo
docker compose logs prometheus
docker compose logs node-exporter
docker compose logs grafana
```

## 7. Endereços de acesso

Após a inicialização, os serviços podem ser acessados pelos seguintes endereços:

| Serviço | Endereço |
|---|---|
| Aplicação | http://localhost:8080 |
| Produtos | http://localhost:8080/produtos |
| Checkout | http://localhost:8080/checkout |
| Relatório | http://localhost:8080/relatorio |
| Métricas da aplicação | http://localhost:8000/metrics |
| Grafana | http://localhost:3000 |
| Prometheus | http://localhost:9090 |
| Loki | http://localhost:3100 |
| Tempo | http://localhost:3200 |
| Alloy | http://localhost:12345 |

As rotas de checkout podem apresentar respostas HTTP 200, 402 ou 500, conforme a simulação implementada na aplicação.

### 7.1 Credenciais do Grafana

- Usuário: `admin`
- Senha: `admin`

As fontes de dados Prometheus, Loki e Tempo são provisionadas automaticamente por meio dos arquivos de configuração do diretório `provisioning`.

Não é necessário cadastrá-las manualmente.

**Observação:** essas credenciais são destinadas ao ambiente demonstrativo. Em ambientes de produção, devem ser substituídas por credenciais seguras.

## 8. Aplicação e geração de tráfego

A aplicação disponibiliza operações de consulta de produtos, checkout e geração de relatórios.

O serviço `trafego` executa automaticamente o script `trafego/gerar-trafego.sh` durante a inicialização da stack.

O gerador utiliza três clientes em paralelo e realiza requisições contínuas para a aplicação, com intervalo de 0,5 segundo entre cada requisição de cada cliente.

A distribuição das requisições é aleatória:

| Rota | Distribuição aproximada |
|---|---:|
| `/produtos` | 50% |
| `/checkout` | 40% |
| `/relatorio` | 10% |

O tráfego automatizado alimenta continuamente os indicadores de métricas, logs e traces.

### 8.1 Testar a aplicação manualmente

Para verificar a disponibilidade da loja:

```bash
curl -i http://localhost:8080/produtos
```

A resposta esperada é HTTP 200, contendo a lista de produtos em JSON.

Para consultar as métricas:

```bash
curl http://localhost:8000/metrics
```

Entre as métricas disponibilizadas estão:

- `http_requests_total`
- `http_request_duration_seconds`

## 9. Consultas e visualização

### 9.1 Prometheus

Acesse:

http://localhost:9090

Para verificar a coleta, acesse:

**Status → Targets**

Os seguintes jobs devem apresentar estado UP:

- loja
- node-exporter
- prometheus

As principais métricas da aplicação são:

- `http_requests_total`
- `http_request_duration_seconds`

Essas métricas permitem acompanhar volume de requisições, erros e duração das operações.

### 9.2 Grafana

Acesse:

http://localhost:3000

Abra o dashboard provisionado:

**Loja: RED por rota**

O dashboard apresenta:

1. Rate: requisições por segundo, agrupadas por rota.
2. Errors: percentual de respostas HTTP 5xx.
3. Duration p95: percentil 95 da duração das requisições.
4. Duration p99: percentil 99 da duração das requisições.
5. Respostas por status: requisições por rota e código HTTP.
6. Logs da loja: registros classificados como ERROR e WARNING.

Na seção Explorar, também é possível consultar os registros no Loki e os traces no Tempo.

### 9.3 Consulta de logs no Loki

No Grafana, acesse **Explorar**, selecione a fonte de dados Loki e execute a consulta:

```logql
{service="loja"} | json
```

A consulta permite visualizar os logs estruturados da aplicação e seus campos JSON, incluindo nível, rota, status e identificadores de trace e span.

Para investigar erros e avisos, também é possível filtrar os registros pelo campo `level`.

### 9.4 Consulta de traces no Tempo

No Grafana, acesse **Explorar**, selecione Tempo e utilize a opção de pesquisa por serviço.

Selecione o serviço `loja` para localizar os traces gerados pela aplicação.

Os traces permitem visualizar a duração da requisição e seus spans internos, como:

- `GET /checkout`
- `SELECT`
- `calcular_frete`
- `cobrar_cartao`
- `INSERT`

Os atributos e eventos registrados nos spans permitem investigar o comportamento das operações e identificar pontos de lentidão ou falhas.

### 9.5 Correlação entre logs e traces

A integração permite navegar nos dois sentidos:

- No Loki, o link **Ver trace** abre o trace correspondente no Tempo.
- No Tempo, a opção **Logs for this trace** consulta no Loki os registros associados ao trace selecionado.

Essa funcionalidade utiliza o identificador `trace_id` para relacionar os registros de log à execução correspondente.

A correlação permite iniciar uma investigação a partir de um log e visualizar o fluxo completo da requisição no Tempo. Também permite partir de um trace e consultar os registros de log relacionados àquela execução.

Dessa forma, é possível analisar o contexto de uma falha ou comportamento inesperado sem precisar localizar manualmente os registros correspondentes.

## 10. Encerramento e reinicialização

Para parar os serviços sem remover os volumes persistentes, execute:

```bash
docker compose down
```

Esse comando interrompe e remove os containers e a rede criados pelo projeto, preservando os volumes de dados.

Para iniciar novamente a infraestrutura:

```bash
docker compose up -d
```

Para verificar o estado dos serviços após a inicialização:

```bash
docker compose ps
```

Os volumes persistentes permitem manter os dados dos componentes de observabilidade entre inicializações.

**Atenção:** o comando abaixo também remove os volumes e os dados persistidos:

```bash
docker compose down -v
```

Utilize-o somente quando desejar eliminar os dados armazenados e reiniciar o ambiente do zero.

## 11. Evidências e documentação

As capturas de tela dos testes e validações estão organizadas no diretório `evidencias/`, seguindo uma sequência numérica e nomes descritivos.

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

O relatório técnico, com a descrição da arquitetura, decisões de implementação, fluxos dos sinais, consultas realizadas, análise dos resultados e validações executadas, está disponível em:

`documentacao/relatorio-tecnico.md`

## 12. Considerações finais

O projeto implementa uma solução integrada de observabilidade para uma aplicação web, utilizando métricas, logs e traces para acompanhar seu comportamento e investigar falhas.

A utilização do Prometheus permite acompanhar os indicadores RED, enquanto o conjunto Grafana Alloy e Loki possibilita centralizar e consultar os logs estruturados da aplicação.

A instrumentação OpenTelemetry, integrada ao Tempo, permite visualizar o fluxo de execução das requisições, analisar a duração das operações internas e identificar a origem de falhas.

A correlação entre logs e traces nos dois sentidos demonstra a importância da integração dos sinais para uma investigação mais eficiente.

O dashboard provisionado no Grafana reúne os principais indicadores e registros em uma interface centralizada.

Por fim, os testes de inicialização e reinicialização demonstram a integração dos componentes e a capacidade de recriar a infraestrutura por meio do Docker Compose.

Dessa forma, o projeto demonstra a aplicação prática dos três pilares da observabilidade e a integração entre eles.
