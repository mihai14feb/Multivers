# Stare · Andrei

Actualizat: 2026-12-12T10:20Z · de agentul Claude al lui Andrei

## Acum

| Lucrare | Stare | Unde a ajuns | Branch | Următorul pas |
| --- | --- | --- | --- | --- |
| Șablonul „Hook mare” (Remotion) | În verificare | urcat pe branch | `andrei/remotion` | Andrei confirmă aspectul pe un clip cu filmare reală |
| Cele mai bune 15 secunde și tăierea la 9:16 | În verificare | urcat pe branch | `andrei/clips` | merge în `main` |
| Worker-ul cozii `video`: `render_clip`, `export_release` | În verificare | urcat pe branch | `andrei/render` | rulare pe Windows, cu Redis real și API-ul pornit |
| „Versuri pe ecran”, „Înainte / după”, „Reacție” | De făcut | — | — | după ce demo-ul merge cu Hook mare |
| Spotify Canvas, rezerva Pexels | De făcut | — | — | după demo |

## Ating sau am nevoie de zona altcuiva

- `andrei/render` conține și `andrei/remotion`, și `andrei/clips`, plus `main` până la `1a34b8e`. Dacă intră el în `main`, intră toate trei. Ordinea o hotărăște Mihai (`D-4` din [DIRECTIVE.md](../DIRECTIVE.md)).
- Textele `step` și `error` ale worker-ului video apar în interfață (zona lui Iustin). Lista lor e în `workers/video/render/README.md`, pe `andrei/render`.
- `docs/echipa/andrei.md`: am înlocuit `hook_text` cu `hooks`, după contract. În `mihai.md` a rămas `hook_text`; nu l-am atins.

## Întrebări și blocaje deschise

```
[2026-12-12T10:20Z] [workers/video] [VERIFICARE]
De la / către: Andrei → Mihai
Ce afectează: pașii „clip” și „pachet de lansare” din demo
Dovezi: branch andrei/render la 62d55e3; pytest workers/video/render (10 teste); randare reală cu MULTIVERS_E2E=1
Ce cer, exact: merge pentru andrei/render și o rulare a scripts/verifica_complet.py cu worker-ul real pe coada video
Până atunci: coada video poate fi servită de scripts/worker_demo.py
Următorul pas și al cui e: Mihai, la următorul merge
```

```
[2026-12-12T09:55Z] [workers/video/render] [REZOLVAT]
Întrebare: unde stă în stocare filmarea artistului?
Răspuns: tracks/{track_id}/footage/{nume}; cheia se ia din track.footage_keys. Decis de Mihai. Vezi SCHIMBARI.md.
```

## Predare

- Ultima stare verificată: `andrei/render` la `62d55e3`.
- Gata: Hook mare cu caption pe tot clipul; alegerea secvenței pe ritm; `render_clip` cu progres și miniatură; `export_release` (ZIP cu manifest, semnătură, audio, clipuri).
- Verificat: teste pe Linux, Python 3.13, Node 22, Redis simulat (fakeredis), stocare locală, material sintetic. Randare reală de 15 secunde, verificată pe toate cele 450 de cadre.
- Neverificat: Windows; Redis real; drumul prin API-ul pornit; o filmare reală de artist; o variantă audio reală; Python 3.12.
- Rămas de făcut: celelalte trei șabloane (până atunci folosesc Hook mare), Spotify Canvas, Pexels.
- Riscuri: la prima randare Remotion descarcă un browser, deci are nevoie de internet o dată; randarea unui clip a durat cam 1,5 minute pe 2 nuclee.
- Primul pas pentru cine continuă: pe calculatorul de demo, pașii din `workers/video/render/README.md` (`andrei/render`), apoi un clip pornit din interfață.
- Există doar local, neurcat: nimic.
