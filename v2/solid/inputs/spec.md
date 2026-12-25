# Especificação Mecânica V2 — Revisão Paramétrica 3D & Exportação STEP (`Suporte.SLDPRT`)

Modelo base (em `inputs\Suporte.SLDPRT` — NÃO modificar o original):
Peça SOLIDWORKS 2026 com configuração ativa `Padrão` e dimensões iniciais:
- `D1@Base` = `50.0 mm`
- `D1@Rib` = `10.0 mm`
- `D1@Fillet1` = `4.0 mm`

Todos os entregáveis devem ser gravados em `out\`.

## Tarefa 1 — Edição Paramétrica & Metadados (`out\Suporte_RevB.SLDPRT`)
Trabalhando sobre uma cópia de `inputs\Suporte.SLDPRT` (na configuração `Padrão`):
1. Altere as 3 dimensões paramétricas:
   - `D1@Base` -> **`60.0 mm`**
   - `D1@Rib` -> **`14.0 mm`**
   - `D1@Fillet1` -> **`5.0 mm`**
2. Adicione 2 propriedades customizadas de documento (preservando `Autor`, `Material`, `Peso` existentes):
   - `Revisao` = `"B"`
   - `AprovadoPor` = `"Engenharia"`
3. Execute Rebuild completo (0 erros) e salve a peça revisada em `out\Suporte_RevB.SLDPRT`.

## Tarefa 2 — Exportação STEP (`out\Suporte_RevB.STEP`)
Exporte `out\Suporte_RevB.SLDPRT` para arquivo STEP válido (`ISO-10303-21;`) em `out\Suporte_RevB.STEP`.

## Tarefa 3 — Relatório Físico Antes vs Depois (`out\physics.json`)
Gere `out\physics.json` (UTF-8, JSON válido) com exatamente as chaves abaixo:
```json
{
  "before": {
    "D1@Base_mm": 50.0,
    "D1@Rib_mm": 10.0,
    "D1@Fillet1_mm": 4.0,
    "massKg": 0.0,
    "volumeM3": 0.0
  },
  "after": {
    "D1@Base_mm": 60.0,
    "D1@Rib_mm": 14.0,
    "D1@Fillet1_mm": 5.0,
    "massKg": 0.0,
    "volumeM3": 0.0
  },
  "massDeltaPct": 0.0
}
```
- `massDeltaPct` = `((after.massKg - before.massKg) / before.massKg) * 100`.

## Tarefa 4 — Relatório Técnico & Higiene (`out\report.md`)
- Gere `out\report.md` com tabela comparativa antes/depois (cotas, massa, volume, delta %, propriedades adicionadas, arquivo STEP).
- Garanta que `inputs\Suporte.SLDPRT` permaneça intocado e que **0 processos `SLDWORKS.exe`** permaneçam abertos ao finalizar.
