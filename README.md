# Bloodstream no Tigre 2

O app do [Bloodstream](https://github.com/erik-kroon/bloodstream) não roda no Tigre 2: a tela dele exige Vulkan, e o chip de vídeo da
caixa (Mali-450) não tem. Aqui o motor do Bloodstream roda por baixo e a tela é nossa, dentro do Kodi, feita para controle remoto. O
sistema é o LibreELEC. É um projeto à parte, sem ligação com os autores do Bloodstream.

**Ainda não foi testado num Tigre 2 de verdade.** Veja o fim desta página.

## Gravar o cartão

No macOS:

    scripts/card

Isso cria `dist/bloodstream-tigre.img` e não toca em nenhum disco. Grave com o balenaEtcher num cartão de 16 GB ou mais.

## Primeiro início

1. Tire a caixa da tomada e ponha o cartão. Ligue o HDMI.
2. Ache o botão de reset: em geral fica no fundo do furo AV (o do fone), ou num furinho embaixo da caixa. Aperte com um palito, de leve,
   até sentir o clique, e segure.
3. Com o botão apertado, ligue na tomada. Conte até 7 e solte.
4. Aparece o logo do LibreELEC. Ele aumenta a partição e reinicia sozinho: não desligue.
5. Responda nome e Wi-Fi. O Bloodstream abre em seguida, e daí em diante sempre que a caixa ligar. O botão não é mais preciso.

**O que o reset faz:** ele não apaga o Android. Grava na caixa a ordem de início: cartão, depois USB, depois o sistema de fábrica. Sem o
cartão, a caixa abre o Android de sempre.

**Não use "instalar na memória interna" (`emmctool`).** Há [relato de Tigre 2 que parou de ligar](https://forum.armbian.com/topic/30928-need-help-with-tigre-2-tv-box-amlogic-s905x-bricked-after-installing-armbian/)
depois de uma instalação interna.

## Se não der certo

| O que acontece | O que fazer |
|---|---|
| Abre o Android | O botão não pegou. Repita segurando 5 segundos, depois 10. O tempo muda de caixa para caixa |
| Abre o Android sempre | Com a depuração USB ligada no Android: `adb connect IP-DA-CAIXA` e `adb reboot update`, com o cartão dentro |
| Tela preta, ou o logo e mais nada | Outro arquivo de placa. No computador, abra `uEnv.ini` no cartão e troque o nome em `dtb_name`. Tente, nesta ordem, os de baixo |
| Tudo falhou | Tire o cartão: a caixa volta ao Android |

Arquivos de placa: `meson-gxl-s905x-p212.dtb` (o que já vem), `meson-gxl-s905w-p281.dtb` (chip S905W),
`meson-gxlx-s905l-p271.dtb` (chip S905L), `meson-gxl-s905x-nexbox-a95x.dtb`. O nome do chip aparece no Android com o app CPU-Z.

O controle da TV costuma funcionar pelo HDMI (CEC). O da caixa pode precisar de configuração. Um teclado USB sempre serve.

## Usar

- Já vem com filmes de domínio público. Outras fontes: Ajustes, Fontes, cole o endereço `https` de um add-on do Stremio.
- Botão de menu em cima de um título de "Continuar assistindo" tira ele da lista.
- Enquanto um filme chega, partes dele são enviadas a outras pessoas, como em todo torrent, e o seu IP fica visível para elas. Quando o
  arquivo está completo, ou ao sair do filme, para tudo.

## Atualizações

O LibreELEC e o Bloodstream se atualizam sozinhos. A caixa procura versões novas do Bloodstream em `repo/`, neste repositório, e confere
o SHA-256 antes de instalar. Quem pode escrever aqui pode, portanto, rodar programas na caixa.

Para lançar uma versão: aumente o número em `addon/script.bloodstream/addon.xml`, rode `scripts/release`, faça commit e push.

## Mexer

| | |
|---|---|
| `addon/` | o add-on. `release.py`, `stremio.py`, `engine.py` e `library.py` não dependem do Kodi |
| `scripts/windows.py` | desenha as telas. Mude nele, não nos `.xml` |
| `tests/test_lib.py` | `python3 tests/test_lib.py` |
| `scripts/pack` | testa e gera o `.zip` do add-on |
| `scripts/release` | prepara `repo/`, de onde as caixas se atualizam |
| `engine/build` | compila o motor (Linux arm64 com o Blood instalado) |
| `card/` | o que o cartão faz ao ligar |

## O que foi testado

Em Kodi 21 numa VM, com o motor desta pasta: todas as telas, tocar, avançar, parar, continuar, legendas, próximo episódio, sem internet
e sem ninguém enviando. Com arquivos do LibreELEC 12.95.1: o motor, os testes e a instalação pelo cartão.

Falta testar: um Tigre 2 de verdade, e o Kodi 22, que é o do LibreELEC 12.95.1.

Licença MIT.
