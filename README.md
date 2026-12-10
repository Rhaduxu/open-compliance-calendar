# Open Compliance Calendar

**Free, open, machine-readable regulatory deadlines for the EU, US, Canada, UK, Australia and beyond, with calendar feeds you can subscribe to.**

Commercial regulatory intelligence tools are priced for multinationals. Small companies, consultants, accountants and developers still need to know when the EUDR, the Cyber Resilience Act, CPSC eFiling, packaging EPR reports or the Supply Chains Act hit. This repository is a community-maintained dataset of those dates. Every entry links to its official or expert source and records when it was last checked.

## Use it

**Subscribe in your calendar** (after GitHub Pages is enabled):

| Feed | URL |
|---|---|
| Everything | `https://rhaduxu.github.io/open-compliance-calendar/all.ics` |
| By jurisdiction | `.../eu.ics`, `.../us.ics`, `.../ca.ics`, `.../uk.ics`, `.../au.ics` |
| By topic | `.../tags/ai.ics`, `.../tags/epr.ics`, `.../tags/cybersecurity.ics`, ... |

Google Calendar: *Other calendars → From URL*. Outlook: *Add calendar → Subscribe from web*. Apple Calendar: *File → New Calendar Subscription*. Each event carries a 30-day reminder.

**Use the data** in your app, n8n workflow or spreadsheet: `https://rhaduxu.github.io/open-compliance-calendar/deadlines.json`

**Browse** the full list in [TABLE.md](TABLE.md).

## What an entry looks like

```yaml
- id: us-cpsc-efiling
  title: CPSC eFiling of certificates of compliance becomes mandatory
  jurisdiction: US
  regulation: 16 CFR Part 1110 (Certificates of Compliance)
  date: 2026-07-08
  status: in_force          # in_force | delayed | suspended | vacated | proposed
  applies_to: Importers of CPSC-regulated consumer products
  obligation: File certificate of compliance data electronically with CBP via ACE
  tags: [product, import, customs]
  source_url: https://www.cpsc.gov/...
  last_verified: 2026-12-10
```

Optional: `recurring: annual | quarterly | monthly` for reports due every year, `notes`.

Suspended and vacated rules stay in the dataset (so people stop worrying about them) but are left out of the calendar feeds.

## Contribute

Adding or fixing a deadline takes five minutes and no coding. See [CONTRIBUTING.md](CONTRIBUTING.md). Pull requests are checked automatically.

```bash
pip install pyyaml
python scripts/occal.py validate
python scripts/occal.py build
python -m unittest discover -s tests
```

## Disclaimer

This is not legal advice. Dates change. Always read the linked source before acting.

## License

Code: MIT. Data (`data/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Please credit "Open Compliance Calendar contributors".
