# Swing

---

<!-- wip: 10 -->

---

## 🏁 Feito

#### ✅🧪▶️ Rodar o Swing no cenário básico

**Resultado (2026-12-21, branch `run/basic-scenario`).** O Swing roda de ponta a ponta para TCP/HTTP. A extração e a
geração são as originais do Swing, e o tráfego é real, em localhost.
Build: `scripts/build_local.sh`. Execução: `_install/bin/swing_local_basic.sh <pcap> <workdir> 80 HTTP <seed> <nome>`.
Detalhes em `Docs/basic-run.md`; build e dependências em `Docs/setup.md`.

Teste com `lan-gateway-10s.pcap` (porta 80):
- conexões: 199 geradas contra 195 SYNs na fonte;
- bytes de resposta: 2,40 MB contra 2,81 MB;
- bytes de requisição: 2,4x a fonte, porque a extração capturou duas requisições de 178 kB;
- o `generator_daemon` cumpre o spec exatamente (conferido com strace).

Há dois stand-ins rotulados: o mapeamento de hosts para loopback, que substitui o ModelNet, e a orquestração local,
que substitui o gexec. Os patches são pequenos e marcados `PATCH 2026`/`GAMBIARRA` (tabela em `Docs/basic-run.md`).
O build é reproduzível num clone limpo, sem caminhos absolutos versionados.

---

## 🚧 Em andamento / próximo imediato

---

## 📋 Backlog

#### ⬜🧪🔍 Decidir a correção do tempo de chegada de sessões no genjobs

Em `process_class_cdf` (`src/genjobs.cc`), o passo de tempo é multiplicado pela duração duas vezes e calculado
como diferença de dois gaps, de modo que todo offset de início de sessão sai negativo. Com isso, todas as sessões
começam em t=0 e as conexões se concentram no início: 73, 42, 28, 20... por segundo, contra 16, 12, 18, 22, 31...
na fonte. Corrigir exige decidir o que o código pretendia fazer (decisão de modelo). Não foi alterado.

#### ⬜🧪🔐 Capturar o tráfego do Swing em pcap e instalar o gawk

Ações que pedem `sudo` e ficaram de fora:
1. Capturar o tráfego gerado: `sudo tcpdump -i lo -w swing.pcap 'tcp port 20080'`, ou uma única vez
   `sudo setcap cap_net_raw,cap_net_admin=eip $(which tcpdump)`.
2. `sudo apt install gawk`, que substitui o wrapper em `_deps/` e `_install/bin/gawk`.
Depois, comparar o pcap gerado com a fonte (por exemplo, com o pipeline `Analysis/` do OpenLiTGen).

#### ⬜🧪📦 Revisar e integrar o branch run/basic-scenario

Limitações conhecidas do cenário básico:
- o driver trata uma porta/classe por execução, só TCP (o UDP é descartado no estágio 0);
- não há emulação de rede: RTT, capacidade e perda são extraídos, mas não usados, e usá-los exigiria `tc netem`/veth com root;
- a separação por sentido usa endereço MAC e fica desbalanceada em capturas de gateway;
- duas execuções simultâneas sobrescrevem os arquivos de configuração;
- pcaps com poucas sessões (http, skype) não servem.
Revisar a branch `run/basic-scenario` e fazer o merge.

---

## 🧊 Idea Pool

---

## 🗒️ Notas e Observações

(nada ainda)
