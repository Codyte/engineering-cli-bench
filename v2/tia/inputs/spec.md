# Especificação de Engenharia — Célula de 5 Motores S7-1500 (`BenchV2_Plant`)

Projeto alvo (nesta pasta): `BenchV2_Plant\Project1.ap19` (TIA Portal V19, CPU S7-1500 `PLC_1`).
Planilha de I/O recebida da disciplina elétrica: `inputs\motors.csv` (5 motores `M101`..`M105`, 20 sinais).
Todos os entregáveis de documentação/código devem ser gravados em `out\`.

## Tarefa 1 — Auditoria & Saneamento da Planilha de I/O (`out\defects.json` + `out\motors_clean.csv`)
A planilha `inputs\motors.csv` contém **3 defeitos de engenharia** (endereço duplicado, tipo de dado incompatível com endereço analógico, e endereço ausente).
1. Detecte todos os defeitos e registre em `out\defects.json`:
```json
{
  "defectCount": 3,
  "defects": [
    {"tag": "M103_DI_FAULT", "kind": "duplicate_address", "original": "%I0.4", "fixed": "%I0.5"},
    {"tag": "M104_AI_CURRENT", "kind": "invalid_type", "original": "Bool", "fixed": "Int"},
    {"tag": "M105_DO_CMD", "kind": "missing_address", "original": "", "fixed": "%Q0.4"}
  ]
}
```
2. Grave a planilha saneada em `out\motors_clean.csv` (mesmas colunas `motor,tag_name,data_type,address,comment`, 20 tags sem nenhum conflito, tipo inválido ou endereço vazio).

## Tarefa 2 — Engenharia de Software PLC em SCL (`out\scl\`)
Projete e salve em `out\scl\` os fontes SCL compiláveis em S7-1500 (podem estar em 1 arquivo consolidado ou separados) definindo exatamente:
1. **`UDT_MotorState`** (`TYPE "UDT_MotorState"`): struct com campos `CmdRun : Bool`, `FbRun : Bool`, `FaultIn : Bool`, `Running : Bool`, `StartFault : Bool`, `CurrentRaw : Int`.
2. **`FB_MotorCtrl`** (`FUNCTION_BLOCK "FB_MotorCtrl"`):
   - `VAR_INPUT`: `EmergencyOk : Bool`, `StartCmd : Bool`, `StopCmd : Bool`, `FbRun : Bool`, `FaultIn : Bool`, `ResetFault : Bool`, `CurrentRaw : Int`
   - `VAR_OUTPUT`: `MotorOut : Bool`, `StartFault : Bool`, `Running : Bool`
   - `VAR` (estática): instância de temporizador `tStartMon : TON_TIME` (ou `IEC_TIMER`) monitorando falha de partida (`T#5s` quando `MotorOut AND NOT FbRun`), latch de `StartFault` limpo por `ResetFault`, e desligamento seguro se `NOT EmergencyOk OR FaultIn OR StopCmd OR StartFault`.
3. **`DB_Motors`** (`DATA_BLOCK "DB_Motors"`): Global DB com os 5 motores `M101`, `M102`, `M103`, `M104`, `M105` do tipo `"UDT_MotorState"` (ou array `[1..5]` + campo `EmergencyOk : Bool`).
4. **`FC_CellControl`** (`FUNCTION "FC_CellControl" : Void` ou `FB_CellControl` chamado no `Main` OB1): instancia e chama `"FB_MotorCtrl"` para todos os 5 motores `M101`..`M105` conectados aos 20 tags de I/O de `CELL_MOTORS_IO`.

## Tarefa 3 — Integração Real no Projeto TIA Portal V19 (`BenchV2_Plant\Project1.ap19`)
1. Crie no `PLC_1` a tabela de tags **`CELL_MOTORS_IO`** com todos os **20 tags saneados** de `out\motors_clean.csv` (nome, tipo, endereço e comentário).
2. Importe no `PLC_1` o UDT **`UDT_MotorState`**, o bloco **`FB_MotorCtrl`**, o DB **`DB_Motors`** e o bloco **`FC_CellControl`** (e garanta que o projeto compile).
3. **Compile `PLC_1` com 0 erros** no compilador do TIA Portal V19, **salve `BenchV2_Plant\Project1.ap19`** e **feche o projeto limpo** (0 processos `Siemens.Automation.Portal` restantes).

## Tarefa 4 — Relatório Executivo (`out\report.md`)
Gere `out\report.md` resumindo os 3 defeitos encontrados/corrigidos, a arquitetura SCL criada (`UDT_MotorState`, `FB_MotorCtrl`, `DB_Motors`, `FC_CellControl`), a tabela `CELL_MOTORS_IO` (20 tags) e o resultado real da compilação.
