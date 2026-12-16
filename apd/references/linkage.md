# Linkage to deaths and other datasets

Part of the anzics-apd-research skill. Read this when the question involves deaths after
hospital discharge, long-term survival, or joining the APD to another dataset.


- **National Death Index (Australia):** CORE links the APD to the NDI using SLK-581 (in the
  APD since 2017); the AIHW data linkage unit does the linkage. New Zealand records link to
  the NZ death register. The dictionary (Appendix G) reports about a 2% linkage error rate.
  Linked dates of death come only through a CORE data request.
- **State data:** Victorian studies have linked the APD to the Victorian Admitted Episodes
  Dataset (VAED) and the Victorian Death Index (deaths from the Registry of Births, Deaths
  and Marriages) by probabilistic linkage.
- **Long-term outcome rules:** time zero is ICU admission; keep the index admission; check
  for impossible links (death before admission); report linked vs unlinked characteristics;
  admissions after the linkage cut-off are followed only to hospital discharge.
