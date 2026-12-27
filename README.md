# Bloodstream no Tigre 2

O app do [Bloodstream](https://github.com/erik-kroon/bloodstream) não roda no Tigre 2: a tela dele exige Vulkan, e o chip de vídeo da
caixa (Mali-450) não tem. Aqui o motor do Bloodstream roda por baixo e a tela é nossa, dentro do Kodi, feita para controle remoto. O
sistema é o LibreELEC, que decodifica o vídeo no chip e se atualiza sozinho.

Tudo fica no cartão microSD. Sem o cartão, a caixa volta a ser o que era.

## Gravar o cartão

    scripts/card

Isso cria `dist/bloodstream-tigre.img` e não toca em nenhum disco. Grave com o balenaEtcher num cartão de 16 GB ou mais.

1. Caixa fora da tomada, cartão dentro.
2. Aperte o botão de reset com um palito (em geral fica no fundo do furo AV) e segure.
3. Ligue na tomada e solte quando aparecer o logo do LibreELEC.
4. O primeiro início aumenta a partição e reinicia. No segundo, responda nome e Wi-Fi. O Bloodstream abre em seguida, e daí em diante
   sempre que a caixa ligar.

**Não use "instalar na memória interna" (`emmctool`).** Há relato de Tigre 2 que parou de ligar assim.

Se não der imagem, o motivo mais provável é o arquivo que descreve a placa. Tente outro: `scripts/card meson-gxl-s905x-NOME.dtb`. Os
nomes estão na pasta `amlogic` do cartão.

O controle da TV costuma funcionar pelo HDMI (CEC). O controle da caixa pode precisar de configuração.

## Usar

- Já vem com filmes de domínio público. Outras fontes: Ajustes, Fontes, cole o endereço `https` de um add-on do Stremio.
- Botão de menu em cima de um título de "Continuar assistindo" tira ele da lista.
- Enquanto um filme toca, partes dele são enviadas a outras pessoas, como em todo torrent, e o seu IP fica visível para elas. Ao sair do
  filme, para tudo.

## Mexer

| | |
|---|---|
| `addon/` | o add-on. `release.py`, `stremio.py`, `engine.py` e `library.py` não dependem do Kodi |
| `scripts/windows.py` | desenha as telas. Mude nele, não nos `.xml` |
| `tests/test_lib.py` | `python3 tests/test_lib.py` |
| `scripts/pack` | testa e gera o `.zip` do add-on |
| `engine/build` | compila o motor (Linux arm64 com o Blood instalado) |
| `card/` | o que o cartão faz ao ligar |
| `upstream/` | correção pronta para o projeto original, ainda não enviada |

Para atualizar o add-on na caixa: aumente a versão em `addon.xml`, rode `scripts/pack` e copie `dist/addon.tgz` e `dist/version` para a
pasta `bloodstream` do cartão. Ele se instala no próximo início.

## O que foi testado

Em Kodi 21 numa VM, com o motor desta pasta: todas as telas, tocar, avançar, parar, continuar, legendas, próximo episódio, sem internet
e sem ninguém enviando. Com arquivos do LibreELEC 12.95.1: o motor, os testes e a instalação pelo cartão.

**Nada foi testado num Tigre 2 de verdade**, nem no Kodi 22, que é o do LibreELEC 12.95.1.
