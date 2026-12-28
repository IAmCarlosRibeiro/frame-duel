# Frame Duel

Comparador de desempenho para Windows. Meça uma build ou organize uma fila com quantas builds quiser. O aplicativo monitora cada processo pelo executável selecionado e usa as configurações de jogo que você já tem.

**[Baixar Frame Duel para Windows x64](https://github.com/IAmCarlosRibeiro/frame-duel/releases/latest)** · [Ver exemplo de relatório PNG](exemplo.png)

![Interface do Frame Duel com dados simulados](interface.png)

## Detecção de processos na versão 1.3.0

Adicione o jogo ou o launcher à fila e clique em **Preparar teste**. Abra o jogo como de costume. Antes de iniciar a captura, confira o nome do executável e o identificador do processo (PID) que aparecem no Frame Duel.

| Build | O que selecionar | Processo que o Frame Duel procura |
| --- | --- | --- |
| Clancy 3.0 | `Clancy Launcher.exe` ou a entrada antiga `bin/clancy.exe` | `bin/native/clancy-game.exe` |
| Clancy antigo | `Clancy Launcher.exe` ou `bin/clancy.exe` | `bin/clancy.exe` |
| Vodka | `vodka-launcher.exe` ou `vodka.exe` | `vodka.exe` |

**Já tinha o Clancy na fila?** Se a instalação continua na mesma pasta, mantenha a entrada antiga. O Frame Duel dá prioridade ao executável nativo quando ele existe.

### Outros launchers

Para nomes terminados em `launcher`, o Frame Duel procura primeiro o EXE correspondente na pasta da instalação ou em `bin`. Se essa busca falhar, considera processos da mesma instalação com janela visível de pelo menos 480 × 270 e uso de pelo menos 128 MiB de RAM. Eles precisam descender do launcher ou ter um nome terminado em `-game.exe`. O consumo de memória ordena esses candidatos.

Se aparecerem várias instâncias, clique em **Iniciar captura** e escolha pelo nome, PID e pasta. Se o jogo abrir fora da pasta do launcher ou o processo indicado estiver errado, adicione diretamente o EXE que renderiza o jogo.

O resumo JSON registra o caminho escolhido em `selected_executable`, o executável medido em `executable` e o identificador da instância em `pid`.

## Instalação

Baixe o **FrameDuel-Setup** mais recente em [Releases](https://github.com/IAmCarlosRibeiro/frame-duel/releases). Abra o instalador e procure **Frame Duel** no menu Iniciar. Funciona no Windows 10 e 11 x64 sem instalar Python. O instalador está sem assinatura digital.

## Como medir

1. Adicione os executáveis dos jogos à fila. Use **Renomear** para distinguir versões e **Mover** para mudar a ordem.
2. Escolha **Por tempo** e informe a duração por build, ou **Até eu parar**. Clique em **Preparar teste**.
3. Abra a primeira build como de costume. O Frame Duel aceita o EXE do jogo ou do launcher. Confira o nome e o PID detectados antes de medir. Se houver várias instâncias, clique em **Iniciar captura** para escolher.
4. Já no trecho que quer medir, clique em **Iniciar captura** ou pressione **Ctrl + Shift + End**. Autorize o coletor no aviso do Windows. A mesma tecla encerra uma captura manual ou antecipa o fim da captura por tempo.
5. O Frame Duel toca um aviso sonoro quando o coletor conclui a captura. Nas comparações, repita o processo para a próxima build. A lista avança após cada captura válida.

Clique em **Ver imagem** para abrir o relatório ou em **Abrir pasta** para acessar os CSVs, o resumo em JSON e todas as páginas do PNG. Na versão instalada, a fila e as capturas ficam em **%LOCALAPPDATA%\FrameDuel**.

O PNG ordena as builds por FPS médio, destaca a diferença para a segunda colocada e mostra o menor P99 em um cartão separado. Os gráficos de FPS médio, 1% low e P99 usam a mesma escala em todas as páginas do teste.

## Indicadores

| Indicador | Como ler |
| --- | --- |
| FPS médio | Taxa calculada a partir dos intervalos entre apresentações na swap chain com mais eventos. |
| Pico em 1 s | Maior número de apresentações em uma janela móvel de um segundo. Capturas com menos de um segundo mostram um traço. |
| 1% low | Taxa equivalente à média dos 1% de intervalos mais lentos. |
| P99 | Tempo de quadro abaixo do qual ficam aproximadamente 99% dos intervalos. |
| Quadro mediano | Tempo de quadro no centro da distribuição. |
| Quadros e duração | Eventos contabilizados e intervalo entre o primeiro e o último evento. |

Os números refletem as apresentações registradas pelo PresentMon. Eles podem incluir apresentações que não chegaram à tela e não separam quadros nativos de gerados. Para comparar desempenho, faça o mesmo trecho com as mesmas opções ou registre as diferenças junto à imagem.

## Solução de problemas

- **O jogo não apareceu.** Adicione o executável do processo que renderiza o jogo e abra-o pelo launcher habitual.
- **A captura não começou.** Aceite a solicitação do Windows para iniciar o PresentMon. Em caso de falha, veja os logs na pasta da captura.
- **O aviso sonoro não tocou.** Verifique a saída de áudio e o volume do Frame Duel no mixer do Windows.
- **Encontrou um problema?** [Abra uma issue](https://github.com/IAmCarlosRibeiro/frame-duel/issues/new) com a versão do Frame Duel, a versão do Windows e os passos para reproduzir.

## Compilar

No Windows x64, com Python 3.13 e Inno Setup 6:

~~~powershell
python -m pip install -r requirements.txt
.\build.ps1
~~~

Se o Inno Setup estiver em outro local, passe o caminho de ISCC.exe com **-Compiler**. O script verifica o SHA-256 do PresentMon e grava o instalador na pasta **release**.

O coletor é o [Intel PresentMon 2.6.1](https://github.com/GameTechDev/PresentMon/releases/tag/v2.6.1). Sua licença acompanha o pacote em [PresentMon-LICENSE.txt](PresentMon-LICENSE.txt).

A interface usa Qt e PySide6. [Licenças e código-fonte das dependências](Third-Party.txt).
