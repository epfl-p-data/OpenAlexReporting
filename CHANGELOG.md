# Changelog

## Unreleased

The documentation of a database is now `AGENTS.md`, which an AI assistant such as OpenCode reads by itself. It replaces `<name>-<snapshot>.md`, says the same in about a third fewer characters, and starts with the rules. The name is fixed, so each database gets a folder of its own, `<name>-<snapshot>/`. A database built before is not found there and is built again; to keep it, move it into its folder and run `oar.doc(path)`. An `AGENTS.md` that OAR did not write is never replaced.

It gains an overview of the tables: what each group holds, and which columns join them.

It is clearer on the points that led to a wrong query. It says which of three counts "papers" can mean, how to search a name that is recorded in another language, that one funder can be several rows, that authors without an id must be filtered out before grouping, and how to check the DuckDB version. With units, it says that a unit named after the organisation is not its total, that a level does not cover every work, and in which year the files start.

New examples: "Compare universities over several years", "Find an author", "Find a funder", "Works of a funder", and "Levels of units" with units. "Publications by year" gains `works` and `scored`, and "Compare with a peer, a country and the world" covers 2020 to 2024 and gains `publications`. "Impact relative to the world" no longer repeats the world, which is 1.

## 0.3.0

`oar.build(units=..., work_units=...)` adds an organisation's own units, such as schools, institutes and labs, from two optional CSV files: the units with their hierarchy, and the DOI or OpenAlex id of each publication of a unit. The database gains `dim_units`, `work_units` and `work_units_unmatched`. A work of a lab is also a row of every unit above it, flagged `is_direct = false`, so a unit's total is one filter and counts each work once.

The files are a second definition of the organisation's output. A publication they list that OpenAlex does not attribute to the selection is added to the build, fetched and scored like the others, and flagged `in_selection = false` in `works` and `work_units`. Those rows are written to `<stem>-units-outside.csv`, and the publications OpenAlex does not have to `<stem>-units-unmatched.csv`.

`works` has a new column, `in_selection`, true for every work unless unit files were given. Every example about the selection filters on it, so its figures are the same with and without units. With units the guide opens with "Which definition to use" and gains a Units section with nine queries. `oar.doc.examples(units=True)` returns them too.

`build_info.units_hash` is a fingerprint of the two files. Other files, or a database built by 0.2.0, build again.

## 0.2.0

The database is queried with SQL. The guide next to the file holds the examples, and the build runs each one and prints its result. `oar.indicators`, `oar.baseline`, `oar.partners`, `oar.works`, `oar.connect`, `oar.status` and the stored macros are gone.

The guide opens with a section for readers: what the file holds, how to use it with or without an AI assistant, what to say when quoting a number, and what it cannot answer. It names the selection, for example `École Polytechnique Fédérale de Lausanne (I5124864)`, instead of printing the JSON.

Collaboration counts every institution OpenAlex lists. A university's labs are no longer merged into it, and the lineage fetch is gone. `world_year`, `entity_direct` and `entity_institutions` are gone with them. `build_info.oar_version` replaces `has_citation_links`, so a file built by another version is rebuilt.

A checkout writes the database into `./output`, which git ignores. An install still uses `~/oar-data`, and `OAR_DATA_DIR` still overrides both.

## 0.1.0

`oar.build` writes one DuckDB file for a selection OAM can resolve: an institution, an author, an ORCID, a country, a funder, a source or a list of DOIs. The file holds the OAM scores, the world id tables a comparison needs, and the titles, authors and affiliations fetched from the OpenAlex API.

`oar.indicators` returns output, citation impact, collaboration and open access, with full and fractional counting. `oar.baseline` computes the same columns for the world, a country or a peer. `oar.partners` lists co-publications. The queries are also stored as SQL macros.

The publication year, subfield and proceedings flag stay on the OAM snapshot. Where the API disagrees, the work is kept and flagged.

Scores that depend on the cohort are NULL when the cohort has fewer than 500 works. The raw citation count stays, so a publication count still includes the paper and an impact average needs no reliability filter.

The build also stores cohort thresholds, why a paper is unscored, the publisher, topic, keywords, sustainable-development goals and awards, and the citations the selection received and the references it made. Those come from OAM's edge list. `oam.download(edges=True)` installs it (OAM 0.5), and the build stops when it is missing or incomplete. It writes a markdown guide next to the database, from the template `oar/doc_template.md`, with the counts of scored and unscored works by reason and type.

The copied world tables leave out OpenAlex's `updated_date`. Nothing in OAR reads it.
