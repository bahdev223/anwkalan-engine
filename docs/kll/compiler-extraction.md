# KLL compiler extraction

v0.1 compiler, validator and capability runtime are transferred from backend revision `d9778aa2090621c48de2fb2cea6c844602c1b71a`. The activity taxonomy replaces Django TextChoices with standard-library StrEnum while preserving all 25 original values and labels. The only compiler changes are imports of the extracted capability runtime and decision policy. No capability behavior or grammar was redesigned.

The v0.2 compiler additionally requires the pathway policy catalogue and composition JSON schema; these remain pending at this revision. The registry describes client capabilities, not proof that every independent renderer exists. The added tests require actual execution before claiming equivalence; full IR parity remains to be checked.

No production changes or public runtime execution endpoint.
