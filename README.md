# Berlin Transit

Abfahrten, Umstiege und Verkehrsmeldungen in Home Assistant für Berlin und Brandenburg. Kein API-Schlüssel erforderlich.

[![Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=StasonJatham&repository=berlin-transit&category=integration)
[![Integration hinzufügen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=berlin_transit)

1. Über den ersten Button im Marketplace installieren. Für [HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=StasonJatham&repository=berlin-transit&category=integration) alternativ dieses Repository als benutzerdefinierte Integration hinzufügen. Bei Bedarf Home Assistant neu starten.
2. Über den zweiten Button **Berlin Transit** einrichten. Beispiel für den Heimatbahnhof `S Ostkreuz`, Ziele `S Alexanderplatz, S Warschauer Straße`, Linien `S5, S7`. Bis zu vier Ziele. Präzise Stationsnamen oder neunstellige VBB-IDs verwenden. Die Suche übernimmt den ersten passenden Treffer. Zuordnung auf den Karten prüfen und über **Neu konfigurieren** ändern.
3. Dashboard neu laden und über **Karte hinzufügen** nach Berlin Transit suchen. Die drei Karten sind enthalten. Bei mehreren Bahnhöfen den jeweiligen Sensor auswählen.

```yaml
type: custom:berlin-departures
entity: sensor.berlin_transit_s_ostkreuz_berlin
```

Weitere Kartentypen sind `custom:berlin-routes` und `custom:berlin-alerts`. Den tatsächlichen Sensornamen unter Entwicklerwerkzeuge prüfen.

## Daten und Grenzen

Standardmäßig alle 90 Sekunden fragt Home Assistant den [VBB-Dienst von transport.rest](https://v6.vbb.transport.rest/) ab. Bei Fehlern wechselt jede betroffene Abfrage einzeln zur [BVG](https://www.bvg.de/). Die öffentlichen Dienste erhalten Stationsnamen bzw. IDs und die IP-Adresse. Beide Schnittstellen sind inoffiziell und können ausfallen oder sich ändern. Keine Verbindung zu BVG oder VBB als Herausgeber.

Die Tafel filtert nach Linie in beiden Richtungen. Verbindungen bleiben ungefiltert, damit Alternativen sichtbar sind. Angegeben sind Abfahrt, ggf. Verspätung in Minuten, Gleis, Umstieg und Ankunft in Berliner Zeit. „Plan“ bedeutet keine Echtzeitangabe. Der Sensor zeigt die nächste nicht ausgefallene Abfahrt als ISO-Zeit, die Attribute enthalten die Ergebnisse. Bei Ausfall beider Quellen wird kein alter Fahrplan als aktuell angezeigt.

Meldungen umfassen nur Hinweise zu abgefragten Fahrten, inklusive übermittelter Bauarbeiten und Ausfälle. Aus dem Fahrplan entfernte Züge können fehlen. Die BVG-Ersatzquelle liefert weniger Details. Für längerfristige Planung die [Bauinformationen der S-Bahn](https://sbahn.berlin/fahren/bauen-stoerung/) prüfen.

## Abfrageintervall und Schutz vor Überlastung

Unter **Einstellungen → Geräte & Dienste → Berlin Transit → Neu konfigurieren** sind 60 bis 900 Sekunden möglich. Bestehende Einträge bleiben bei 90 Sekunden. Pro Runde fällt eine Abfrage für die Tafel plus eine pro Ziel an. Bei zwei Zielen sind das im Mittel zwei Anfragen pro Minute.

[VBB transport.rest](https://v6.vbb.transport.rest/) nennt 100 Anfragen pro Minute. Pro Home-Assistant-Instanz gelten hier konservativ 30 Anfragen pro rollender Minute an transport.rest und zehn an die BVG. Für die BVG ist dies ein selbst gewähltes Budget. Stationssuche, manuelles Aktualisieren und alle Einträge teilen sich die Budgets. Andere Anwendungen auf derselben IP sind nicht erfasst.

Bei HTTP 429, 503 oder Verbindungsfehlern pausiert der betroffene Dienst für 2, 4, 8, 16 und schließlich 30 Minuten. Eine längere Retry-After-Vorgabe hat Vorrang. Die nächste reguläre Abfrage nach der Pause probiert es erneut. Erfolg setzt den Backoff zurück. Die Sperrzeiten sind flüchtig. Bei erschöpftem Budget greift die andere Quelle oder die Anzeige meldet fehlende Daten.

Pro Anbieter läuft höchstens eine Anfrage gleichzeitig. Bei ausschließlicher Auswahl numerischer S-Bahn-Linien (z. B. S3) fordert die Abfahrtstafel keine Straßenbahnen an. Die Routensuche bleibt ungefiltert. Für die Messung der HTTP-Dauer inklusive Verarbeitung der Antwort können die Debug-Protokolle der Integration aktiviert werden. Stationen und Antwortinhalte werden dabei nicht ausgegeben.

## Aktualisierungen

Stabile GitHub-Releases erscheinen über die Update-Entität des Marketplace. Optional nur diese Integration automatisch installieren (Entitäts-ID prüfen). Neue Python-Versionen benötigen in der Regel einen Neustart von Home Assistant. Die Automation löst keinen Neustart aus.

```yaml
alias: Berlin Transit automatisch aktualisieren
triggers:
  - trigger: state
    entity_id: update.berlin_transit
    to: "on"
  - trigger: time
    at: "03:30:00"
conditions:
  - condition: state
    entity_id: update.berlin_transit
    state: "on"
actions:
  - action: update.install
    target:
      entity_id: update.berlin_transit
mode: single
```

## Verbindliche Qualitätsprüfung

Alle Branch-Pushes, Pull Requests und Merge-Queue-Commits laufen durch
`Berlin Transit / verify`. Beide Prüfungen sind Pflicht. Die erste verwendet
Python 3.14.10 wie Home Assistant Core 2026.12.3, die zweite den neuesten
3.14-Patch. Bei Core-Updates die feste Python-Version mit der
`.python-version` des jeweiligen Core-Tags abgleichen. Lokal pro
Python-Version in separater Umgebung mit Node.js 24 testen:

```sh
python -m pip install -r requirements-dev.txt
bash scripts/check.sh
```

Der Check prüft Ruff-Formatierung, alle konfigurierten Ruff-Regeln,
mypy im strikten Modus, pycodestyle, pytest, JavaScript- und JSON-Syntax sowie drei Kartentests für Zeitstempel, Ausfälle und abgelaufene Daten.
Fehler im Arbeitsbranch korrigieren und erneut pushen.

Die GitHub-Regeln des Ursprungsrepositorys schützen `main` und die
Erstellung aller Tags. Es zählt der erfolgreiche GitHub-Actions-Check
für genau den Ziel-Commit. Bestehende Tags dürfen weder verschoben noch
gelöscht werden. Die Regeln gelten auch für Administratoren.

1. Version in `custom_components/berlin_transit/manifest.json` im Arbeitsbranch erhöhen.
2. Nach erfolgreicher Prüfung nach `main` übernehmen. Bei einem neuen
   Merge-Commit dessen eigenen Prüflauf abwarten.
3. Einen stabilen GitHub-Release mit der Manifestversion als Tag
   auf dem geprüften Commit veröffentlichen. Der Marketplace verwendet das
   getaggte Quellarchiv. Keine separaten Builds erforderlich.

### Protokolle und Diagnose

Unter **Einstellungen → Geräte & Dienste → Berlin Transit** die
Debug-Protokollierung aktivieren, den nächsten Abruf abwarten und
die Protokollierung zum Download wieder deaktivieren.

- **Debug** zeigt Anbieter, HTTP-Status (ohne Antwort `None`),
  Dauer inklusive Lesen und JSON-Decodierung, Fehlerklasse,
  verbleibende lokale Anfragen pro gleitender Minute und Sperrzeit.
  `skipped` bedeutet, dass keine Anfrage gesendet wurde.
- **Warnung** beim Wechsel auf BVG oder Ausfall einzelner Tafeln.
  **Info** bei Rückkehr zu VBB. Route 1 ist das erste konfigurierte
  Ziel. Den Gesamtausfall und die Erholung meldet der HA-Koordinator.
- **Diagnosedaten herunterladen** im Menü des Eintrags exportiert
  den letzten erfolgreichen Stand mit Quellen sowie die letzte
  HTTP-Anfrage je Anbieter. Anfragen und Limits gelten gemeinsam für
  alle Einträge und die Stationssuche. Die Integration exportiert keine
  Stationsnamen, Suchparameter oder Antwortinhalte. Der Export löst
  keine Netzwerkanfragen aus.
