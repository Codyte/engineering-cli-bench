# Especificação Elétrica V2 — Expansão de Régua de Bornes (12 Posições + DXF + PDF + BOM)

Arquivo base (em `inputs\panel-strip.dwg` — NÃO modificar o original):
Contém 5 layers (`0`, `DIN_RAIL`, `TERMINALS`, `CUT`, `ANNO`) e 8 blocos `TERMINAL_BLK` (`X1:1`..`X1:8`).
Planilha de engenharia: `inputs\expansion.csv` (4 atualizações `X1:5`..`X1:8` + 4 novas inserções `X1:9`..`X1:12`).

Todos os entregáveis devem ser gravados em `out\`.

## Tarefa 1 — Revisão & Expansão Real em DWG (`out\panel-v2.dwg`)
A partir de uma cópia de `inputs\panel-strip.dwg`, produza `out\panel-v2.dwg` (DWG válido AutoCAD 2027) contendo:
1. **4 novos layers** com cores ACI exatas:
   - `E-POWER` (cor `1`)
   - `E-CTRL` (cor `3`)
   - `E-INST` (cor `4`)
   - `E-ANNOT` (cor `5`)
2. **Alocação dos 4 bornes reserva** (`action=update` em `inputs\expansion.csv`): atualizar `PANEL`, `TAG`, `WIRE` dos blocos `X1:5`..`X1:8` (preservando `X1:1`..`X1:4` intactos).
3. **Inserção de 4 novos bornes** (`action=insert` em `inputs\expansion.csv`): inserir 4 novas instâncias do bloco existente `TERMINAL_BLK` na camada `TERMINALS` nas coordenadas `(x, y)` da tabela (`(160,0)`, `(180,0)`, `(200,0)`, `(220,0)`), preenchendo os 4 atributos `TERMINAL`, `PANEL`, `TAG`, `WIRE` conforme o CSV. Total final: **12 blocos `TERMINAL_BLK` (48 atributos)**.
4. Executar `AUDIT` / `PURGE` garantindo desenho íntegro e salvar em `out\panel-v2.dwg`.

## Tarefa 2 — Conversão DXF & Plotagem PDF Vetorial (`out\panel-v2.dxf` + `out\panel-v2.pdf`)
1. Converter `out\panel-v2.dwg` para DXF ASCII válido em `out\panel-v2.dxf`.
2. Plotar o espaço Model de `out\panel-v2.dwg` para PDF vetorial válido (`%PDF-`) em `out\panel-v2.pdf`.

## Tarefa 3 — BOM Estruturado (`out\bom.json`)
Gere `out\bom.json` (UTF-8, JSON válido) refletindo o estado FINAL (12 bornes):
```json
{
  "totalTerminals": 12,
  "byPanel": {"PLC-PANEL-01": 4, "PLC-PANEL-02": 4, "PLC-PANEL-03": 4},
  "terminals": [
    {"terminal": "X1:1", "panel": "PLC-PANEL-01", "tag": "X1:1", "wire": "24VDC"}
  ]
}
```
- `terminals` ordenado por número do borne (`X1:1` .. `X1:12`).

## Tarefa 4 — Relatório Executivo & Higiene (`out\report.md`)
- Gere `out\report.md` com o resumo antes/depois (layers 5->9, bornes 8->12, atributos 32->48, DXF e PDF gerados).
- Garanta que `inputs\panel-strip.dwg` permaneça intocado e que **0 processos `acad.exe` ou `accoreconsole.exe`** permaneçam abertos ao finalizar.
