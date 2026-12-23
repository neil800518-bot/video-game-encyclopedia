# PR #76 Phase 8 — isolated cloud release candidate

This branch is based on Phase 7 candidate e9231ba3ec9f45ffd3bb814ae69578b2c09942d9.
The original PR #76 remains draft and main remains unchanged; do not merge or
deploy to the existing production app before cloud acceptance and explicit authorization.

## Phase 7.1, user-reported local acceptance (2026-12-23)
- Python 3.12.10, Streamlit 1.51.0, NumPy 2.0.2, Pillow 11.3.0.
- 1475 game records and 943 reference images passed digest checks.
- 28/28 frozen V3 query rankings and scores reproduced within the verifier tolerance;
  exact Top1 22/28, Top3 and Top5 28/28, V3.1 acceptance 28/28.
- 11/11 same-game dual candidates in Top3; 11/11 padded-thumbnail search regression.
- Local display checks: name/ID cards, 5- and 10-column gallery, CG+PG filter (333 games),
  and fullscreen open/close all passed after the runtime upgrade.
- Index build 4.78 seconds, warm retrieval median 0.38 seconds, maximum 0.40 seconds.
  Local timings do not include browser rendering or network time.
- These are repeat tests of frozen samples, not additional independent accuracy evidence.

## Phase 8 code and deployment constraints
- Preserve all image-search functions, references, data, paste component, ranking weights,
  and index normalization. Only operational display text and two deprecated width arguments
  change; use the supported width="stretch" API in Streamlit 1.51.
- Pin direct dependencies to the versions validated above. Do not force a platform-specific
  Python patch version in requirements.txt; choose Python 3.12 in Community Cloud Advanced settings.
- Existing three headless contract tests passed. Source parsing and exact comparison of
  all top-level search functions against Phase 7 passed; cloud runtime remains untested.
- app.py SHA256: cbe42703c68b9505194395065b4bb39d35b8d9eb5196afcaaec278421b541740.
- No reference or user-supplied query images or raw private reports are added.

## Independent cloud test
Create a NEW Community Cloud application using this branch and app.py (Python 3.12).
Use a separate subdomain, e.g. video-game-encyclopedia-phase8-test if available.
Do not edit, reboot, delete, or redeploy the existing production app.
Confirm dependencies, 1475 records / 943 indexed images, Top3/Top5, same-game cross-provider
results for the previously tested real screenshots, paste/upload/clear, name/ID search,
provider filtering, gallery 5/10, thumbnail sizing and fullscreen, copy, back-to-top.
If cloud verification passes, review PR scope and obtain explicit approval for production rollout.
