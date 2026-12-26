<p align="center">
  <img src="custom_components/berlin_transit/brand/icon.png" width="128" height="128" alt="Berlin Transit – S-Bahn und Fernsehturm">
</p>

# Berlin Transit für Home Assistant

**Wann fährt die nächste Bahn, wo muss ich umsteigen und gibt es Störungen?** Berlin Transit zeigt Abfahrten, Verbindungen und Verkehrsmeldungen in Berlin und Brandenburg direkt im Home-Assistant-Dashboard. Die Integration nutzt öffentliche VBB- und BVG-Fahrplandaten. Du brauchst keinen API-Schlüssel.

[![GitHub Release](https://img.shields.io/github/v/release/StasonJatham/berlin-transit)](https://github.com/StasonJatham/berlin-transit/releases/latest)
[![Qualitätsprüfung](https://github.com/StasonJatham/berlin-transit/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/StasonJatham/berlin-transit/actions/workflows/verify.yml)

## Schnellstart

**1. Installieren** · Öffne das Repository im Marketplace oder in HACS, lade Berlin Transit herunter und starte Home Assistant Core neu.

[![Im Marketplace öffnen](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=StasonJatham&repository=berlin-transit&category=integration)
[![In HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=StasonJatham&repository=berlin-transit&category=integration)

**2. Integration hinzufügen** · Der folgende Button öffnet die Einrichtung in deiner Instanz.

[![Berlin Transit zu Home Assistant hinzufügen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=berlin_transit)

| Einstellung | Beispiel | Hinweis |
|---|---|---|
| Heimatbahnhof | `S Ostkreuz` | Stationsname oder neunstellige VBB-ID |
| Ziele | `S Alexanderplatz, S Warschauer Straße` | Bis zu vier, durch Kommas getrennt |
| Linien | `S5, S7` | Filter für die Abfahrtstafel |
| Intervall | `90` | 60 bis 900 Sekunden |

Die Suche übernimmt den ersten passenden Treffer. Prüfe die Stationsnamen auf den Karten. Über **Einstellungen → Geräte & Dienste → Berlin Transit → Neu konfigurieren** kannst du sie ändern.

**3. Karten einfügen** · Dashboard neu laden, **Bearbeiten → Karte hinzufügen** öffnen und nach **Berlin Transit** suchen. Alle sechs Lovelace-Karten sind enthalten und teilen sich einen Sensor.

| Karte | Anzeige |
|---|---|
| Ziele auf einen Blick | Nächste Abfahrt und Ankunft je Ziel mit Umstiegspuffer |
| Abfahrtsmatrix | Ankunftszeiten mehrerer Ziele je Startfahrt vergleichen |
| Strecken im Vergleich | Zeitlinie je Ziel mit Gleisen und Umstiegszeiten |
| Abfahrten | Nächste sechs Fahrten mit Richtung, Gleis, Verspätung und Ausfall |
| Verbindungen | Bis zu drei Fahrten je Ziel mit Zeitlinie, Gleisen, Umstiegen und Zwischenhalten |
| Verkehrsmeldungen | Meldungen zu den abgefragten Fahrten, einschließlich gemeldeter Ausfälle und Bauarbeiten |

**Linienauswahl** · Home Assistant speichert das Linienverzeichnis lokal je Haltestellen-ID (maximal 64 Haltestellen). Nach 24 Stunden wird es beim nächsten Aufruf aktualisiert. Bei Ausfall ergänzen bis zu sieben Tage alte Verzeichnisse die aktuellen Abfahrten. Teilantworten ersetzen keine vollständige Liste. Neue Haltestellen benötigen weiterhin eine erfolgreiche Suche. Fahrzeiten und Störungen bleiben live.

**Strecke ändern** · Unter **Einstellungen → Geräte & Dienste → Berlin Transit** am Eintrag das **Zahnrad** wählen und das Ziel direkt überschreiben. Bei unverändertem Start bleiben Linien und Intervall erhalten. Zum Anpassen **Linien oder Intervall ändern** aktivieren. Der vollständige Dialog bleibt über **⋮ → Neu konfigurieren** erreichbar. Start und bis zu vier Ziele einzeln eingeben. Bei mehreren Treffern die passende Haltestelle auswählen. Anschließend die gewünschten Linien für die Abfahrtstafel auswählen oder die Auswahl für alle Linien leer lassen. Der Filter betrifft die Routensuche nicht. Unter **Erweiterte Einstellungen** lässt sich das Intervall ändern. Erst der letzte Schritt speichert die Änderungen für alle Karten des Sensors. Beim Wechsel der Starthaltestelle den Filter neu wählen. Die bisherige Auswahl bleibt bei unverändertem Start auch bei unvollständigen Anbieterdaten erhalten. Fehlt das Linienverzeichnis, nutzt die Auswahl alle gemeldeten Abfahrten. Seltene Linien können dabei fehlen. **Linien erneut laden** aktivieren und mit **OK** bestätigen, um vor dem Speichern erneut zu suchen. Die Entitäts-ID bleibt bei Startwechseln stabil. Nach dem Update auf 1.6.5 Home Assistant einmal neu starten.

Die drei kompakten Karten öffnen per Tipp auf das Ziel oder die Ankunft die Verbindungsdetails. Sie folgen dem hellen oder dunklen Design von Home Assistant und aktualisieren sich über den gemeinsamen Sensor ohne zusätzliche API-Anfragen.

<details>
<summary>YAML für alle sechs Karten</summary>

Ersetze die Beispiel-Entität durch die Sensor-ID aus deiner Installation.

```yaml
type: vertical-stack
cards:
  - type: custom:berlin-overview
    entity: sensor.berlin_transit_s_ostkreuz_berlin
  - type: custom:berlin-matrix
    entity: sensor.berlin_transit_s_ostkreuz_berlin
  - type: custom:berlin-compare
    entity: sensor.berlin_transit_s_ostkreuz_berlin
  - type: custom:berlin-departures
    entity: sensor.berlin_transit_s_ostkreuz_berlin
  - type: custom:berlin-routes
    entity: sensor.berlin_transit_s_ostkreuz_berlin
  - type: custom:berlin-alerts
    entity: sensor.berlin_transit_s_ostkreuz_berlin
```

</details>

## Verbindungen lesen

Die nächste Fahrt je Ziel ist aufgeklappt. Tippe auf eine alternative Abfahrt oder auf die Zwischenhalte einer Linie. Der Countdown bis zur Abfahrt läuft lokal im Minutentakt. Er berücksichtigt deinen Weg zum Startbahnhof nicht.

**Beispiel** · Ankunft 08:33 auf Gleis 5, Weiterfahrt 08:36 auf Gleis 12. Von drei Minuten Umstiegszeit bleiben bei zwei Minuten angegebenem Fußweg **eine Minute Puffer**. Die Karte rechnet mit den gemeldeten Zeiten, ersatzweise mit dem Fahrplan. Bis zwei Minuten Puffer gilt der Umstieg als knapp. Ohne Gehzeit wird kein Puffer geschätzt und bis vier Minuten Umstiegszeit erscheint ein Hinweis. Negative Reserven oder vom Anbieter als unerreichbar markierte Anschlüsse werden hervorgehoben. Die Einschätzung garantiert keinen Anschluss.

Der VBB liefert Zwischenhalte im selben Abruf. Bei der BVG-Ersatzquelle fehlen häufig Zwischenhalte und Gehzeiten. Änderungen am Gleis, entfallene Halte, Ausfälle und Ersatzverkehr erscheinen, soweit vom Anbieter gemeldet.

**Offene Dashboards** · Fahrplanänderungen kommen vom HA-Sensor. Ab 1.3.0 lädt das Widget bei Änderungen von `update.berlin_transit` die neue Kartendarstellung aus Home Assistant nach. Keine weiteren Fahrplanabfragen. Beim ersten Wechsel von einer älteren Karte oder bei umbenannter Update-Entität das Dashboard neu laden. Neue Python-Funktionen brauchen weiterhin einen Core-Neustart.

## Wenn eine Karte einen Fehler zeigt

- **Konfigurationsfehler auf allen Karten** · Prüfe zuerst, ob der Sensor aktuelle Daten hat. Lade die Seite nach dem Core-Neustart vollständig neu. Falls der Browser das Kartenmodul weiterhin nicht lädt, füge unter **Einstellungen → Dashboards → Ressourcen** im erweiterten Modus einmalig `/berlin_transit/cards.js?lovelace=1` als JavaScript-Modul hinzu. Reload genügt.
- **Keine aktuellen Fahrplandaten** · Prüfe die Sensor-ID, den letzten Abruf und die Verbindung zu Home Assistant. Die Karten blenden veraltete Daten aus.
- **Ersatzquelle** · Die BVG liefert die betroffenen Daten, solange der primäre Dienst ausfällt. Einzelne Meldungen können fehlen.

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

1. Version in `custom_components/berlin_transit/manifest.json` und `www/cards.js` im Arbeitsbranch erhöhen.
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
