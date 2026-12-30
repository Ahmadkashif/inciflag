# Spec

**User.** Someone at a small cosmetics brand, importer or marketplace who gets ingredient lists as text and has to decide which ones need a closer look before US sale.

## Acceptance criteria

1. **Names.** Misspelled, translated, bracketed or comma-less entries become standard names. Names with different numbers are never merged, and an unknown entry is reported as unknown.
2. **Banned substances.** A banned substance is flagged also when misspelled or run together with other names. Look-alikes and statements such as "chloroform free" are not flagged.
3. **Limits.** Rules that depend on product type, body area or amount give the right level for each case.
4. **Colors.** A color without a US cosmetics listing is flagged however its number is printed. Postcodes, phone numbers and factory codes are not flagged as unlisted colors.
5. **Citations.** Every flag has a section and a link to an official source.
6. **Use.** The command line gives text or JSON with clear exit codes. The demo runs offline in under 60 seconds and writes one self-contained page.
7. **Evidence.** Quality is measured on labels kept aside, against a simple baseline, and the result is reported even if the baseline wins.

## Out of scope

Private formulas, safety assessment, warning statements, drug rules, state and non-US law, reading photos.
