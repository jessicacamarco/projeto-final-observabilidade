#!/bin/sh
# ABOUTME: Gera tráfego contínuo contra a loja, com alguns "clientes" em paralelo, para os três sinais terem o que mostrar.
# ABOUTME: Em sh POSIX; o endereço vem de ALVO (padrão http://loja:8080) e a quantidade de clientes de CLIENTES.

ALVO=${ALVO:-http://loja:8080}
CLIENTES=${CLIENTES:-3}

sorteio() {
  echo $(( $(od -An -N1 -tu1 /dev/urandom) % 100 ))
}

cliente() {
  while true; do
    n=$(sorteio)
    if [ "$n" -lt 50 ]; then
      curl -sS -o /dev/null "$ALVO/produtos"
    elif [ "$n" -lt 90 ]; then
      curl -sS -o /dev/null "$ALVO/checkout?produto=$(( n % 5 + 1 ))&cep=$(( n % 9 + 1 ))0000-000"
    else
      curl -sS -o /dev/null "$ALVO/relatorio"
    fi
    sleep 0.5
  done
}

echo "gerando tráfego contra $ALVO com $CLIENTES clientes"
i=0
while [ "$i" -lt "$CLIENTES" ]; do
  cliente &
  i=$((i + 1))
done
wait
