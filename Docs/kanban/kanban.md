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

#### ✅🧪🔍 Decidir a correção do tempo de chegada de sessões no genjobs

**Decisão (2026-12-22, Anderson):** se o bug compromete as distribuições e o paper não detalha o algoritmo, adotar
a solução mais simples possível.

**O que os papers dizem:** o SIGCOMM'06 (Seção 4) só afirma que os inícios de sessão são gerados "according to the
distribution of inter-session times measured in the original trace". O algoritmo não aparece em nenhum dos quatro
papers de `Docs/paper/`.

**O bug comprometia a execução:** todos os offsets saíam negativos, e as 67 sessões começavam em t = 0. As conexões
por segundo eram `73 42 28 20 18 9 4 4 1`, contra `17 12 19 21 31 28 47 12 4 4` na fonte.

**Correção (`src/genjobs.cc`, `process_class_cdf`):** a próxima sessão começa um gap depois da anterior. O gap é
sorteado da distribuição empírica de tempos entre sessões e escalado pela duração do trace, como o print de
debug original já sugeria. A divisão por `NUMSESSION_TIMES`/`PRCHTTP` foi mantida. A geração para no fim da
duração ou em 1,1 × o número de sessões. Essa leitura é nossa e está documentada em `Docs/basic-run.md`.

**Resultado (lan-gateway-10s, porta 80, seed 3335):**
- 63 sessões (61 na fonte), distribuídas entre 0 e 8,9 s, e 177 conexões (195 SYNs na fonte).
- Conexões por segundo: `22 19 22 12 10 23 24 24 13 8`.
- O spec e o tráfego gerado batem byte a byte, e duas rodadas dão o mesmo `timecommonfile.new`.

---

## 🚧 Em andamento / próximo imediato

---

## 📋 Backlog

#### ⬜🧪🔐 Capturar o tráfego do Swing em pcap e instalar o gawk

`gawk` já está instalado no sistema (2026-12-22). O `build_local.sh` agora remove o wrapper local quando acha o gawk
do sistema, e o cenário básico rodou com `/usr/bin/gawk`, com resultado reproduzível.

Falta a ação que pede `sudo`:
1. Capturar o tráfego gerado com `sudo tcpdump -i lo -w swing.pcap 'tcp port 20080'`, ou dar a capability uma
   única vez com `sudo setcap cap_net_raw,cap_net_admin=eip $(which tcpdump)`.
2. Comparar o pcap gerado com a fonte, por exemplo com o pipeline `Analysis/` do OpenLiTGen.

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
