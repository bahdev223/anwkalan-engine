# KLL canonical pipeline

**One compiler, one meaning, one integrity contract.** This document says which
implementation is authoritative for KLL and what every runtime must honour.

```
Studio (KLL source)
      │
      ▼
anwkalan_engine.kll (v0.1) / anwkalan_engine.kll.v2 (v0.2)   ← the only compiler
      │  Lesson IR + offline manifest, signed with SHA-256 over JCS
      ▼
Host (anwkalan-api) — storage, review, localisation, publication, packaging
      │
      ├── offline-release (Web, frozen at publication)
      └── paquet (Android, mobile-pack v1/v2)
             │
             ▼
   Web runtime · Android runtime · other runtimes
```

## Authority

* **Compiler and validator.** `anwkalan_engine.kll` and `anwkalan_engine.kll.v2`
  are the reference semantics. A host imports them; it never keeps a copy.
  The API's `learning.kll` modules re-export this package and add only
  host concerns (storage, review, localisation, publication gates, packaging).
* **Runtimes.** The Python runtimes in this package are the reference.
  TypeScript runtimes (Web, Android) execute the IR; they do not compile
  lessons in production. TypeScript compilers kept in the Web/Studio
  repositories are previews and parity tests only.
* **Packages.** Web and Android may keep different transport formats
  (`offline-release` and `paquet`): their storage and update constraints differ.
  Both carry the same signed Lesson IR and obey the integrity contract below.

## Integrity contract (`jcs-rfc8785`)

Every KLL digest is `sha256(utf8(JCS(document)))`:

| Digest | Document |
| --- | --- |
| `integrity.source_sha256` | the KLL source |
| `integrity.payload_sha256` | the Lesson IR without its `integrity` block |
| `offline_manifest.manifest_sha256` | the offline manifest without `manifest_sha256` |
| mobile-pack `revision` | the pack without `revision` |
| media `sha256` + `bytes` | the raw file bytes |

JCS (RFC 8785): object keys sorted by UTF-16 code units, numbers written as
ECMAScript `Number.prototype.toString` (`1.0` → `1`), no whitespace, UTF-8.
In JavaScript this is `JSON.stringify` over a key-sorted copy, so a Web or
Android runtime recomputes the compiler's digest byte for byte.

Signers refuse non-finite numbers and integers beyond ±(2^53−1), which a
JavaScript runtime cannot read exactly.

**Legacy.** Up to engine 0.1, Python hashed `json.dumps(sort_keys=True)`,
which writes `1.0` where JavaScript writes `1` and orders some non-BMP keys
differently. For documents without such values both forms are identical,
so existing reference IRs are unchanged. Verifiers accept the legacy form
(`allow_legacy=True`) so already-published Python-verified lessons keep working;
compilers only ever sign JCS. TypeScript verifiers accept JCS only.

## Conformance

`anwkalan_engine/data/kll/integrity/v1/vectors.json` is bundled with the
package. Each implementation must produce exactly `canonical` and `sha256`
for every vector. The same file is published in the shared contracts
(`shared/kll/integrity/v1/vectors.json`) for the Web and Android test suites.
Reference IRs in `specifications/kll` are compiled in the test suite and
must match byte for byte.
