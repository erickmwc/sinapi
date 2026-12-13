# Preços do SINAPI para o Editor de planta 3D

Este ramo é gerado sozinho pela rotina "SINAPI para o editor" (pasta `.github/workflows` do ramo main). Não precisa mexer aqui.

- `editor/indice.js`: o mês mais novo e a lista dos estados.
- `editor/UF-AAAA-MM.js`: os preços de cada estado (capital), sem desoneração, com o que entra em cada serviço, as horas de cada profissional e a lista de materiais.
- `editor/fonte.txt`: de onde vieram os números deste mês.
- `editor/avisos.txt`: serviços que não fecharam com a tabela (vazio quando está tudo certo).

O editor lê daqui pelo endereço `https://cdn.jsdelivr.net/gh/erickmwc/sinapi@editor/editor/`.
