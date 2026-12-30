# Status

**State:** done.

**Tests:** `uv run pytest` in a clean copy gives `44 passed in 0.36s`.

**Demo:** `uv run inciflag demo` ran offline in a clean copy in 0.2 seconds and wrote the same page as here.

| Criterion | Evidence |
|---|---|
| 1. Names | `test_names`, `test_numbers_in_names_are_never_repaired`, `test_real_neighbours_stay_apart`, `test_unknown_words_are_reported_not_guessed` |
| 2. Banned substances | `test_banned`, `test_lookalikes_and_denials_are_not_flagged` |
| 3. Limits | `test_zirconium_only_in_aerosols`, `test_hexachlorophene_amount_and_place`, `test_mercury_near_the_eye`, `test_color_by_body_area` |
| 4. Colors | `test_unlisted_color_spellings`, `test_codes_and_postcodes_are_not_colors`, `test_other_digits_and_listed_colors`, `test_number_that_is_no_color`. One postcode in the held-out labels was still flagged. |
| 5. Citations | `test_every_rule_has_a_section_and_link`. `scripts/check_rules.py` found no gap against the eCFR text of 2026-12-28. |
| 6. Use | `test_check_exit_codes_and_json`, `test_demo_page_stands_alone`, `test_hostile_text_is_escaped_and_fast` |
| 7. Evidence | `study/results.json`, `study/seeded.json`, `test_page_numbers_match_the_study` |

## Known gaps

- A bare number search finds restricted colors on real labels slightly better than the tool (633 against 628 of 638).
- An AI assistant judged the held-out labels. No regulatory expert has checked the rules or the verdicts.
- The names come from labels, so rare ingredients are missing and a few entries are plain words such as "organic".
- Banned substances hardly occur on real labels, so catching them is shown only on synthetic damage.
