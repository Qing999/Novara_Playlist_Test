# Novara Demo-Playlist

Legale Demo-Inhalte für Aufnahmen, Store-Screenshots und Tests von Novara IPTV Player:
18 fiktive Sender mit eigenen Logos, EPG, 12 Filme und 2 Serien mit eigenen Covern.
Alle Namen sind erfunden. Videomaterial: Pixabay (pixabay.com/service/license-summary,
auch für Werbung erlaubt, keine Namensnennung nötig).

**Playlist für Novara:**

```
https://raw.githubusercontent.com/Qing999/Novara_Playlist_Test/refs/heads/main/demo/demo.m3u
```

Der EPG steht im Kopf der Playlist (`url-tvg`), alternativ:
`https://raw.githubusercontent.com/Qing999/Novara_Playlist_Test/refs/heads/main/demo/epg.xml`

## Aufbau

| Ort | Inhalt |
|---|---|
| `demo/demo.m3u` | Playlist |
| `demo/epg.xml` | Programmführer, wird jede Nacht neu erzeugt |
| `demo/logos/`, `demo/posters/` | Senderlogos und Film-/Serien-Cover |
| Releases `live`, `movie`, `series` | die Videodateien (zu groß fürs Repository) |
| `tools/` | Build-Skript, Katalog (`catalog.py`), Schriften, Testserver |

## Videos erzeugen (einmalig)

1. Kostenloses Konto auf pixabay.com anlegen, dann pixabay.com/api/docs öffnen.
   Im Abschnitt „Parameters“ steht bei `key` dein API-Key (grün hinterlegt).
2. Hier im Repository: **Settings → Secrets and variables → Actions → New repository secret**,
   Name `PIXABAY_API_KEY`, Wert = der Key.
3. **Actions → Build demo media → Run workflow.**
   Lädt die Clips, rendert Videos, Logos und Cover, legt die Releases an und
   aktualisiert `demo/`. Dauer etwa 1–2 Stunden.

Danach ist die Playlist vollständig. Bis dahin zeigt Novara Sender und Logos,
die Videos und Cover fehlen aber noch.

## Ändern

Sendernamen, Gruppen, Filmtitel und die Suchbegriffe stehen in
`tools/catalog.py`. Nach einer Änderung „Build demo media“ erneut starten.

Lokal geht es auch ohne GitHub Actions, mit Python, Pillow und ffmpeg:

```
python tools/build_demo.py fetch --pixabay-key DEIN_KEY
python tools/build_demo.py build --base http://DEINE-IP:8080 --out out
python tools/serve.py --port 8080 --dir out
```
