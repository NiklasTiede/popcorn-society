# Popcorn Society · Von der Suche zur Filmwahl

Vorschlag vom 19. Dezember 2026 auf Basis von `38036cab`. Die Reihenfolge ist eine
Produkthypothese. Es liegen hier weder ausgewertete Nutzungsdaten noch Interviews vor.
Geprüft wurden Code, API-Verträge und vorhandene Tests. Welche Funktionen im
Produktivbetrieb aktiviert sind und wie gut Nutzer damit zurechtkommen, ist offen.

**Leitfrage** · Kann ich heute in wenigen Minuten einen Film auswählen, der in
meine Zeit passt und den ich in meinem Land ansehen kann?

## Was heute funktioniert und wo die Entscheidung stocken könnte

| Situation | Vorhandene Funktion | Offene Frage |
| --- | --- | --- |
| Ich stöbere | Die [Startseite](../../frontend/src/features/home/pages/HomePage.tsx) kombiniert Empfehlungen und Tonight. Gäste können suchen, filtern und Detailseiten öffnen. | Finden Menschen mit einem konkreten Zeitlimit Tonight zwischen den Empfehlungen? |
| Ich suche gezielt | [Suche](../../frontend/src/features/search/pages/MovieSearchPage.tsx) mit Genre, Typ, Jahr und Laufzeit, auch mobil. Bei null Treffern lassen sich alle Filter gemeinsam löschen. | Welchen einzelnen Filter würden Nutzer aufgeben, um den Rest zu behalten? |
| Ich prüfe einen Film | Details mit Trailer, ähnlichen Filmen, Teilen, Bewertungen und Kommentaren. Der [Concierge](../movie-concierge.md#regional-streaming-availability) kennt regionale Anbieter. | Finden Nutzer die Anbieter auch ohne Chat oder Mikrofon? Auf der Detailseite fehlt ein direkter Einstieg. |
| Ich komme wieder | [Watchlist](../../frontend/src/features/engagement/watchlist/pages/WatchlistPage.tsx) mit Sortierung, Raster und Liste. Dazu persönliche Bewertungen und Statistiken. | Die aktuelle Auswahl nutzt gespeicherte Filme als Geschmackssignal und [schließt sie aus](../../src/main/java/app/popcornsociety/recommendation/internal/tonight/WatchlistTonight.java#L208-L218). Wie oft möchten Nutzer gerade diese Filme sehen? |
| Ich brauche Hilfe | Text und Sprache unterstützen Rückfragen, Navigation, persönliche Aktionen und Rückgängig. [Tests](../../frontend/e2e/concierge-voice.spec.ts) decken unter anderem verweigerten Mikrofonzugriff ab. | Spart Sprache bei dieser Aufgabe wirklich Zeit? Bleibt eine Auswahl beim Wechsel zwischen Chat und App verständlich? |
| Wir entscheiden gemeinsam | Ein einzelner Titel lässt sich teilen. Kommentare und Bewertungen geben Kontext. | Ist die Einigung in der Gruppe ein häufigeres Problem als die Verfügbarkeit? |

## Reihenfolge und Entscheidungskriterien

Priorisiert nach Nähe zur Filmwahl, erreichbarer Nutzergruppe, vorhandenem Code und
Risiko. Aufwand ist relativ. Die Schwellen unten sind vorab vorgeschlagene Kriterien
für kleine Tests, keine gemessenen Erfolgsquoten oder statistischen Nachweise.

### 1 · Jetzt testen — Einen Film aus meiner Liste wählen (mittel)

Für Menschen mit vielen gespeicherten Titeln. Die Watchlist erhält zwei eindeutige
Aktionen, „Aus meiner Liste wählen“ und „Ähnliche Filme entdecken“. Die zweite
behält die heutige Logik. Die erste liefert bis zu drei gespeicherte Filme aus der
gesamten eigenen Liste, mit Laufzeit und einem konkreten Grund wie „Passt in deine
90 Minuten“. Ein hartes Zeitlimit schließt unbekannte Laufzeiten aus. Bei nur einem
Treffer reicht einer. Keine stillen Ergänzungen aus dem Katalog.

- **Vergleich** · Ein einfacher Laufzeitfilter in der Liste könnte genauso gut helfen.
  Erst diesen mit einer Dreierauswahl und der heutigen Sortierung vergleichen.
- **Versuch** · Sechs Personen mit längeren Listen bekommen gleichwertige, wechselnde
  Aufgaben mit 90 oder 120 Minuten Zeitbudget. Reihenfolge wechseln. Zunächst ohne
  Hinweis auf einen Button beobachten. Bei gleicher Erfolgsquote und ähnlicher Zeit
  den einfacheren Filter wählen.
- **Weiter, wenn** mindestens fünf von sechs Personen in zwei Minuten selbständig
  einen passenden gespeicherten Titel wählen und die typische Zeit gegenüber heute
  sinkt. Andernfalls beobachten, ob der Einstieg, die Auswahl oder fehlende
  Streaming-Informationen blockieren.
- **Grenzen** · Keine automatische Bewertung, kein Entfernen beim Öffnen und kein
  „gesehen“ aus einem gespeicherten Titel ableiten. Kein neues Geschmacksmodell.

### 2 · Parallel Machbarkeit prüfen — Wo läuft der Film? (mittel)

Für Gäste und Mitglieder. Auf der Filmseite auf Wunsch das Land und Angebote
zeigen. Abo, kostenlos, mit Werbung, Leihe und Kauf eindeutig trennen. Die
[vorhandene Kataloglogik](../../src/main/java/app/popcornsociety/catalog/internal/enrichment/CatalogMovieWatchProviders.java)
und Länderauswahl des Concierge nutzen. Quelle JustWatch via TMDB und
Abrufzeit zeigen. Ein Fehler oder eine fehlende Zuordnung ist kein Beleg für
fehlende Angebote. Kein Preisversprechen, Direktstart oder Anbieterfilter im Feed.

- **Vorab** · Bei 20 typischen Titeln aus verschiedenen Jahrgängen für CH und DE
  prüfen, wie oft die Zuordnung gelingt. Gültige Antworten ohne Angebote separat
  ausweisen. Bei weniger als 16 gültigen Antworten pro Land zuerst die Lücken klären.
- **Vergleich** · Eine vorformulierte Concierge-Frage gegen die direkte Anzeige
  testen. Mindestens fünf von sechs Personen sollen für einen konkreten Titel in
  30 Sekunden korrekt erkennen, ob sie extra zahlen müssten. Bei gleich gutem
  Ergebnis die günstigere Variante nehmen. Falls Verfügbarkeit schon bei Versuch 1
  die häufigste Hürde ist, diese Arbeit vorziehen.

### 3 · Danach — Eine erfolglose Suche retten (klein)

Bei null Treffern aktive Filter einzeln entfernbar machen. Suchbegriff und alle
übrigen Grenzen behalten. Ohne Filter die Eingabe direkt zum Bearbeiten anbieten.
Keine heimliche Lockerung. Zuerst mit einem zu engen Jahresbereich testen.
Gegen „Alle Filter löschen“ vergleichen. Messen, wie viele Personen in zwei
weiteren Aktionen einen passenden Titel öffnen. Bei überwiegend fehlenden Titeln
stattdessen die Katalogabdeckung untersuchen.

### 4 · Nur nach Bedarf — Gesehen und gespeichert trennen (mittel bis groß)

An fünf konkreten Filmabenden erfragen, was nach dem Anschauen mit einem
gespeicherten Film passiert. Einfaches Entfernen mit einem privaten, rückgängig
machbaren „Gesehen“ vergleichen. Erst bei wiederkehrendem Bedarf einen eigenen
Status spezifizieren. Bestehende Listeneinträge und Bewertungen nicht automatisch
umdeuten. Sichtbarkeit, Löschung und Auswirkungen auf Empfehlungen vorab klären.

### 5 · Experiment — Gemeinsamer Filmabend (zunächst klein)

Drei Paare oder Gruppen vergleichen das Teilen einzelner Links mit einer
privaten Auswahl aus drei Filmen in einem klickbaren Prototyp. Zeit bis zur
Einigung, Abbrüche und unerwünschte Offenlegung beobachten. Nur weiterverfolgen,
wenn mindestens zwei Gruppen schneller entscheiden und die Auswahl erneut
nutzen würden. Vor echten Freigaben Ablauf, Widerruf und Sichtbarkeit klären.
Keine ganze Watchlist veröffentlichen, kein Freundesnetzwerk aufbauen.

## Wie wir Erfolg prüfen

Primär zählt der Anteil der Aufgaben, bei denen eine Person innerhalb von zwei
Minuten ausdrücklich einen passenden Film wählt. Auch Abbrüche zählen im Nenner.
Zusätzlich Zeit bis zur Wahl, Einhaltung des Limits und korrekte Interpretation
der Angebote erfassen. Gäste und wiederkehrende Personen getrennt betrachten.
Eine tatsächliche Wiedergabe lässt sich daraus nicht ableiten.

Die [bestehenden Ereignisse](../../src/main/java/app/popcornsociety/recommendation/api/DiscoveryEventType.java)
erfassen unter anderem Öffnen, Speichern und Bewerten. Keines belegt eine
Filmwahl. Zunächst moderiert testen und anonymisiert notieren. Für spätere
Produktmessung eine ausdrückliche Auswahl und den Startpunkt definieren. Keine
Suchtexte, Sprachaufnahmen oder persönlichen Listen zur Messung speichern.

## Erster Umsetzungsschnitt nach Freigabe

1. In Product Strategy den Vergleich aus Schritt 1 mit einem Wegwerfprototyp
   durchführen. Parallel kann Research die Datenabdeckung aus Schritt 2 prüfen.
2. Bei Erfolg den Vertrag in [OpenSpec](../../openspec/README.md) festhalten.
   Engagement liefert die eigenen gespeicherten Titel. Recommendation entscheidet
   über die Auswahl. Der bestehende Entdeckungsmodus bleibt kompatibel.
3. Nach Vertragsklärung Java-Auswahl und React-Interaktion mit Testdaten parallel
   bearbeiten. Eine dritte Aufgabe prüft getrennt die Anbieterdaten. Für generierten
   Client und API-Spezifikation eine einzige verantwortliche Person festlegen.
4. Gegen eine echte isolierte Umgebung prüfen. Ein passender Film liegt erst
   auf Seite zwei, ein fremdes Konto hat andere Titel. Zusätzlich leere Liste,
   null passende Filme, unbekannte Laufzeit und Wiederholung nach Fehler testen.
   Mobil untereinander, am Desktop nebeneinander. Per Tastatur bedienbar,
   Ergebnisse ankündigen, Fokus und Auswahl bei Rückkehr erhalten.
5. Erst nach Freigabe einzelne [Tickets](ticket.md) anlegen und nach Abhängigkeiten
   einplanen. Die [Entscheidungshistorie](decisions/README.md) bleibt tatsächlichen
   Beschlüssen vorbehalten.

## Bewusst zurückgestellt

Weitere Karussells, zusätzliche Statistiken, größere Sprachfunktionen und
soziale Feeds warten auf einen konkreten Nutzennachweis. Bestehende Funktionen
behalten. Den Concierge als zweiten Zugang zu denselben Ergebnissen testen.

[Entdeckung](features/movie-discovery/) · [Bibliothek](features/personal-library/) ·
[Concierge](features/concierge/) · [Teilen](features/social/) ·
[Filmabend](features/movie-nights/) · [Technische Concierge-Roadmap](../movie-concierge-roadmap.md)
