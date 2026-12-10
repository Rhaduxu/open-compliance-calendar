# Contributing

Thank you! The dataset is only as good as the people who keep it current.

## Add or fix a deadline (no coding needed)

1. Open the right file in `data/` (`eu.yaml`, `us.yaml`, `canada.yaml`, `other.yaml`) and click the pencil icon on GitHub.
2. Copy an existing entry and edit it. Rules:
   - `id`: lowercase, kebab-case, starts with a 2-letter jurisdiction code, unique (`ca-on-pay-transparency`).
   - `jurisdiction`: `EU`, or an ISO 3166 code: `US`, `CA`, `UK`, `AU`, `DE`, or a subdivision like `US-CA`, `CA-ON`.
   - `date`: `YYYY-MM-DD`. Required when `status` is `in_force` or `proposed`.
   - `status`: `in_force`, `delayed`, `suspended`, `vacated` or `proposed`.
   - `source_url`: `https://` link to the official text, regulator page or a reputable law firm or Big Four note.
   - `last_verified`: the day you checked the source.
3. Commit to a new branch and open a pull request. The automatic check tells you if anything is wrong.

## Report a change without editing

Open an issue with the **New or changed deadline** template.

## What belongs here

Binding obligations with a date: laws, regulations, mandatory reporting cycles, enforcement start dates and official delays. Not: opinions, guidance without legal effect, or vendor marketing.

## Re-verifying entries

Entries older than 180 days since `last_verified` raise a warning. Checking an old entry against its source and bumping `last_verified` is a great first contribution.
