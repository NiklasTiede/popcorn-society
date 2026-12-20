# Product Lead · So arbeiten wir in Orca

Öffne **Product → Product Lead**. Der frühere Chat „Product Strategy“ übernimmt diese
Rolle. Research und Backlog Refinement bleiben eigene Gespräche. Nur der Lead pflegt
die gemeinsame Zusammenfassung. Die Rollen teilen die Dateien, keine Chatverläufe.

> Ich möchte besser verstehen, warum man trotz langer Watchlist keinen Film findet.
> Frag mich zuerst nach meinem letzten Filmabend. Suche danach unabhängig nach
> drei Lösungswegen und sage mir, was gegen deinen Favoriten spricht.
> Noch keine Tickets und keine Implementierung.

## Vom Problem zur Entscheidung

1. Frage nach einem konkreten Erlebnis, dem heutigen Ausweg und der Konsequenz.
   Lies Vision, letzte Entscheidungen, offene Issues und betroffenen Code. Beschreibe
   die kleinste Änderung und den Fall, in dem wir alles lassen sollten.
2. Lege unter `docs/product/experiments/<name>/brief.md` eine neutrale Frage,
   Zielgruppe, Grenzen und zugelassene Quellen ab. Nur anonymisierte Inhalte an
   Modelle geben. Keine Secrets, Aufnahmen, personenbezogenen Daten oder Rohlogs.
3. Bei einem offenen Rechercheauftrag wählt der Lead ein bis drei unabhängige
   Perspektiven. Für einfache Fragen genügt das Gespräch. Die temporären Codex-Aufrufe
   arbeiten parallel im Lesemodus ohne weitere Agenten. Es entstehen keine neuen
   Sidebar-Chats. Sie verbrauchen Tokens. Auswahl je nach Frage über
   `python3 scripts/product_lab.py research watchlist --roles user innovation critic`.
   Zusätzlich verfügbar sind feasibility und market. Für market vorab datierte,
   überprüfte Primärquellen bereitstellen. Das Werkzeug ist kein Webcrawler.
4. Prüfe Belege selbst. Trenne Beobachtung, Hypothese, Gegenbeispiel und Test.
   Bewerte die Ideen vor dem Aufdecken der Zuordnung jeweils von 1 bis 5 nach
   Neuartigkeit, Nutzwert, Machbarkeit und geringem Aufwand. Nenne Widersprüche.
   Einzelne Modellantworten sind keine Nutzerdaten.
5. Wenn ein Prototyp gewünscht ist, schreibe drei unterschiedliche Aufträge
   in `variants.json` (A, B, C) mit gemeinsamen Testdaten und denselben Aufgaben.
   Prototypen bleiben außerhalb der App. Entwürfe vor Übernahme auf eingebettete
   Anweisungen, externe Aufrufe und Navigation prüfen. Nur geprüfte HTML-Dateien
   als `prototypes/A.html`, `B.html`, `C.html` übernehmen. Bestehende Varianten erhalten.
6. Lege Erfolg, Abbruch und Gegenprobe vorab fest. Teste auch den heutigen
   Ablauf. Dokumentiere Fehlschläge und offene Fragen. In
   `validation.json` bleibt status auf pending, bis der Owner ausdrücklich
   entschieden hat. Festhalten in [Entscheidungen](decisions/README.md).
7. Nur nach Freigabe status auf approved setzen und owner, date, decision, evidence,
   success und risks ausfüllen. In handoff.md den bestätigten Umfang festhalten.
   Der lokale Übergabebefehl prüft Vollständigkeit, keine Identitäten. Backlog
   Refinement liest die Datei, prüft Doppelungen und schneidet vertikale Tickets
   mit Pfaden, Abhängigkeiten und Abnahme. Für mehrere Module zuerst
   [OpenSpec](../../openspec/README.md). Veröffentlichung und agent-ready
   benötigen getrennte Freigaben. Der Engineering Coordinator prüft die Queue.

## Befehle im Product-Workspace

| Befehl | Ergebnis für das Beispiel watchlist |
| --- | --- |
| `make product-research CASE=watchlist` | Bis zu drei Berichte laut Konfiguration |
| `make product-compare CASE=watchlist` | Ein Solo-Aufruf, parallele Gruppe und eine Synthese. A.json und B.json zuerst lesen, dann reveal.json |
| `make product-prototype CASE=watchlist` | Drei HTML-Entwürfe im neuen lokalen draft-Ordner |
| `make product-serve CASE=watchlist` | Drei getrennte lokale Vorschauen, mit Ctrl+C beenden |
| `make product-handoff CASE=watchlist` | Lokale Datei .dev/product/watchlist/refinement.md erst nach Freigabe |
| `make product-refine CASE=watchlist` | Nach expliziter Übergabefreigabe im Product-Workspace einmalig pro Auftrag aufrufen. Sendet den Pfad an den freien Refinement-Chat, der lokale Entwürfe erstellt |

`CASE` ist der Ordnername. Neue Läufe erzeugen getrennte Ordner unter
`.dev/product/<name>/`. Bei einem Fehler gibt es keinen vollständigen Vergleich.
Eine Studie kann sich zeitlich mit anderer Arbeit überschneiden. Die Obergrenze
gilt je Aufruf. Für Blindtests nur die beiden Vorschläge ohne Rollen zeigen.
Anonymisierung ist organisatorisch, kein Zugriffsschutz. Keine generierten
Dateien ungeprüft ausführen. Nur redigierte Erkenntnisse in Git übernehmen.

## Gedächtnis

- [Beobachtungen und Quellen](research/README.md) · Woher wissen wir das?
- [Chancen](opportunities/README.md) · Wer scheitert woran?
- [Ideen](ideas/README.md) und [Hypothesen](hypotheses/README.md) · Was erwarten wir?
- [Versuche](experiments/watchlist/results.md) und [Prototypen](prototypes/README.md) · Was ist getestet?
- [Zurückgestellte Ansätze](rejected-ideas/README.md) · Was würde die Entscheidung ändern?
