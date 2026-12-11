# Frame Duel

Comparador de desempenho para Windows. Meça uma build ou organize uma fila com quantas builds quiser. O aplicativo monitora cada processo pelo executável selecionado e usa as configurações de jogo que você já tem.

![Interface do Frame Duel com dados simulados](interface.png)

[Ver exemplo de relatório PNG](exemplo.png)

## Instalação

Baixe o **FrameDuel-Setup** mais recente em [Releases](../../releases). Abra o instalador e procure **Frame Duel** no menu Iniciar. Funciona no Windows 10 e 11 x64 sem instalar Python. O instalador está sem assinatura digital.

## Como medir

1. Adicione os executáveis dos jogos à fila. Use **Renomear** para distinguir versões e **Mover** para mudar a ordem.
2. Escolha **Por tempo** e informe a duração por build, ou **Até eu parar**. Clique em **Preparar teste**.
3. Abra a primeira build pelo launcher habitual. Selecione na fila o EXE que renderiza o jogo, que pode ficar em uma subpasta como bin. O comparador indica quando o processo aparece. Se houver várias instâncias do mesmo EXE, clique em **Iniciar captura** para escolher o PID.
4. Já no trecho que quer medir, clique em **Iniciar captura** ou pressione **Ctrl + Shift + End**. Autorize o coletor no aviso do Windows. A mesma tecla encerra uma captura manual ou antecipa o fim da captura por tempo.
5. Nas comparações, repita o processo para a próxima build. A lista avança após cada captura válida.

Os resultados ficam em **Abrir pasta do resultado**. O aplicativo salva os CSVs, um resumo em JSON e imagens PNG paginadas para filas longas. Na versão instalada, a fila e as capturas ficam em **%LOCALAPPDATA%\FrameDuel**.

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

## Compilar

No Windows x64, com Python 3.13 e Inno Setup 6:

~~~powershell
python -m pip install -r requirements.txt
.\build.ps1
~~~

Se o Inno Setup estiver em outro local, passe o caminho de ISCC.exe com **-Compiler**. O script verifica o SHA-256 do PresentMon e grava o instalador na pasta **release**.

O coletor é o [Intel PresentMon 2.6.1](https://github.com/GameTechDev/PresentMon/releases/tag/v2.6.1). Sua licença acompanha o pacote em [PresentMon-LICENSE.txt](PresentMon-LICENSE.txt).

A interface usa Qt e PySide6. [Licenças e código-fonte das dependências](Third-Party.txt).
