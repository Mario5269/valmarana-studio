# Valmarana Studio

**Describe a song. Your own PC writes it, plays it and sings it.**

English · [Italiano](#italiano)

[![Valmarana Studio playing a song: neon light strands react to the music](docs/valmarana-studio-020-ascolto.webp)](https://www.skynetrevolution.net/software-valmarana.php)

Valmarana Studio is a free AI music studio for Windows. It generates full songs, with vocals or instrumental, on your NVIDIA graphics card with [ACE-Step 1.5](https://github.com/ace-step/ACE-Step-1.5). Songs are generated on your computer, with no subscription and no credits.

### ➜ [Download Valmarana Studio 0.2.0](https://www.skynetrevolution.net/software-valmarana.php)

The installer is on the official page, with its SHA-256 code. It has no digital signature yet, so Windows may show a SmartScreen warning.

## What it does

- **Song from an idea.** Write a sentence, or your own lyrics and style. ACE-Step's language model plans structure, tempo and key before the music is generated.
- **Two takes per request.** Where the graphics card allows it, the app measures how well the voice follows the lyrics and marks the better take.
- **Three quality levels.** Fast for trying ideas, High for finished songs, XL for the largest audio model.
- **Automatic mastering.** Every song is balanced and brought to an even loudness. Export to MP3 at 320 kbps or 24-bit WAV.
- **Extend and cover.** Make a song longer, or remake it in another style.
- **Lyrics with Ollama, if you want.** Use a model you already have.
- **A studio that moves with the music.** Audio-reactive light strands, a cover drawn from each song's key and tempo, and a full-screen mode with lyrics.

| Full screen | While it composes |
|---|---|
| ![Full-screen mode with lyrics](docs/valmarana-studio-020-schermo-intero.webp) | ![A cover being generated](docs/valmarana-studio-020-composizione.webp) |

## Requirements

- Windows x64 and an NVIDIA card with driver 580 or newer
- About 18 GB to download at first start, and at least 24 GB free
- Optional models: High quality 4.8 GB, XL quality 20 GB, 4B composer 8.4 GB

With a 12 GB card, the suggested setup is High quality with the 4B composer. On an RTX 4070 that takes about three and a half minutes for two takes of a two-and-a-half-minute song, including loading the models.

The main studio is in Italian. The quality of the songs varies: some takes come out well, others need another try.

## Build from source

Node.js 22.12 or newer is needed.

```
cd frontend && npm ci
cd ../desktop && npm ci && npm run dist
```

The installer appears in `desktop/dist`. Model weights are not in this repository: the app downloads them from their official sources.

## Credits and licenses

Valmarana Studio is developed by Luise Mario and is **derived from [Remiqora](https://github.com/inikolax/remiqora)** by Nikolay Cherkashin, released under the MIT license. Thank you for sharing it. Valmarana adds its own interface, the generation settings and fixes for ACE-Step, mastering, take scoring and the Ollama lyricist.

The code is released under the [MIT license](LICENSE). Models and other components keep their own licenses, listed in [THIRD_PARTY.md](THIRD_PARTY.md). The optional YuE2 weights are for non-commercial use only.

---

<a id="italiano"></a>

## Italiano

**Descrivi una canzone. Il tuo PC la scrive, la suona e la canta.**

Valmarana Studio è uno studio musicale AI gratuito per Windows. Crea brani completi, cantati o strumentali, sulla tua scheda NVIDIA con [ACE-Step 1.5](https://github.com/ace-step/ACE-Step-1.5). Le canzoni nascono sul tuo computer, senza abbonamenti e senza crediti.

### ➜ [Scarica Valmarana Studio 0.2.0](https://www.skynetrevolution.net/software-valmarana.php)

- **Una canzone da un'idea**, oppure da un testo e uno stile scritti da te
- **Due versioni per ogni richiesta**, con quella che canta meglio il testo segnalata quando la scheda video lo permette
- **Tre livelli di qualità**: Rapida, Alta e XL
- **Master automatico** ed esportazione in MP3 a 320 kbps o WAV a 24 bit
- **Estendi e Cover** per allungare un brano o rifarlo in un altro stile
- **Testi con Ollama**, se lo hai già sul PC
- **Uno studio al neon** che si muove a tempo, con una copertina per ogni brano

**Cosa serve:** Windows x64, scheda NVIDIA con driver 580 o più recente, circa 18 GB da scaricare al primo avvio e almeno 24 GB liberi.

**Crediti:** Valmarana Studio è sviluppato da Luise Mario e deriva da [Remiqora](https://github.com/inikolax/remiqora) di Nikolay Cherkashin, con licenza MIT.

---

Created by **Luise Mario** · [SkynetRevolution Lab](https://www.skynetrevolution.net) · [All projects](https://github.com/Mario5269)
