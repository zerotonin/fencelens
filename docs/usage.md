# Importing data

fencelens keeps a study in one *project file* (`*.fencelens`), with one
*site* per import. The import checks the data and prints a report that is
stored with the site.

```bash
fencelens-import --project study.fencelens --site Bollewick b26_*.csv
fencelens-report study.fencelens --language de
```

- `--site` names the site; it must be new in the project.
- `--time-zone` is the site's local time zone (default `Europe/Berlin`);
  reports show local times in it. Data are stored in UTC.
- `--mapping preset.json` reads CSV files of systems fencelens does not
  know, through a column mapping (see the help page *CSV files of other
  systems* inside the program).

The format of known systems is detected from the column names, not from
the file names. Supported so far:

| System | Files |
|---|---|
| Monil | GNSS, events and fences CSV of one site |
| eShepherd, merged by ATB | one CSV with one row per animal and minute |
| Any other | CSV files read through a column mapping |

## The import report

The report lists what was removed (rows that cannot be true: impossible
coordinates, repeated rows) and what should be checked but was kept (gaps,
animals with few positions, positions far from the site, fence names used
for several versions). Removing more is left to the user.
