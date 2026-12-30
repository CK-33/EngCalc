# ADR 027 — Polimento visual do StandaloneToolView (M19d)

- **Status:** Implementado
- **Data:** 2026-12-30
- **Escopo:** `web/src/components/StandaloneToolView.jsx`, `web/src/styles.css`

## Contexto
Após conectar as 7 ferramentas de **Acesso rápido (Fase 1)** às APIs reais BT/MT no `M19c`, a aba **Resultados** exibia o objeto `result` como cards genéricos com JSON bruto e o formulário abria diretamente um `<textarea>`.

## Decisão
1. Substituído o `<textarea>` aberto por padrão por um grid compacto de inputs com rótulos em PT-BR e unidades, mantendo o toggle **`Avançado: editar JSON`** recolhido por padrão.
2. Reestruturada a aba **Resultados** sem `JSON.stringify`:
   - Faixa de KPIs principais (até 6 cards limpos com `tabular-nums`).
   - Lista horizontal de verificações (`result.verifications`) com valor, referência e badge dos 5 estados normativos.
   - Lista numerada de passos (`result.steps`).
   - Premissas e limitações em duas colunas legíveis.
   - Tabela compacta de entradas e grandezas derivadas (`inputs` / `derived`).
3. Na aba **Auditoria e relatório**, exibida a referência normativa formatada (`result.standard`) acima da tabela aberta `audit_rows`.

## Validação
- `cd web; npm run build; cd ..` executado sem erros.
