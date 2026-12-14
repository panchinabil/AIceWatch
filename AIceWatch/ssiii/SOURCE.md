# SSIII sea ice ontologies, version 2

Unmodified copies of the files in
<https://github.com/rduerr/ssiii/tree/master/ontology/v2>,
taken from commit `4d06fd8e377f` on 2026-11-18.

The ontologies were written by the Semantic Sea Ice Interoperability Initiative (SSIII) and
follow the WMO sea ice nomenclature. Their own rights statement:

> To the extent possible under law, the SSIII Project Team has waived all copyright and related
> or neighboring rights to "Sea ice terminology". The SSIII Project Team expects that users will
> follow the Polar Information Commons Ethics and Norms of Data Sharing found at
> http://polarcommons.org/ethics-and-norms-of-data-sharing.php.

The class IRIs use `http://purl.org/wmo/seaice/...`, as in the files. Some of these purl.org
addresses no longer resolve (see the upstream README).

## How AIceWatch uses them

AIceWatch labels images with its own ontology, `AIceWatch/labels.ttl`, not with these classes.
Each AIceWatch class links to the SSIII classes with the same or a similar meaning
(`skos:exactMatch`, `skos:closeMatch`, `skos:narrowMatch`), and `crosswalk()` in
`nbs/01_ontology.ipynb` lists those links next to the WMO, egg code, SIGRID-3 and IceWatch codes.
The IceWatch codes in `AIceWatch/aicewatch.yaml` point to AIceWatch classes.

The notebook tests check that every SSIII link in `labels.ttl` names a class declared in
`seaice-development`, `seaice-form`, `ice-of-land-origin`, `egg` or `sigrid3`.

Where SSIII has a class, `labels.ttl` reuses its definition, with two corrections made there and
not in these files: `MediumFloe` is defined in `seaice-form` as "Over 10 km across" (the
definition of `GiantFloe`), so `labels.ttl` gives the WMO value, 100–500 m; and some definitions
contain a Windows-1252 dash byte, which is read as "–".
