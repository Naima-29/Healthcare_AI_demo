"""Public reference sources that feed the Knowledge Model, fetched ahead of time and reviewed, never at runtime.

    python -m kcd.sources.refresh          # from platform/: rewrites knowledge/sources/ (see refresh.py)

The seats never call these APIs while they work, so nothing a patient writes, and no patient identifier, ever leaves
the desk. What comes back is written to files under knowledge/sources/ that are reviewed like any other change to
the Knowledge Model before they are committed.

- RxNorm / RxClass (US National Library of Medicine, RxNav): NSAID ingredients (ATC M01A) and their US brand
  names -> rxnorm_nsaids.json
- openFDA drug labels (US FDA): the kidney warnings of each NSAID's label, as citations -> openfda_labels.json
- ClinVar (NCBI): every classified record of the genes the variant rules cover, kept locally so a patient's variant
  is looked up without being sent out -> clinvar_variants.json.gz, clinvar_summary.json (kcd.genomics.clinvar)
- PubMed (NCBI): the PubMed id of each journal article the Knowledge Model cites -> pubmed_citations.json
"""
