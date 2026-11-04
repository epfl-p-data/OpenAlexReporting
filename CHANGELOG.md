# Changelog

## Unreleased

Scores that depend on the cohort are NULL when the cohort has fewer than 500 works. The raw citation count stays, so a publication count still includes the paper and an impact average needs no reliability filter.

The build also stores cohort thresholds, why a paper is unscored, the publisher, topic, keywords, sustainable-development goals and awards, and the citations the selection received and the references it made. Those come from OAM's edge list. `oam.download(edges=True)` installs it (OAM 0.5), and the build stops when it is missing or incomplete. It writes a markdown guide next to the database, from the template `oar/doc_template.md`, with the counts of scored and unscored works by reason and type.

The copied world tables leave out OpenAlex's `updated_date`. Nothing in OAR reads it.

The copied world tables leave out OpenAlex's `updated_date`. Nothing in OAR reads it.

## 0.1.0

`oar.build` writes one DuckDB file for a selection OAM can resolve: an institution, an author, an ORCID, a country, a funder, a source or a list of DOIs. The file holds the OAM scores, the world id tables a baseline needs, and the titles, authors and affiliations fetched from the OpenAlex API.

`oar.indicators` returns output, citation impact, collaboration and open access, with full and fractional counting. `oar.baseline` computes the same columns for the world, a country or a peer. `oar.partners` lists co-publications. The queries are also stored as SQL macros.

The publication year, subfield and proceedings flag stay on the OAM snapshot. Where the API disagrees, the work is kept and flagged.
