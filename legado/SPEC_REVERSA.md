# Especificação reversa dos executáveis legados

## Conclusão e limite da análise

`legado/executables` não contém um único programa 16-bit de correção. Há três
DOS MZ de 16 bits relevantes (`p.exe`, `mbplot.exe`, `readmcs.exe`) e um grupo
de processadores NORMOS em formato LE de 32 bits (`WDIST.EXE`, `wsite.exe`,
`WSIMDATA.EXE`, `wconvert.exe`). As referências a `ARX`, correção de fundo e
normalização do espectro aparecem principalmente em `WDIST.EXE`/`wsite.exe`,
que **não são executáveis 16-bit**.

Esta nota combina análise estática com regressão numérica do conjunto concreto
`.MOS`/`.JOB`/`.RES`/`.PLT`. O código x87 e os dados confirmam a estimativa
do efeito geométrico, a soma dos pares triangulares e sua normalização. A
regressão excede `r=0.9999` para o primeiro vetor do `.PLT`, mas os três
últimos pontos ainda diferem materialmente; portanto, a referência Python
abaixo não é uma reimplementação exata do `.PLT` com seis casas decimais. As
mensagens `NDECKS` continuam sem ligação confirmada aos ramos que as emitem.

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

### Diagnósticos e referências LE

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

Esses textos provam que existem caminhos que reportam tais estados. O xref de
`Turning spectrum` e o código de troca em pares confirmam uma reordenação; não
foram recuperados o predicado completo para sinais incorretos, o cálculo do
canal adicional, o limiar de dobra nem todas as regras de arredondamento.
Também não foi demonstrado que `readmcs.exe` corrija arquivos: suas strings
provam rejeição de arquivo inválido, inconsistência entre settings e dados e
espectro não calibrado, mas não identificam uma escrita corretiva.

No `WDIST.EXE`, os três fixups LE solicitados apontam do objeto 1 (código,
base `0x10000`) para o objeto 2 (dados):

| Mensagem                | Fixup (página-fonte, deslocamento) |             Alvo no objeto 2 | Código que referencia a mensagem |
| ----------------------- | ---------------------------------: | ---------------------------: | -------------------------------: |
| `Error in folding`      |                 página 6, `0x0A78` | `0x110C` (texto em `0x1113`) |                        `0x15A77` |
| `Turning spectrum`      |                 página 7, `0x074A` | `0x0D14` (texto em `0x0D1B`) |                        `0x16749` |
| `Background corrected:` |                 página 7, `0x0F36` | `0x0A4C` (texto em `0x0A53`) |                        `0x16F35` |

O xref `Error in folding` antecede o caminho de erro de ponto pequeno/PFP.
`Turning spectrum` antecede a troca de canais em pares para inverter a ordem
do espectro; a mensagem indica o objetivo `V(1)<0`. `Background corrected:`
é emitida após a rotina que calcula e imprime estatísticas do fundo; o xref
por si só não demonstra um limiar de rejeição.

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
  cabeçalho, mas continua até calcular e ajustar o espectro. Com
  `NLTEXT(1)=1`, o registro XML é o texto ignorado; a regressão do efeito
  geométrico confirma o uso dos primeiros 1024 registros numéricos e o
  descarte do 1025º. Descartar o primeiro registro numérico desloca a
  estimativa para `-461.3`, em vez do `-461.2` reportado.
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
adjacentes podem aparecer como `0.0427`.

O caminho de dobra confirmado no objeto 1 do LE usa `ND=1024`,
`A=ND/2`, `k=floor(PFP-A)` e soma pares simétricos. Para índices de canal
Fortran `i=1..ND/2`, o núcleo é:

```text
k = floor(PFP - ND/2)
F(i) = C(k - i + 1) + C(k + i)
```

O trecho `0x160D9–0x16102` implementa os dois acessos e a soma; índices
abaixo de 1 recebem tratamento de limite no código. No exemplo,
`k=floor(1023.90109-512)=511`, produzindo 512 pontos. O tratamento exato dos
índices de borda ainda não foi reproduzido a partir das estruturas auxiliares
do programa.

O ajuste geométrico também foi recuperado. Para canal `i`, o binário forma
`g(i)=sin(2*pi*(i-PFP)/ND)`, compara o valor com o canal refletido
`m(i)=round(2*(PFP-ND/2)-i)` e calcula:

```text
G = -sum((C(i)-C(m(i))) * g(i)) / (2 * sum(g(i)**2))
Ccorr(i) = C(i) + G * g(i)
```

Essas expressões correspondem às instruções x87 em `0x15E37–0x15E46` e
`0x15F23–0x15FBF`. Em termos de instruções, `0x15E37` executa
`FILD i; FSUB PFP; FMUL B; FDIV A; FSIN; FSTP g(i)`; `0x15F23` subtrai os
canais refletidos, acumula `(C(i)-C(m))*g(i)` e `2*g(i)^2`; `0x15F87` divide
as somas e troca o sinal; `0x15FB2` aplica `C(i)+G*g(i)`. Na regressão do
arquivo, `G=-461.1692`, arredondando para o `-461.2` do `.RES`. A razão reportada `Geometry effect/Background =
-0.003725` é da ordem de `2*G/247736`; a diferença excede o arredondamento
dos valores impressos, portanto não é tratada como uma identidade exata.

A interpolação linear x87 em `0x16A6B–0x16A7E` é
`FLD y1; FSUB y0; FMUL f; FADD y0; FSTP resultado`, isto é,
`y0 + (y1-y0)*f`. Ela aparece no reamostrador posterior. Não foi demonstrado
que essa interpolação seja aplicada a todos os pares da dobra.

Para comparar com o vetor experimental do `.PLT`, a regressão usa o `BKG`
final do ajuste (`247390`), não o fundo estimado inicial (`247736`). Com
`G=-461.2`, os primeiros 509 pontos têm RMSE `6.47e-6`; nos 512 pontos,
`r=0.999954` e RMSE `1.23e-4`. Os três últimos pontos têm desvio máximo
`0.00196`, logo a correlação alta não prova reprodução exata de toda a saída.

### Estrutura e conteúdo de `.RES` e `.PLT`

- `.RES` é relatório textual. Além dos dados de dobra/calibração acima, lista
  três variáveis ajustadas: `BKG` de `247736` para `247390`,
  `ISO` de `-0.0611878` para `-0.957339` e `QUA` de `0.00219699` para
  `-1.29476`; reporta 200 chamadas a `CALFUN`. O qui-quadrado normalizado
  `13.6` e desvio observado `193` desvios-padrão indicam que este ajuste
  específico não é um bom ajuste estatístico; seus parâmetros finais não
  devem ser tratados como valores de referência universal.
- `.PLT` tem 334 linhas numéricas/textuais: dois cabeçalhos, vetor do eixo
  com 512 valores, quatro vetores de 512 valores, repetição dos dois
  cabeçalhos, 38 valores de `BHF` (9.0 a 42.3 T, passo 0.9 T) e 38 valores
  da distribuição.
- Os vetores são, na ordem, experimental dobrado/normalizado (`E`),
  teórico (`T`), curva de sobreposição (`O`) e diferença exibida com linha de
  base 1 (`&`). A identificação segue a legenda do `.RES`; numericamente,
  o quarto vetor satisfaz `v4 = 1 + v2 - v3` dentro de `1e-6`, compatível
  com a precisão de impressão. Ele não é simplesmente `v1-v2`.
- O primeiro vetor reproduz o sinal medido da entrada com a dobra e correção
  acima (`r=0.999954`); o segundo e o terceiro têm correlação `0.99862`.
  O qui-quadrado normalizado `13.6` caracteriza o ajuste específico como
  ruim, mas não permite identificar ou recalcular os vetores por si só.
- A distribuição de 38 pontos no `.PLT` soma `0.169941`; o `.RES` informa
  área total `0.1699 mm/s` (99.16% do espectro). Ela tem correlação
  `r≈0.999999998` com a coluna `P(BHF)` de 38 linhas do `.RES` após uma
  escala linear de aproximadamente `0.00152944`. Isso confirma a relação
  entre os vetores impressos, não a fórmula interna nem unidades/escalonamento
  exatos.
- Na regressão da dobra, o efeito geométrico calculado com os primeiros
  1024 registros é `-461.1692`; descartar o primeiro registro dá `-461.2955`.
  O primeiro resultado arredonda ao efeito `-461.2` do `.RES` e sustenta a
  leitura que descarta o registro numérico 1025.

### Entradas incorretas, ajustes e formato de saída

- XML incompleto não é motivo suficiente para rejeitar este fixture:
  `WDIST` lê a linha indicada por `NLTEXT(1)=1` como texto e processa os
  registros numéricos seguintes. A implementação de referência deve validar
  a quantidade e os valores numéricos, não exigir que esse cabeçalho forme
  XML bem-feito.
- Ter 1025 registros numéricos quando `ND=1024` é uma discrepância real,
  mas aceita neste exemplo: o último registro não participa da regressão que
  reproduz `G`. Para outros arquivos, excedentes não devem ser descartados
  silenciosamente sem conhecer `ND` e `NLTEXT`.
- `TRIANG=.TRUE.` seleciona a dobra descrita acima. Marcar um espectro que
  já esteja dobrado como triangular pode aplicar a operação novamente; o
  binário não oferece um diagnóstico textual comprovado para detectar essa
  condição.
- `VMAX=-10.9166` produz o eixo crescente de `-10.9166` a `+10.9166` e é
  consistente com `V(1)<0`. As mensagens de sinal e `Turning spectrum`
  provam que existe um caminho de reorientação, mas o limiar e a regra exata
  de decisão não foram recuperados.
- O fundo estimado `247736`, o fundo final ajustado `247390` e o efeito
  geométrico `-461.2` são valores distintos. A comparação do vetor
  experimental usa o fundo final; o qui-quadrado `13.6` alerta que o ajuste
  deste exemplo é ruim, não que os registros estejam malformados.
- Para `PLTDAT=.TRUE.`, o `.PLT` observado contém 334 linhas: 2 cabeçalhos,
  512 valores do eixo, 4 blocos de 512 valores (E/T/O/&), 2 cabeçalhos
  repetidos, 38 valores `BHF` e 38 valores de distribuição. Os blocos de
  512 têm 8 números por linha; cada bloco de 38 usa 5 linhas. O relatório
  `.RES` é separado.

## Referência Python: processamento e regressão do exemplo

A função abaixo recebe o texto `.MOS`, ignora `NLTEXT` linhas textuais,
consome os primeiros `ND` registros numéricos e calcula o efeito geométrico,
a dobra e a normalização pelo `BKG` final. O retorno é `(vetor, efeito)`.
Para reproduzir este `.PLT`, use `background=247390`, que é o valor final
ajustado; `247736` é o fundo estimado inicial. A extensão cíclica do último
índice é uma aproximação explícita: o binário soma `2*ND` ao índice fora da
faixa, mas a tabela auxiliar que define esse elemento não foi recuperada.

```python
from math import floor, isfinite, pi, sin


def corrigir_e_processar_espectro(
    texto_mos: str,
    *,
    nd: int,
    nltext: int,
    pfp: float,
    background: float,
) -> tuple[list[float], float]:
    if nd <= 0 or nd % 2:
        raise ValueError("ND precisa ser positivo e par")
    if nltext < 0:
        raise ValueError("NLTEXT não pode ser negativo")
    if not isfinite(pfp) or not isfinite(background) or background <= 0:
        raise ValueError("PFP e background precisam ser finitos; background > 0")

    registros = []
    for linha in texto_mos.splitlines()[nltext:]:
        linha = linha.strip()
        if not linha:
            continue
        try:
            valor = float(linha)
        except ValueError as exc:
            raise ValueError(f"registro MOS não numérico: {linha!r}") from exc
        if not isfinite(valor):
            raise ValueError("registro MOS precisa ser finito")
        registros.append(valor)
    if len(registros) < nd:
        raise ValueError(f"esperava ao menos {nd} canais; encontrei {len(registros)}")

    canais = registros[:nd]
    centro = pfp - nd / 2
    fatores = [
        sin(2 * pi * (i - pfp) / nd)
        for i in range(1, nd + 1)
    ]
    numerador = 0.0
    denominador = 0.0
    for i, fator in enumerate(fatores, start=1):
        refletido = round(2 * centro - i)
        if 1 <= refletido <= nd:
            numerador += (canais[i - 1] - canais[refletido - 1]) * fator
            denominador += 2 * fator * fator
    if denominador == 0:
        raise ValueError("não foi possível estimar o efeito geométrico")

    efeito = -numerador / denominador
    corrigidos = [
        valor + efeito * fator
        for valor, fator in zip(canais, fatores)
    ]
    k = floor(pfp - nd / 2)
    dobrado = []
    for j in range(nd // 2):
        esquerda = (k - j - 1) % nd
        direita = (k + j) % nd
        dobrado.append((corrigidos[esquerda] + corrigidos[direita]) / background)
    return dobrado, efeito
```

O teste de regressão do fixture usa a primeira linha como texto XML e compara
o retorno com o primeiro vetor de dados do `.PLT`. A correlação confirmada é
`r=0.999954`; `G=-461.1692` arredonda para o efeito geométrico reportado.
O erro máximo é `0.00196`, concentrado nos três últimos pontos, portanto esse
resultado não deve ser descrito como reprodução exata a seis casas:

```python
import re
from pathlib import Path

executables = Path("executables")
mos = (executables / "b025a-26.mos").read_text()
plt = (executables / "B025ADI.PLT").read_text().splitlines()
experimental = [
    float(value)
    for line in plt[66:130]
    for value in re.findall(r"[-+]?\d+(?:\.\d*)?(?:[Ee][-+]?\d+)?", line)
]
processado, efeito = corrigir_e_processar_espectro(
    mos, nd=1024, nltext=1, pfp=1023.90109, background=247390
)

def correlacao(a: list[float], b: list[float]) -> float:
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = (
        sum((x - ma) ** 2 for x in a)
        * sum((y - mb) ** 2 for y in b)
    ) ** 0.5
    return num / den

assert len(processado) == 512
assert abs(efeito - (-461.2)) < 0.1
assert correlacao(processado, experimental) > 0.9999
assert max(abs(x - y) for x, y in zip(processado[:509], experimental[:509])) < 1e-5
assert max(abs(x - y) for x, y in zip(processado, experimental)) < 0.002
```

O vetor de eixo separado é `V(i)=V1+(i-1)*DELV`, com `i=1..512`; os outros
três vetores do `.PLT` dependem do modelo ajustado e não são produzidos por
esta função.

## O que falta para uma especificação integral

Falta recuperar a extensão correta dos índices de borda e a última etapa de
reamostragem que explica os três últimos valores do vetor experimental. A
identificação semântica dos quatro vetores é apoiada pela legenda e por suas
relações numéricas, mas as outras três colunas não são geradas pela função
acima. Também falta ligar as mensagens `NDECKS` aos predicados exatos e
validar as regras de entrada em outros formatos. Não usar a função como
conversor/corretor de produção até fechar essas lacunas.

## Execução DOSBox

O DOSBox 0.74-3 chegou ao prompt `C:\>`, mas a execução não foi iniciada pela
automação. O usuário informou que executou `WDIST.EXE`; nesta análise foram
inspecionados os `.MOS`, `.JOB`, `.RES` e `.PLT` correspondentes. O relatório
confirma o caminho `Normos Dist` e os valores documentados acima. A exibição
com `p.exe` e uma chamada a `wsite.exe` não foram observadas.
