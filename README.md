# Valve Software 1997 — website archive

A 1:1 mirror of the 1997 [Valve Software](https://www.valvesoftware.com/) website, reconstructed from [Valve Archive](https://valvearchive.com/Websites/valvesoftware.com/) and cross-checked against the Internet Archive's Wayback Machine.

The starting point was [`square.htm`](square.htm), the 1997 landing page. From there the archive includes every page, image, and subpage that could be recovered.

## What's inside

| Path | Description |
| --- | --- |
| `index.htm` | 1997 homepage (random head/eye image) |
| `square.htm` | 1997 "square" landing page |
| `about_valve.htm` | 1997 about page |
| `people.htm` | Staff page |
| `jobs.htm`, `contact.htm`, `links.htm`, `maps.htm`, `projects.htm` | 1997 site sections |
| `awardslist.htm`, `privacy.htm`, `terms.htm` | Later-era pages also present in the Valve Archive mirror |
| `square_2000.htm`, `projects_2000.htm` | 2000-era versions of the landing and projects pages |
| `half-life/` | Half-Life mini-site |
| `hocopus/` | Community / mapping section |
| `counter-strike/`, `tf2/` | Screenshot pages |
| `images/` | Original GIF/JPG assets |
| `scripts/` | Rebuild, clean, and serve scripts |

## Run locally

```bash
python3 scripts/serve_valve.py
# open http://localhost:8000/
```

Or with any static server:

```bash
python3 -m http.server 8000
```

## Rebuild from source

The raw pull and cleaning are reproducible:

```bash
python3 scripts/valve_archive.py   # pull raw mirror from Valve Archive + Wayback CDX
python3 scripts/valve_clean.py    # strip 404s and Cloudflare/Wayback injection
python3 scripts/valve_complete.py # fetch any remaining discovered local links
```

## Cleaning notes

- Removed Valve Archive 404 placeholder pages.
- Removed Cloudflare `cdn-cgi/` email-protection scripts and ad-block CSS.
- Removed Wayback ad-image injection CSS.
- Decoded `data-cfemail` values and restored `mailto:` links where possible.

Some external links remain Wayback-rewritten (`web.archive.org/...`) because that is how Valve Archive serves them. Update those when forking.

## Known gaps

A handful of assets referenced by the pages were no longer present in the Valve Archive mirror and could not be recovered (they return 404 at the source): a few `images/03.gif`-style assets, the TF2/Counter-Strike `.zip` downloads, and some `hocopus/thisoldlevel` `dot*.htm` files. The pages still render; only those specific links are broken.

## Sources

- Valve Archive mirror: <https://valvearchive.com/Websites/valvesoftware.com/>
- Wayback CDX (1996–2001): <http://web.archive.org/cdx/search/cdx?url=valvesoftware.com/*>
- Example snapshots:
  - <https://web.archive.org/web/19980111062445/http://valvesoftware.com/about_valve.htm>
  - <https://web.archive.org/web/19981202100438/http://www.valvesoftware.com/people.htm>

## Disclaimer

This is a fan preservation archive of a defunct 1997 website. Valve, Half-Life, and related marks are trademarks of Valve Corporation. This repository is not affiliated with or endorsed by Valve. It is provided for historical and archival purposes.
