# 032 — Memória de cálculo imprimível M21b

## Decisão

A bancada web gera uma memória de cálculo como HTML5 autocontido, rastreável aos dados de projeto e aos mapas de resultados M14–M16 disponíveis no navegador. O documento reúne metadados, agregação de barramentos, dimensionamento e queda de tensão, verificações de segurança, cenários salvos e limitações. Campos ausentes permanecem como “—” ou são identificados como não verificados; a exportação não completa dados normativos.

O HTML usa `@page { size: A4; margin: 16mm 14mm; }` e uma folha de estilos `@media print`, com botão de impressão oculto na página impressa. O navegador pode imprimir ou salvar diretamente em PDF. Essa abordagem evita dependências nativas de geração de PDF no Windows e mantém o arquivo HTML portátil para consulta posterior.
