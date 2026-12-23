# Watchlist · Pilot vom 20. Dezember 2026

**Status offen.** Dies war ein technischer Probelauf mit synthetischen Daten.
Es gab keine Teilnehmer, keine Entscheidung und keine Freigabe zur Umsetzung.

## Ideenvergleich

Für eine zweite Meinung nur das [Bewertungsblatt](vergleich.md) zeigen.
Es enthält die zwei redigierten Vorschläge und je eine Gegenprobe.
Vorschlag 1 stammt aus dem Einzelaufruf, Vorschlag 2 aus der Synthese.

Ein Codex-Einzelaufruf und drei voneinander getrennte Codex-Aufrufe erhielten
[dieselbe Frage](brief.md). Der Einzelaufruf dauerte rund 22 Sekunden, die
drei parallelen zusammen rund 24 Sekunden. Die anschließende Synthese war ein
weiterer Aufruf. Das ist keine kontrollierte Kosten- oder Qualitätsmessung.
Keine Token-Statistik erhoben. Die Perspektiven waren Nutzungsablauf, Innovation
und Machbarkeit. Alle Antworten stimmten mit dem [Codebefund](../../research/README.md)
überein. Keine unabhängige Bestätigung eines Nutzerbedarfs.

- Der Einzelvorschlag waren bis zu drei Filme mit bekannter Laufzeit im Limit.
- Die Gruppe brachte eine getrennte Auswahlquelle, einen Zeitfilter und eine
  einzelne Empfehlung ein. Die Synthese favorisierte eine einzelne Empfehlung.
- Die technische Gegenprobe war nützlich. Filtern nur auf den geladenen Seiten
  kann passende Filme verbergen. Es ist offen, ob zusätzliche Agenten bei
  anderen Aufgaben bessere Vorschläge liefern. Die Ergebnisse dieses ersten
  Laufs waren dem Koordinator bereits bekannt, daher keine blinde Bewertung.

## Drei klickbare Entwürfe

Die Aufträge in [variants.json](variants.json) nutzten dieselben sieben
Beispielfilme. Die Varianten entstanden in drei parallelen Codex-Aufrufen.
Die Entwürfe wurden geprüft, formatiert und bei B die Restzeitbegründung berichtigt.
Auf kleinen Bildschirmen zeigt B drei kompakte Karten untereinander.
Die geprüften HTML-Dateien lassen sich lokal im Browser öffnen.

| Variante | Idee | Gegenargument |
| --- | --- | --- |
| [A](prototypes/A.html) | Alle passenden Filme, kurze zuerst | Vergleich kostet Zeit bei langen Listen |
| [B](prototypes/B.html) | Drei Poster mit Begründung | Der passende Titel kann auf Seite zwei liegen |
| [C](prototypes/C.html) | Ein Vorschlag zum Wechseln | Wenig Kontrolle, wiederholtes Weiterklicken |

`node scripts/test-watchlist-prototypes.cjs` lief in Chrome auf 390 und 1366 px
Breite. Getestet wurden Auswahl bei 90 und 105 Minuten, Grenzwerte,
unbekannte Dauer, Wechseln, Tastaturbestätigung, Rückkehr und Entdecken im
Leerzustand bei 60 Minuten. Keine externen Requests im Test.
Die Seiten simulieren die Auswahl. Sie messen keine Nutzung und greifen
weder auf Konten noch auf einen Streamingdienst zu.

## Nächster Test mit Menschen

Sechs freiwillige Personen. Je zwei beginnen mit A, B oder C, Varianten rotieren.
Bisherige Sortierung als Vergleich abwechselnd zuerst oder zuletzt zeigen.
Vorher längere vergleichbare Listen mit wechselnden Titeln und gleich vielen
passenden Filmen vorbereiten. Gleiche Titel in Serie verzerren die Zeiten.

„Du hast heute genau 90 Minuten. Wähle einen gespeicherten Film, den du
anschauen möchtest.“ Keine Hinweise geben. Danach „Du hast 60 Minuten.
Was würdest du jetzt tun?“ Verwechslungen mit neuen Empfehlungen notieren.

Je Durchgang anonymisiert festhalten: Reihenfolge, Zeit bis zur expliziten Wahl,
passender Titel ja/nein, Abbruch und beobachtete Schwierigkeit. Keine Wiedergabe
unterstellen. Ziel sind fünf von sechs passende Wahlen in höchstens zwei Minuten,
keine Grenzüberschreitungen und eine kürzere Medianzeit als mit der Sortierung.
Abbrüche als Misserfolg zählen. Bei Gleichstand den einfacheren Filter bevorzugen.
Bei fehlender Verfügbarkeit als Haupthürde die Anbieterfrage priorisieren.
Die kleine Stichprobe dient der Orientierung. Erst danach entscheidet der Owner.
