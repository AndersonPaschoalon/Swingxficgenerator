# Swing

Gerador de tráfego closed-loop baseado em modelo (Vishwanath & Vahdat), num fork do usuário:
[Swingxficgenerator](https://github.com/AndersonPaschoalon/Swingxficgenerator) (este repositório,
branch `run/basic-scenario`).

## Objetivo

Fazer o Swing rodar no cenário básico: reproduzir o tráfego de um pcap simples. Junto com Harpoon,
LiTGen (OpenLiTGen), D-ITG e iperf, ele compõe o baseline de TGs analíticos até 2019. É o épico 🧪
`tg-baselines`. Esse baseline serve de comparação para TGs mais recentes e ML-based, em particular o
Gan-Tg, o projeto "pai".

## Filosofia

"Gambiarra oriented": só o mínimo de patch para rodar. Sem refactoring.

## Material

- Documentação de referência em `Docs/` (a partir da raiz do repositório): `architecture.md`,
  `workflow.md`, `setup.md` e `basic-run.md` (cenário testado, resultados, patches e issues conhecidos).
  Ponto de entrada: o `README.md` da raiz.
- Papers do Swing: `Docs/paper/`.
- Pcaps de teste: repositório `Pcaps` (fora deste repositório).
