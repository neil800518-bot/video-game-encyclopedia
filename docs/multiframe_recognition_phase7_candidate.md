# PR #76 Phase 7 — 35/65 integration candidate (test branch only)

The base is the PR #76 Draft head 86729fa3dcb8729f42eb061aaf0118c6ee8df0e0,
aligned to PR #77 Stable f728b0a3146ac605e2acd7d525eb5dcd86b44277.
The stable app SHA-256 matches the previously frozen V3 offline evaluator;
games.json remains at 1,475 records with 943 indexed images.

## Candidate
- Keep the full original multi-region baseline, feature extraction, EXIF orientation and padding preprocessing.
- Cache an additional fixed relative visual crop (left 0.04, top 0.17, right 0.96, bottom 0.58) per reference.
- For every indexed game, blend 0.35 × original baseline score + 0.65 × fixed-region similarity.
- Sort the entire index before applying the UI's existing Top3/Top5 limit; for equal scores use ID as deterministic tie-break.
- No game-specific/provider-specific rank bonus or name grouping in the search algorithm.
- Preserve independent IDs, data, images, requirements, gallery, name filtering, clipboard component, UI layout.
- The test page title and result caption identify Phase 7 and the fixed blend. No production deployment.

## Phase 6 benchmark (existing data, not new independent accuracy)
For the 28 screenshots, the V3.1 evaluation had 22/28 exact Top1, 28/28 exact Top3 and Top5, and 11/11 confirmed same-game dual candidates in Top3. The 13 screenshots formerly called holdout have since informed acceptance policy; a new generalization test would require fresh samples.

The confirmed same-game groups are CG-0001/PG-0162, CG-0130/PG-0003, CG-0131/PG-0001. These are evaluation categories, not hard-coded ranking adjustments. Ordinary games require exact Top1; confirmed same-game queries require correct ID in displayed ranking; both IDs in Top3/Top5 and strict Top1 are measured separately.

## Checks performed
- Three headless synthetic contract tests passed: exact weighted formula, sorting all candidates, Top3/Top5 prefix, empty index, deterministic equal-score ordering, tiny query and UI wiring.
- 11 real repository references byte-identical to V3 reference digests were checked locally without adding them to the branch. For all 13 new screenshots, relative ordering of the observed subset of V3 Top10 candidates was reproduced; 19 comparable scores differed by at most 0.000034 from the rounded V3 report (different Pillow/numpy versions in this environment).
- All 11 reference gallery thumbnails returned their own ID first in the 11-reference subset. This is NOT full-index regression evidence.
- Python 3.9 syntax checked. No Streamlit browser runtime available in this execution environment.
- Full 943-image, 28-query ranking parity, gallery regression, performance, and browser tests remain pending on the user's local test instance.

## Safety gates
Do not merge main or update the original Draft PR branch at this stage. This isolated candidate branch can be tested locally using the unchanged user data and Phase 6 virtual environment. Do not publish screenshots or private local reports. No new dependency required. Verify full index and source digests before running. Once full parity and browser acceptance pass, obtain user authorization before updating the Draft PR or deploying.
