# SINAPI para o Editor de planta 3D

Aqui ficam os preços do SINAPI que o Editor de planta 3D usa, de todos os estados.

## Como funciona

- Todo dia de manhã a rotina "SINAPI para o editor" (aba Actions) confere se saiu um mês novo do SINAPI.
- Saiu: ela gera um arquivo de preços por estado e grava no ramo `editor`. O editor puxa sempre de lá.
- Não saiu: ela não faz nada.

## De onde vêm os números

1. Primeiro, de um zip da Caixa que você ponha aqui (veja `caixa/LEIA-ME.md`). É o caminho oficial.
2. Sem zip, das tabelas que um robô público tira do zip da Caixa todo mês (`engmiltonjose/miltonjose-sinapi`). A Caixa bloqueia os servidores do GitHub desde dezembro de 2026, por isso a rotina não baixa direto do site da Caixa.

O arquivo `editor/fonte.txt` do ramo `editor` diz de qual dos dois veio cada mês.

## Arquivos

- `scripts/atualizar.py`: a rotina.
- `scripts/caixa_para_tabelas.py`: lê o zip da Caixa (abas CSD, ISD e Analítico).
- `scripts/gerar_editor.py`: monta o arquivo de cada estado: preço de cada serviço, divisão entre mão de obra e material, horas de cada profissional e lista de materiais. Insumo sem preço no estado usa o de São Paulo, como a Caixa faz.
- `scripts/codigos.json`: os serviços que o editor usa. Esta lista é conferida automaticamente pelo CI do `erickmwc/engenharia` contra `editor/sinapi/codigos.json`.
- `scripts/proprias.json`: composições próprias, para serviços que a Caixa publica sem preço (hoje o chapim, CP01, e os quadros de distribuição de PVC de 12 e de 24 disjuntores, CP02 e CP03). Usam os coeficientes da composição do SINAPI e insumos do SINAPI que têm preço; o preço de cada estado e mês sai da tabela daquele mês. O código delas também fica em `scripts/codigos.json`.
- Os PDFs de Pernambuco foram a primeira fonte do editor e ficam aqui de registro.
