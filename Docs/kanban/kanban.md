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

#### ✅🧪🔐 Capturar o tráfego do Swing em pcap e instalar o gawk

**Resolvido sem `sudo` (2026-12-22).**
- O `gawk` do sistema está instalado. O `build_local.sh` remove o wrapper local quando acha o gawk do sistema.
- `SWING_CAPTURE=1` no `swing_local_basic.sh` roda o estágio 3 dentro de namespaces de usuário e de rede
  (`unshare -rn`). Ali o usuário é root de um loopback privado e pode rodar o tcpdump (`-Z root`). Esse loopback
  é configurado como Ethernet: MTU 1500, sem TSO, GSO nem GRO.
- A captura fica em `<workdir>/expt/swing.pcap`. Na seed 3335 foram 5135 pacotes, contra 5162 no trace.

A comparação com a fonte foi feita pelo pipeline `Experiments/`, adaptado do `Analysis/` do OpenLiTGen
(relatório técnico, Seção 4).

#### ✅🧪📄 Relatório técnico da refatoração do Swing e validação experimental

`Docs/technical-report/TechnicalReport.md` (com `references.bib` e `figures/`) segue o template do relatório do
OpenLiTGen. Ele documenta:
- todas as alterações, adaptações e decisões da v0.4.0.0 (Seção 3 e Apêndices A e B);
- a validação experimental passo a passo (Seção 4): 5 seeds no `lan-gateway-10s.pcap`, porta 80, com energy
  plots de bytes e pacotes por direção, como no paper, e as tabelas de tráfego e de parâmetros.

O pipeline está em `Experiments/`, copiado do `Analysis/` do OpenLiTGen e adaptado, e roda com
`Experiments/run_lgw_http.sh <pcaps>`.

**Resultados:**
- O spec e o tráfego gerado batem exatamente.
- A reextração recupera REQ, RSP, numpairs e reqthink.
- Os parâmetros de sessão não voltam, porque o cenário tem um só cliente.
- Nos energy plots, o Swing é mais rajado nas escalas finas, porque não há emulação de rede, como o próprio paper
  mostra nas Figuras 14 e 15. Nas escalas intermediárias da direção de resposta, as curvas ficam próximas.

#### ✅🧪📦 Revisar e integrar o branch run/basic-scenario

Limitações conhecidas do cenário básico:
- o driver trata uma porta/classe por execução, só TCP (o UDP é descartado no estágio 0);
- não há emulação de rede: RTT, capacidade e perda são extraídos, mas não usados, e usá-los exigiria `tc netem`/veth com root;
- a separação por sentido usa endereço MAC e fica desbalanceada em capturas de gateway;
- duas execuções simultâneas sobrescrevem os arquivos de configuração;
- pcaps com poucas sessões (http, skype) não servem.
Revisar a branch `run/basic-scenario` e fazer o merge.

---

## 🚧 Em andamento / próximo imediato

---

## 📋 Backlog

#### ⬜🧪🐛 Investigar REQ inflado em conexões sem handshake na extração

**Problema (2026-12-22):** nas conexões que já estavam abertas quando a captura começou (sem handshake no trace),
o estágio 1 registra o resto de uma resposta como um segundo REQ.

**Exemplo:** no `lan-gateway-10s.pcap`, a conexão `172.16.133.37:50361 → 209.107.209.50:80` subiu 1405 bytes e
desceu 179435. O `conninfo` registra `REQ 1404 / RSP 1438 / REQ 177997 / RSP 0`. Isso acontece duas vezes, e os
dois REQs de 177997 bytes somam 48% dos bytes de REQ extraídos. Por isso, o Swing envia cerca de 2× os bytes de
requisição do trace (relatório técnico, Seções 4.4.2 e 4.5).

**Falta decidir:**
- Se o erro vem da extração original ou do nosso `tcpdump_modern2old`. Testar com um trace no formato do tcpdump
  3.9, ou ler o `getconndata`.
- Se, sendo da extração original, corrigimos (mudaria a extração) ou só documentamos. A decisão é do Anderson.

---

## 🧊 Idea Pool

#### 🧊🧪🌐 Emular a rede (RTT, banda, perda) com veth e netem no namespace

O namespace de rede criado para a captura (`unshare -rn`) dá os privilégios para emular a rede sem root. Ideia:
- criar um par veth por host;
- aplicar com `tc netem` o RTT, a capacidade e a perda que o estágio 1 extrai;
- usar um endereço de cliente por sessão.

Isso substituiria o ModelNet num só host. Deve aproximar as escalas finas dos energy plots e recuperar os
parâmetros de sessão na reextração (relatório técnico, Seção 5).

---

## 🗒️ Notas e Observações

(nada ainda)
