# Test review history

[history.json](history.json) records when each part of the tests was last reviewed, so it is easy to see which parts have changed since and may need a new review. These get an entry each:

<!-- only for Python -->
- **Python:** every test class.
<!-- end -->
<!-- only for shell -->
- **Shell:** every function of a script, with its Pester and bats tests together. Tests of a script as a whole, outside any function, get one too.
<!-- end -->
<!-- only for JavaScript -->
- **JavaScript and TypeScript:** every test file.
<!-- end -->

A review is a run of the `test-reviewer` agent, or a review that Claude does itself in the same way. Claude keeps the file up to date, not the review agent. An entry needs the commit made after the review, which does not exist yet when the review finishes.

## 1. What an entry holds

<!-- only for Python -->
The entry for a Python test class is named by its file and class, as pytest names it:

```json
"tests/unit/my_package/test_load.py::TestLoadItems": {
  "last_review": {"date": "2026-12-30", "commit": "2d4992f"},
  "skips": ["2027-01-04"]
}
```

<!-- end -->
<!-- only for shell -->
The entry for a shell function is named by the path of its test files without their endings, and the function. This one covers `tests/scripts/sync.Tests.ps1` and `tests/scripts/sync.bats`:

```json
"tests/scripts/sync::sync-repo": {
  "last_review": {"date": "2026-12-29", "commit": "4b26601"},
  "skips": []
}
```

<!-- end -->
<!-- only for JavaScript -->
The entry for a JavaScript or TypeScript test file is named by its path:

```json
"tests/unit/load.test.mjs": {
  "last_review": {"date": "2027-01-01", "commit": "7e1f0c3"},
  "skips": []
}
```

<!-- end -->
| Field | What it holds |
|---|---|
| `last_review.date` | The date of the last review |
| `last_review.commit` | The first commit made after that review, which holds the tests as they were reviewed. `null` until that commit is made |
| `skips` | The date of each time the tests had changed but were not reviewed, since the last review. `[]` if there are none |

`last_review` is `null` for tests that have never been reviewed.

## 2. Rules

- **A review replaces the last one.** Set `last_review.date` to the date of the review, set `last_review.commit` to `null` and empty `skips`. Do this as soon as the review finishes, only for the entries it covered in full.
- **Fill in the commit once the user has made it.** It is always the commit that holds the review's changes, so the entry itself goes into a later commit. If the review changed nothing, use the latest commit at the time of the review.
- **A skip adds its date and nothing else.** When the user chooses what to review, add the date to `skips` for every entry that was discussed with the user and was deliberately left out. Do not skip entries that were not discussed. Leave `last_review` as it is. Tests that have not changed get no skip.
- **Skipped tests count as dealt with until they change again.** Don't suggest them for review because of changes made before their latest skip.
- **Always compare with the last review, not the last skip.** Several small changes, each skipped, can add up to a lot that nobody has reviewed. When skipped tests change again, count everything since `last_review.commit`.
- **Keep the entries complete.** Add new tests with `last_review` as `null` and `skips` as `[]`. When tests are renamed or moved, rename their entry. When they are deleted, delete their entry.

## 3. Finding what needs a review

- **Compare each entry with its last review.** `git diff <commit> -- <test file>` shows what has changed in its file since then.
- **Look at the code and helpers too.** Tests can need a review when their own lines have not changed, because the code they test or the helpers they use have.
- **Judge the size of the change.** New tests, many new cases and changes to what is mocked are worth a review. Renames and changes to layout alone are not. Claude recommends what to review, and the user decides.
