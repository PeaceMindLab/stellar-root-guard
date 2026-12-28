# Standards Mapping: HXL, ISO 20022 and CPA 005

**Purpose.** This note maps a small synthetic CSV preflight example to selected HXL 1.1, ISO 20022 `pain.001.001.09`, ISO 4217, and Payments Canada CPA Standard 005 concepts. It is an explanatory mapping, not a formal conformance claim. The helper validates a narrow set of fields before export; it does not serialize official bank files, connect to banks, or transmit EFT or SWIFT messages.

## HXL 1.1 tags and local fields

HXL uses a hashtag in a column-header row to describe the data in that column. The archived HXL 1.1 dictionary identifies the following standard combinations and meanings [1]. Two combinations named in the original request are not listed as canonical suggested combinations in that dictionary. The helper accepts them only as explicitly labeled local compatibility aliases.

| Purpose | HXL 1.1 form used here | Local CSV field | Adapter behavior |
|---|---|---|---|
| Row/record key | `#meta+id` | `record_id` | Required; synthetic identifier; reject duplicates within the input batch. HXL metadata record ID is not a payment end-to-end identifier. |
| Beneficiary code/ID | `#beneficiary+code` | `beneficiary_id` | Canonical suggested attribute for a beneficiary code or ID; synthetic value only. |
| Transferred amount | `#value+transfer` | `amount` | Canonical suggested attribute for amount transferred; validate decimal text and local precision rules. |
| Currency | `#currency` (optionally `#currency+code`) | `currency` | Three uppercase letters and membership in the embedded ISO 4217 numeric-minor-unit snapshot. |
| Implementing organization | `#org+impl` | `implementation_org` | Synthetic organization identifier only. |
| Payment end-to-end ID | No direct HXL mapping defined by this adapter | `end_to_end_id` | Local extension in a plain CSV header with a blank HXL tag cell; synthetic value, 1–35 characters, batch-unique. |

`#beneficiary+id` is treated as a **noncanonical local alias** for `#beneficiary+code`; `#value+amount` is a **noncanonical local alias** for `#value+transfer`. The adapter emits a warning when either alias is used. Prefer the canonical HXL 1.1 forms in newly created files. The general HXL vocabulary supports flexible attributes, but the aliases above are not the dictionary's listed suggested combinations; do not present them as canonical HXL recommendations. OCHA announced retirement of its HXL support/services effective 2026-01-31 while noting that HXL remains an open standard usable internally [2]. This mapping does not imply a live OCHA service or endorsement.

## Preflight mapping

| Check | Standard reference / source fact | Adapter's local rule | Boundary |
|---|---|---|---|
| Currency syntax and code | `pain.001.001.09` `InstdAmt` currency attribute has pattern `[A-Z]{3}` [3]. ISO 4217 provides currency codes and minor-unit information; SIX publishes the currency lists [4]. | Require a three-letter uppercase code present in the embedded SIX List One snapshot (published 2026-09-17); the snapshot contains 165 alphabetic codes with numeric minor units. Exclude codes without numeric minor-unit metadata. | A three-letter schema pattern alone is not proof the code is active or accepted by a bank. Snapshot membership and supported payment currencies may differ by bank/profile; update this static data only through review. |
| Amount lexical form and digits | In the cited V09 message definition, `InstdAmt` is mandatory for the transaction and its decimal type is constrained to 18 total digits and 5 fractional digits [3]. CPA 005 describes amount as 10 numeric positions and requires it to be greater than zero for the cited transaction records [5]. | Accept plain, non-exponent decimal text; reject comma grouping, signs, leading-zero forms, zero/nonpositive values, more than 18 total digits, or more than 5 fractional digits. Also cap fractional digits to the ISO 4217 minor-unit value from the pinned snapshot. | Currency-minor-unit enforcement is a deliberate local rule that may be stricter than the pain.001 decimal schema. CPA 005 is a fixed-width clearing layout: do not infer decimal scaling from this adapter or assume this CSV helper emits CPA 005. Confirm exact amount representation with the receiving institution and applicable profile. |
| End-to-end transaction reference | V09 defines `EndToEndId` as required `[1..1]` text of 1–35 characters per transaction [3]. The V09 syntax/cardinality does not by itself establish a universal database uniqueness constraint across files or time. | Require a nonblank, control-free, synthetic `end_to_end_id` of at most 35 characters and reject duplicates within this submitted sample batch. | Batch uniqueness is a local preflight safeguard, not a claim that the ISO schema enforces uniqueness or that identifiers are globally unique. A bank or payment profile may define additional character, reuse, or reconciliation rules. |
| Counterparty and account identifiers | In the V09 message model, creditor party (`Cdtr`), creditor agent (`CdtrAgt`), and creditor account (`CdtrAcct`) are distinct components; their base-message cardinalities and member fields vary, and implementation comments/rules or bank profiles can make them conditional or mandatory [3]. CPA 005 uses fixed-width fields such as institutional identification number, payee/payor account number, payee name, and item trace number [5]. | The demo accepts only a synthetic `counterparty_id` if a local extension is supplied; no real account, routing, institution, or beneficiary identifier is ingested or validated. It also requires a synthetic HXL beneficiary code and implementing-organization code. | There is no single universal `counterparty_id` field shared by these standards. CPA 005 account and institution fields are sensitive and institution/profile-specific; this sample intentionally refuses such columns rather than pretending to validate them. Never place real account details in its input. |
| Duplicate / record key controls | HXL `#meta+id` identifies a data record [1]; CPA 005 Item Trace Number is an originator-assigned trace identifier, retained through specified processing and not to be amended by another processing institution [5]. | Reject duplicate `record_id` and duplicate `end_to_end_id` within one CSV input. | A HXL row ID, a CPA 005 Item Trace Number, a CPA Originator Cross Reference Number, and an ISO `EndToEndId` are not interchangeable. The helper does not generate CPA 005 trace numbers or establish cross-file identity. |
| Privacy and data boundary | The cited payment formats can carry counterparty and account details [3][5]. | Permit only a narrow set of allowlisted synthetic columns; reject common PII/account columns and never echo row content or identifiers in its report. | Header filtering cannot prove values are synthetic. User must use fabricated data. This example is not a production PII scrubber. |

## Important CPA Standard 005 distinction

CPA Standard 005 is a fixed-width Canadian AFT file standard, not an ISO 20022 XML profile. The standard specifies a three-position currency code in the file header and identifies CAD or USD for the described AFT and NOC cases; it also defines transaction-level amount, account, institution, and tracing fields [5]. Its Item Trace Number is a 22-digit trace reference assigned by an originating Direct Clearer for the described record flow. It is not the same thing as `pain.001` `EndToEndId`. The Originator's Cross Reference Number is a separate customer-interface reference and is not a universal substitute for either identifier. Record types, conditions, receiving-institution rules, and the applicable AFT profile determine which fields are required. The demo does not attempt CPA 005 validation or output.

## What this sample does—and does not do

It strips one HXL hashtag row from a synthetic CSV, maps the explicitly supported tags, checks local row and field rules, and reports row numbers and reason codes without printing values. It does not validate XML against the full ISO XSD, implement all `pain.001` elements or bank implementation rules, create CPA 005 records, certify HXL conformance, contact a financial institution, or initiate any transfer. `ALLOW` in this sample means only “passed these local synthetic-data checks.”

## Sources

[1] UN OCHA Humanitarian Exchange Language, archived HXL 1.1 beta dictionary, retrieved from Archive-It: <https://wayback.archive-it.org/21210/20241205164623/http://hxlstandard.org/standard/1_1beta/dictionary/>. See also OCHA Centre, “HXL 1.1 beta released”: <https://centre.humdata.org/hxl-1-1-beta-released/>.

[2] OCHA Centre, “Retiring HXL services,” notice of retirement effective 2026-01-31: <https://centre.humdata.org/retiring-hxl-services/>.

[3] Payments Canada, *CustomerCreditTransferInitiationV09 (`pain.001.001.09`)*, official hosted PDF: <https://www.payments.ca/sites/default/files/CustomerCreditTransferInitiationV09%28pain.001.001.09%29.pdf>. This source is a message-definition document; receiving-bank implementation guides may add constraints.

[4] ISO, ISO 4217 currency codes overview: <https://www.iso.org/iso-4217-currency-codes.html>. SIX Group, official ISO 4217 currency data and List One XML: <https://www.six-group.com/en/products-services/financial-information/market-reference-data/data-standards/iso-4217.html> and <https://www.six-group.com/dam/download/financial-information/data-center/iso-currrency/lists/list-one.xml>. Embedded helper snapshot publication date: 2026-09-17.

[5] Payments Canada, *Standard 005 — Payment Items and Remittances*, official PDF: <https://www.payments.ca/sites/default/files/standard005eng.pdf>.
