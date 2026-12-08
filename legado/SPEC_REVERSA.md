# Especificação reversa dos executáveis legados

## Conclusão e limite da análise

`legado/executables` não contém um único programa 16-bit de correção. Há três
DOS MZ de 16 bits relevantes (`p.exe`, `mbplot.exe`, `readmcs.exe`) e um grupo
de processadores NORMOS em formato LE de 32 bits (`WDIST.EXE`, `wsite.exe`,
`WSIMDATA.EXE`, `wconvert.exe`). As referências a `ARX`, correção de fundo e
normalização do espectro aparecem principalmente em `WDIST.EXE`/`wsite.exe`,
que **não são executáveis 16-bit**.

Esta nota combina a triagem estática com a leitura de um conjunto concreto de
entrada `.MOS`/`.JOB` e saída `.RES`/`.PLT`. Os valores permitem confirmar a
calibração linear do eixo e a estrutura das saídas, mas não recuperam a rotina
numérica que escolhe o ponto de dobra (`PFP`), combina os canais triangulares
ou aplica a correção geométrica/de fundo. As mensagens de `NDECKS` abaixo
também não foram ligadas a uma instrução de desvio por xref; são evidência de
mensagens compiladas, não prova isolada da condição que as emite. Esta é uma
especificação parcial: as hipóteses e lacunas estão identificadas em vez de
serem preenchidas com fórmulas presumidas.

## Fluxo operacional e identificação da execução observada

O conjunto de saída analisado identifica a execução como `Normos Dist`
(versão 1995), com um espectro usado e `TRIANG=T`. Isso é compatível com o
fluxo informado pelo usuário, `WDIST <arquivo.job` gerando `.RES`/`.PLT`;
não foi feita uma nova execução automatizada nem se verificou o hash do
executável que produziu os arquivos.

1. `.MOS` fornece os valores do espectro e `.JOB` os controla por blocos
   Fortran `&DATA` e `&PARAM`. A execução examinada leu `ND=1024` com
   `VORMAT='(1X,1F11.0)'`, aplicou o caminho triangular indicado por
   `TRIANG=.TRUE.` e gerou um espectro de saída com `NP=512`.
2. O `.RES` registra um único espectro de entrada (`Spectrum 1 used`) e o
   programa/modelo `Normos Dist`. `NSB=38` é o número de componentes da
   distribuição de campo hiperfino, não evidência de 38 iterações magnéticas
   adquiridas.
3. O `.PLT` é saída numérica de texto; `p.exe` declara suporte a `.PLT` e
   recursos gráficos. A exibição DOS por `p <arquivo.plt` foi relatada pelo
   usuário, mas não foi observada nesta análise.
4. `wsite.exe` é um processador distinto. O `.RES` examinado não demonstra
   que ele tenha sido chamado. A regra de seleção entre `wsite.exe` e
   `WDIST.EXE` descrita pelo usuário continua sem confirmação independente.

## Triagem dos executáveis

Offsets são offsets de arquivo em hexadecimal, salvo quando indicado como
relativo ao cabeçalho LE.

| Executável                                                                            | Evidência do formato/arquitetura                                                                                                                                                                                                                                                                              | Identificação e papel demonstrável                                                                                                                                            |
| ------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `p.exe`                                                                               | `MZ` em `0x00`; `e_cparhdr=0x04BD`; `CS:IP=0000:0051`; entrada em `0x4C21`, bytes `9A 00 00 59 33`. Não há assinatura `NE` no endereço estendido MZ (`e_lfanew=0x7C`).                                                                                                                                        | Editor DOS de espectros e arquivos de trabalho: strings incluem `*.MOS`, `*.JOB`, `*.RES`, `*.DAT`, `*.DTA`, `*.STA`, `&DATA`, `&PARAM`, `&END`; banner Borland em `0x3238F`. |
| `mbplot.exe`                                                                          | `MZ`; `e_cparhdr=0x046C`; `CS:IP=0000:9CD0`; entrada em `0xE390`, bytes `9A 00 00 79 2E`. O valor MZ `e_lfanew=0x8E` não aponta para `NE`.                                                                                                                                                                    | Plotador DOS; string de runtime `Turbo-C - Copyright (c) 1988 Borland Intl.` em `0x15B4`. Lê listas de espectros e escreve PLT/HPGL/PostScript.                               |
| `readmcs.exe`                                                                         | `MZ`; `e_cparhdr=0x0040`; `CS:IP=0074:0016`; entrada em `0x0B56`, bytes `B4 30 CD 21 3C 02 73 05`.                                                                                                                                                                                                            | Leitor/validador MCS; `MS Run-Time Library ... 1990` em `0x6BE8`; exige DOS 2 ou posterior no código de entrada (`AH=30h`, `INT 21h`, compara `AL` com `2`).                  |
| `WDIST.EXE`                                                                           | `MZ` aponta para `LE` em `0x28B8`. No cabeçalho LE: CPU `02 00`, 69 páginas, objeto de entrada 1, EIP `0x1A59C`; objeto 1 base `0x10000`, flags `0x2005` (32-bit). O entry mapeia para `0x2919C`: `EB 78`; o destino começa com código 32-bit (`83 E4 FC`, manipula `ESP`) e chamadas DOS de compatibilidade. | Normos Mossbauer Fit Program, versão indicada como 1995. Runtime `WATCOM C/C++32` em `0x2919D`; mensagens de entrada, folding e parâmetros em `0x38Cxx–0x3Exxx`.              |
| `wsite.exe`                                                                           | Mesmo cabeçalho LE em `0x28B8`, CPU 386, dois objetos 32-bit.                                                                                                                                                                                                                                                 | Normos Site (1995); mesmos diagnósticos de folding/VMAX de WDIST e mensagens próprias de ajuste de sítio.                                                                     |
| `WSIMDATA.EXE`                                                                        | LE em `0x28B8`, CPU 386, dois objetos 32-bit.                                                                                                                                                                                                                                                                 | Simulador; contém `simdata.for`, `simdata.res`, `simdata.job` e `default.dat`.                                                                                                |
| `wconvert.exe`                                                                        | LE em `0x2C80`, CPU 386, dois objetos 32-bit.                                                                                                                                                                                                                                                                 | Conversor. Há strings dos runtimes WATCOM C/C++16 e C/C++32; portanto, o texto “16” isolado não muda o formato LE nem prova que o código principal seja 16-bit.               |
| `TPPATCH.EXE`, `HP2XX386.EXE`, `GO32.EXE`, `dos4gw.exe`, `pminfo.exe`, `privatxm.exe` | Ferramentas auxiliares/extensores; não contêm os marcadores de fluxo de correção de JOB/ARX usados nesta análise.                                                                                                                                                                                             | Não tratados como validadores/corretores de arquivos NORMOS.                                                                                                                  |

As ocorrências textuais `NE`/`LE` dentro de outros arquivos não são, por si,
assinaturas de formato: só foram classificadas como cabeçalho estendido quando
o ponteiro MZ correspondente levou à assinatura. Em `WDIST.EXE`, os bytes
`4C 45 00 00` em `0x28B8` e os campos de objetos confirmam LE; seu código
principal é 32-bit protegido, apesar do stub/uso de serviços DOS.

Disassembly 16-bit confirmado nos pontos de entrada:

```text
p.exe      4C21: 9A 00 00 59 33   CALL FAR (ponteiro imediato; sujeito a relocação MZ)
mbplot.exe E390: 9A 00 00 79 2E   CALL FAR (ponteiro imediato; sujeito a relocação MZ)
readmcs.exe
           0B56: B4 30            MOV AH,30h
           0B58: CD 21            INT 21h
           0B5A: 3C 02            CMP AL,02h
           0B5C: 73 05            JNC +05h
```

## Arquivos, formatos e codificação

### Extensões observadas nas strings de interface

- `p.exe`: `.MOS`, `.JOB`, `.RES`, `.DAT`, `.DTA`, `.STA`, `.PLT`. A interface
  declara explicitamente `write ASCII file (*.DAT)` e `write BINARY file
(*.STA)`.
- `mbplot.exe`: `.MOS`, `.JOB`, `.RES`, `.PLT`; também oferece saída HPGL e
  PostScript. A string de escrita descreve PLT como `column format`.
- `WDIST.EXE`/`wsite.exe`: prompts de entrada/saída para `.MOS`, `.JOB`,
  `.PLT`, `.RES`. A mensagem `Spectrum file: ERROR or EOF` confirma leitura
  de espectro; as mensagens identificam ainda formatos `#`, Accuspec, Ortec,
  MCS antigo/direto, ORTEC e CANBERRA.
- `readmcs.exe`: uso literal `readmcs filename.MCS`; mensagens `MCS%2i,
MCS_ID = %8s`, `Data collected at %8s on %8s` e `CHANNEL DATA`.
- As strings demonstram nomes de extensões e opções, não que todas as versões
  aceitem qualquer combinação desses formatos.

### Representação e limites comprováveis

- `.DAT` é designado ASCII e `.STA` binário pela interface de `p.exe`.
  `mbplot.exe` chama a saída `.PLT` de formato em colunas. As strings não
  revelam largura de campo, separador, cabeçalho nem layout binário de `.STA`.
- No conjunto examinado, o cabeçalho de `.MOS` declara XML/UTF-8; os registros
  seguintes são texto numérico decimal. O `.JOB`, `.RES` e `.PLT` observados
  também são texto legível, com valores delimitados por espaços. Isso descreve
  esses arquivos concretos, não todos os formatos aceitos pelos executáveis.
- `WDIST.EXE` contém runtime Fortran com marcadores `FORMATTED`,
  `UNFORMATTED`, `RECORDTYPE`, `invalid record`, `end of file` e
  `record truncated`. Isso prova caminhos de I/O formatado e não formatado,
  mas não identifica o layout dos registros de cada extensão.
- Os literais embutidos são ASCII de 7 bits. Não há evidência suficiente nos
  executáveis para escolher CP850 versus Windows-1252 para conteúdo acima de
  ASCII, nem para afirmar que todos os arquivos sejam texto.
- Não foi provado que os números nos arquivos sejam IEEE-754, Real48 ou
  inteiros escalonados; também não foi recuperada a ordem de bytes de `.STA`
  ou de qualquer registro não formatado. Não atribuir esses tipos por causa
  do compilador/runtime.

## Validações e correções recuperáveis

### Mensagens literais relacionadas a `NDECKS`

`WDIST.EXE` contém, em `0x39EE0`, `NDECKS > 0 not allowed for # format`;
em `0x39F76`, `NDECKS > 0 not allowed for Accuspec format`; e em `0x39FAE`,
`NDECKS > 0 not allowed for Ortec format`. `wsite.exe` contém as mesmas
mensagens, deslocadas para `0x3FCC0`, `0x3FD56` e `0x3FD8E`.

Interpretação candidata: para esses três formatos, `NDECKS > 0` parece ser
rejeitado. Sem xref até a rotina que imprime cada mensagem, o predicado não
está confirmado. As strings também não permitem concluir como `NDECKS=0` ou
os demais formatos agrupam canais.

### Outros diagnósticos observados, sem fórmula demonstrada

As strings em WDIST (e cópias correspondentes em wsite) incluem:

- `Turning spectrum so that V(1) < 0` (`WDIST` perto de `0x3991B`);
- `Adding a channel so that NP is even` (`0x39949`);
- `The SIGN of VMAX may be wrong!` (`0x399B3`), `Sign of VMAX changed`
  (`0x39CF0`);
- `Error in folding: MS too small or PFP wrong` (`0x39D12`);
- `NDECKS > 0 not allowed ...` para os formatos acima;
- `Background corrected:` (`0x39653`), `Spectrum file: ERROR or EOF`
  (`0x39572`), `ERROR OR EOF IN JOB FILE` (`0x38DE3`) e
  `ERROR OR EOF IN INPUT FILE` (`0x38E13`).

Esses textos provam que existem caminhos que reportam tais estados. Eles não
provam, sozinhos, os predicados exatos, se uma correção altera sinal, ordem ou
valores, como o canal adicional é calculado, qual limiar de dobra é usado,
nem a regra de arredondamento. Também não foi demonstrado que `readmcs.exe`
corrija arquivos: suas strings provam rejeição de arquivo inválido,
inconsistência entre settings e dados e espectro não calibrado, mas não
identificam uma escrita corretiva.

## Execução concreta: entrada, processamento e saídas

Os fatos desta seção foram medidos nos arquivos do exemplo solicitado. Os
identificadores e cabeçalhos descritivos do espectro foram omitidos; os
parâmetros numéricos abaixo são mantidos por serem necessários para explicar
o formato e conferir as relações observadas.

### Entrada `.MOS` e controle `.JOB`

- O `.MOS` começa com uma declaração XML `encoding="UTF-8"` e um elemento
  `data` com `channels="0"`. O arquivo termina sem fechamento XML e contém
  **1025 registros numéricos**, apesar de `ND=1024` no `.JOB`. Cada registro
  observado é um inteiro decimal em uma linha, precedido por tabulação. O
  parser XML padrão rejeita o arquivo incompleto; portanto, o cabeçalho não
  prova que o conteúdo seja XML válido.
- O `.RES` registra `Text found in spectrum file` e reproduz o início do
  cabeçalho, mas continua até calcular e ajustar o espectro. Isso demonstra
  que esse cabeçalho textual não impediu esta execução. Não demonstra qual
  registro numérico entre os 1025 foi ignorado, nem como a rotina trata essa
  discrepância em outros arquivos.
- O bloco `&DATA` do `.JOB` contém `ND=1024`,
  `VORMAT='(1X,1F11.0)'`, `TRIANG=.TRUE.`, `ZROFIT=.F.`,
  `PLTDAT=.TRUE.`, `VMAX=-10.9166` e `NLTEXT(1)=1`. O formato Fortran
  especifica ignorar um caractere e ler um campo `F11.0`; nos registros
  examinados, o conteúdo efetivo são algarismos inteiros, sem ponto decimal.
- No bloco `&PARAM`, o modelo é uma distribuição (`IMETHOD=1`, `DISTRI=1`)
  com `NSB=38`, campo inicial `BHF=9.0 T`, incremento `DTB=0.9 T`,
  `WID=0.2895 mm/s` e `LAMBDA=2.2`. `ISOFIT` e `QUAFIT` estão verdadeiros;
  os valores iniciais são `ISO=-0.0611878` e `QUA=0.00219699`.
  `NXLS=1` e `NXLL(1)=2` configuram um subspectrum cristalino de duas linhas.
  Embora `ARXFIT=.TRUE.`, a lista final de variáveis ajustadas no `.RES`
  contém apenas `BKG`, `ISO` e `QUA`; a razão para `ARX` não aparecer não foi
  recuperada. `ISXFIT`, `WIXFIT` e `QUXFIT` são falsos.
- Após o `&END` do bloco de parâmetros, o `.JOB` contém texto de relatório.
  Esse trecho inclui qui-quadrado normalizado `1.06`, diferente do `13.6`
  impresso no `.RES` examinado. Portanto, o relatório embutido no `.JOB` é
  dado residual e não deve ser confundido com o resultado desta execução.
  Não foi confirmado por disassembly se o parser simplesmente ignora todo o
  conteúdo após o `&END`.

### Dobra e calibração recuperáveis pelo `.RES`/`.PLT`

O `.RES` reporta ponto de dobra inicial e final `1023.90109`, `NP=512`,
velocidade zero perto do canal `256.500`, `V1=-10.9166 mm/s`,
`VNP=+10.9166 mm/s` e `DELV=0.0427264 mm/s`. Estes valores satisfazem,
dentro do arredondamento impresso:

```text
DELV = (VNP - V1) / (NP - 1)
     = (10.9166 - (-10.9166)) / 511
     = 0.0427264188... mm/s
V(i) = V1 + (i - 1) * DELV, para i = 1..512
```

Os 512 pontos de eixo no `.PLT` começam em `-10.9166` e terminam em
`+10.9166`; os valores impressos têm quatro casas decimais, logo diferenças
adjacentes podem aparecer como `0.0427`. A saída tem metade dos `ND=1024`
canais declarados, compatível com processamento triangular, mas isso não
determina a correspondência exata entre canais de entrada e saída.

O ponto de dobra `1023.90109` é o valor reportado; a busca mostra uma faixa
local de canais e o mínimo encontrado. Não foi recuperada a função de
interpolação, a composição/paridade dos canais, nem como esse ponto é usado
para corrigir os dados. O `.RES` também informa efeito geométrico `-461.2`,
razão efeito/background `-0.003725` e fundo estimado `247736` contagens.
Esses resultados não bastam para concluir se ou como o efeito geométrico é
aplicado ao vetor final.

### Estrutura e conteúdo de `.RES` e `.PLT`

- `.RES` é relatório textual. Além dos dados de dobra/calibração acima, lista
  três variáveis ajustadas: `BKG` de `247736` para `247390`,
  `ISO` de `-0.0611878` para `-0.957339` e `QUA` de `0.00219699` para
  `-1.29476`; reporta 200 chamadas a `CALFUN`. O qui-quadrado normalizado
  `13.6` e desvio observado `193` desvios-padrão indicam que este ajuste
  específico não é um bom ajuste estatístico; seus parâmetros finais não
  devem ser tratados como valores de referência universal.
- `.PLT` tem 334 linhas numéricas/textuais: dois cabeçalhos, vetor do eixo
  com 512 valores, quatro vetores sem rótulo explícito de 512 valores cada,
  repetição dos dois cabeçalhos, 38 valores de `BHF` (9.0 a 42.3 T, passo
  0.9 T) e 38 valores da distribuição. Os quatro vetores de 512 pontos não
  podem ser identificados individualmente com certeza apenas pelos rótulos
  do arquivo.
- A distribuição de 38 pontos no `.PLT` soma `0.169941`; o `.RES` informa
  área total `0.1699 mm/s` (99.16% do espectro). Ela tem correlação
  `r≈0.999999998` com a coluna `P(BHF)` de 38 linhas do `.RES` após uma
  escala linear de aproximadamente `0.00152944`. Isso confirma a relação
  entre os vetores impressos, não a fórmula interna nem unidades/escalonamento
  exatos.
- Como verificação exploratória, somar pares das duas metades dos 1024
  registros e normalizar pelo fundo produz correlação `r≈0.9048` com o
  primeiro vetor de 512 valores do `.PLT`, mas não igualdade. É evidência
  compatível com combinação das duas metades, não prova de algoritmo: o
  alinhamento pela dobra, correção geométrica e normalização não foram
  determinados.

## Referência Python: calibração confirmada e guarda candidata

O eixo de velocidade é a única transformação numérica que o conjunto de saída
permite reconstruir diretamente. Os testes abaixo conferem a fórmula com os
valores reportados e um eixo curto. `validar_e_corrigir` formaliza somente a
interpretação candidata das strings de `NDECKS`; não é um algoritmo de correção
dos canais. A guarda precisa de xref/desvio ou execução controlada para ser
confirmada. O retorno sem alteração é explícito: a fórmula de dobra/correção
dos dados não foi recuperada.

```python
def eixo_velocidade(v1: float, vnp: float, npontos: int) -> list[float]:
    passo = (vnp - v1) / (npontos - 1)
    return [v1 + i * passo for i in range(npontos)]


def validar_e_corrigir(formato: str, ndecks: int, dados: list):
    mensagens = {
        "#": "NDECKS > 0 not allowed for # format",
        "Accuspec": "NDECKS > 0 not allowed for Accuspec format",
        "Ortec": "NDECKS > 0 not allowed for Ortec format",
    }
    if ndecks > 0 and formato in mensagens:
        raise ValueError(mensagens[formato])
    return dados


def test_eixo_do_exemplo():
    eixo = eixo_velocidade(-10.9166, 10.9166, 512)
    assert len(eixo) == 512
    assert abs(eixo[0] - (-10.9166)) < 1e-9
    assert abs(eixo[-1] - 10.9166) < 1e-9
    assert round(eixo[1] - eixo[0], 7) == 0.0427264


def test_eixo_curto():
    assert eixo_velocidade(-2.0, 2.0, 5) == [-2.0, -1.0, 0.0, 1.0, 2.0]


def test_guardas_extraidas_do_binario():
    casos = [
        ("#", 1, [10, 20],
         "NDECKS > 0 not allowed for # format"),
        ("Accuspec", 2, [10, 20],
         "NDECKS > 0 not allowed for Accuspec format"),
        ("Ortec", 1, [10, 20],
         "NDECKS > 0 not allowed for Ortec format"),
    ]
    for formato, ndecks, dados, esperado in casos:
        try:
            validar_e_corrigir(formato, ndecks, dados)
        except ValueError as exc:
            assert str(exc) == esperado
        else:
            raise AssertionError(f"esperava rejeição: {formato}, NDECKS={ndecks}")

    dados = [10, 20]
    assert validar_e_corrigir("#", 0, dados) is dados


test_eixo_do_exemplo()
test_eixo_curto()
test_guardas_extraidas_do_binario()
```

## O que falta para uma especificação integral

Para afirmar as fórmulas solicitadas com precisão, é necessário localizar e
decodificar as rotinas de leitura/folding em WDIST/wsite (incluindo os
fixups/relocações LE e chamadas ao runtime Fortran), estabelecer a variante
exata de cada formato de espectro e validar as transformações com arquivos de
entrada representativos. O exemplo confirma a calibração linear reportada e a
forma dos arquivos, mas não sustenta uma implementação fiel da dobra, das
correções de fundo/geometria ou da seleção `wsite`/`WDIST`. As mensagens de
`NDECKS` ainda precisam ser ligadas aos ramos de código. Não usar a função
acima como conversor/corretor de produção.

## Execução DOSBox

O DOSBox 0.74-3 chegou ao prompt `C:\>`, mas a execução não foi iniciada pela
automação. O usuário informou que executou `WDIST.EXE`; nesta análise foram
inspecionados os `.MOS`, `.JOB`, `.RES` e `.PLT` correspondentes. O relatório
confirma o caminho `Normos Dist` e os valores documentados acima. A exibição
com `p.exe` e uma chamada a `wsite.exe` não foram observadas.
