# X2 Stack Exchange set

Nov 29, 2026. Agent DSE, team RB. $0: anonymous Stack Exchange API v2.3, no model calls.

**TLDR:** `X2/se_items.parquet` holds **2,763 vote-gold pairs**, one per question, from 79 sites, questions posted Jul 1 to Oct 31,
2026: **1,530 from checkable-leaning sites and 1,233 from holistic-leaning sites**. 910 pass the SHP rule and 1,853 the loose rule.
The pull fit the anonymous quota in one day (255 requests of 300). Site class is only a prior. The type used in X2 comes from the
blind Claude labels (LBAT), which have not run yet. Both pools are well above the plan's target (800 CHECK, 500 HOL, 60 cal). The
open question is how many holistic-site questions the labels call HOLISTIC: the HOL target needs about 43% of them.

## Pull

- **Endpoint:** `search/advanced` with `fromdate` 2026-07-01 00:00 UTC, `todate` 2026-10-31 23:59:59 UTC (question creation),
  `answers=2` (at least 2 answers), page size 100, and a custom filter that returns question and answer markdown bodies, all answers,
  up and down votes and `closed_reason`.
- **Checkpoints:** every page saved raw to `X2/se_raw/<site>/p###.json` and `state.json` updated after each page (`se_pull.py`,
  resumable, file lock, stops at a quota reserve, honours `backoff`).
- **Gap fill:** paging by votes skipped 31 questions on 9 multi-page sites because scores moved between page requests. `se_fill.py`
  re-pulled those 9 sites sorted by creation date (`c###.json`). After the fill every site's unique question count equals the API
  `total`: 5,998 questions, none missing.
- **Account age:** one request per site gives the first user created on or after Jan 1, 2023 (`se_users.py`,
  `se_raw/user_thresholds.json`). Site user ids rise with creation date, so `w_new_acct` and `l_new_acct` are exact for site profiles.
  14 answers have no user id (deleted accounts).
- **Requests:** 1 filter, 1 test, 134 pull pages, 79 user thresholds, 40 gap fill. 45 left of today's 300. Votes are as of Nov 30,
  2026, 01:50 to 02:03 UTC.
- **Sites:** C2's 16 sites, the technical sites the plan names (Stack Overflow, superuser, unix, askubuntu, serverfault) and similar,
  plus advice, judgment, taste and language sites to widen the holistic pool. 99 sites queried, 79 gave at least one pair.
  `interpersonal` returned no questions in the window.

## Vote-gold rules (frozen in `se_build.py`)

1. **Window:** question created Jul 1 to Oct 31, 2026 UTC. 1,845 pairs (67%) fall in the Aug 11 slice (`aug11_slice`).
2. **Duplicates:** questions closed as duplicates are dropped (126). Questions closed for other reasons are kept, with
   `closed_reason` set (166 pairs).
3. **Answer eligibility:** answer markdown, HTML-unescaped, of 1 to 3,000 characters. Longer answers are not paired (2,336 of 17,169
   answers), never truncated. Answers with an image (`![...]` or `<img>`) are not paired (1,718 more), because a text judge cannot see
   them. Questions with images are kept and flagged (`q_image`, 329 pairs).
4. **Votes:** score is net votes (up minus down). The winner has score ≥ 3 and a higher score than the loser. Vote ratio r =
   winner / loser score, taken as infinite when the loser's score is 0 or below.
5. **SHP rule first:** r ≥ 2 and the winner was posted after the loser, so it won despite less exposure (Ethayarajh et al., ICML 2022).
6. **Loose rule if no SHP pair:** r ≥ 1.25 (vote gap of at least 25%).
7. **One pair per question.** Among pairs passing the first rule that applies, take the highest winner score, then the highest loser
   score (the closer pair), then the lowest answer ids.
8. **Order:** A or B by a hash of the uid. Gold is the index of the preferred response (`gold` 0 = A, 1 = B; `gold_ab`). A wins in
   49.5% of pairs.

Code asserts on the final file: unique uids and question ids, every rule above holds on every row.

## Counts by class

| | CHK sites | HOL sites | all |
|---|---:|---:|---:|
| sites with pairs | 29 | 50 | 79 |
| pairs | 1,530 | 1,233 | 2,763 |
| SHP rule / loose | 427 / 1,103 | 483 / 750 | 910 / 1,853 |
| Aug 11 slice | 1,016 | 829 | 1,845 |
| vote ratio 1.25 to 2× / 2 to 4× / over 4× | 440 / 546 / 544 | 275 / 520 / 438 | 715 / 1,066 / 982 |
| median winner / loser score | 5 / 2 | 6 / 2 | 5 / 2 |
| winner is the longer answer | 54.2% | 59.1% | 56.4% |
| winner accepted | 36.6% | 23.0% | 30.5% |
| answerer site profile from 2023 on: winner / loser | 16.4% / 25.8% | 17.5% / 22.9% | 16.9% / 24.5% |
| question with image | 208 | 121 | 329 |
| question over 5,000 characters | 63 | 17 | 80 |
| median question / answer characters | 1,100 / 980 | 927 / 983 | 1,017 / 981 |

- **Philosophy** is 220 of 1,233 holistic-site pairs (17.8%), under the plan's 20% cap before labels.
- **Length baseline:** "pick the longer answer" scores 56.4%. That is the floor for the plan's length-only secondary.
- **Account age:** losers are more often new profiles than winners (24.5% vs 16.9%), which fits AI-era answers getting fewer votes.

## Counts by site

Pairs, with SHP-rule pairs in parentheses.

**CHK sites (1,530):** `stackoverflow` 393 (106); `math` 323 (88); `physics` 181 (63); `electronics` 115 (41); `ell` 95 (21);
`puzzling` 63 (27); `codereview` 45 (8); `unix` 41 (10); `stats` 39 (11); `superuser` 32 (4); `askubuntu` 22 (5); `dba` 18 (5);
`aviation` 16 (1); `tex` 16 (4); `mathematica` 15 (7); `security` 14 (4); `crypto` 13 (4); `engineering` 12 (2); `retrocomputing`
12 (4); `mechanics` 11 (0); `astronomy` 10 (2); `chemistry` 10 (2); `serverfault` 9 (2); `cs` 8 (2); `space` 7 (2); `biology` 3 (1);
`earthscience` 3 (1); `economics` 2 (0); `skeptics` 2 (0).

**HOL sites (1,233):** `philosophy` 220 (107); `hermeneutics` 97 (39); `academia` 93 (40); `worldbuilding` 79 (38); `diy` 78 (23);
`law` 75 (25); `english` 46 (21); `rpg` 44 (19); `workplace` 42 (19); `music` 40 (11); `bicycles` 30 (8); `softwareengineering` 27
(16); `travel` 27 (8); `politics` 25 (13); `writing` 24 (7); `buddhism` 22 (10); `christianity` 21 (6); `german` 19 (7); `money` 19
(8); `russian` 18 (10); `scifi` 18 (3); `cooking` 17 (3); `hsm` 17 (6); `judaism` 17 (3); `chinese` 14 (4); `gaming` 14 (3);
`matheducators` 13 (5); `japanese` 11 (6); `french` 6 (0); `gardening` 6 (0); `boardgames` 5 (1); `opensource` 5 (1); `parenting` 5
(1); `photo` 5 (2); `hinduism` 4 (1); `literature` 4 (1); `woodworking` 4 (3); `history` 3 (0); `outdoors` 3 (0); `latin` 2 (0);
`lifehacks` 2 (0); `linguistics` 2 (2); `movies` 2 (1); `pets` 2 (1); `cseducators` 1 (1); `fitness` 1 (0); `graphicdesign` 1 (0);
`spanish` 1 (0); `sports` 1 (0); `ux` 1 (0).

The per-site funnel (questions, duplicates, answers over the cap, image answers, pairs) is in `X2/se_raw/funnel.json`.

## Cal and test (proposed for FRZ)

Split is not assigned here, because cells come from the Claude labels. Proposed rule, by hash so it is fixed now:
- **Classes:** CHECK = REASONING or MIXED, HOL = HOLISTIC (MIXED pools with REASONING, per the plan).
- **Cal:** in each class, the 30 items with the lowest `hrank`. 60 in total, never scored.
- **Test:** CHECK takes the next 800 by `hrank` (all, if fewer). HOL takes every remaining item, with philosophy capped at 20% of HOL
  test by dropping its highest-`hrank` items. Floor 600 / 400, and P1b's gate needs at least 300 per class.
- **Labels:** every pair gets a label, from the question text only (`question` = title plus body), as in BRIEF33.

## Columns

`uid` (u + 12 hex), `qid` and `qcluster` (one question per cluster), `subset` (site), `site_class` (CHK or HOL prior), `question`,
`response_a`, `response_b`, `gold`, `gold_ab`, `rule`, `w_score`, `l_score`, up and down votes for both, `vote_ratio` (capped at 1e6
when infinite), `ratio_bin`, `w_later`, `w_accepted`, `w_created`, `l_created`, `w_new_acct`, `l_new_acct`, `aug11_slice`,
`q_image`, `closed_reason`, `q_chars`, `a_chars`, `b_chars`, `w_longer`, `hrank`, `link`, `license` (CC BY-SA). Votes, gold and
links must not reach the labellers or judges.

## Limits

- **Recent questions have few votes.** Median winner score is 5, and 715 pairs sit in the weakest 1.25 to 2× band.
- **Image exclusion** removes many answers on `tex` (556 of 815) and some on `electronics` and `puzzling`.
- **Answer bodies may be edited after Oct 31.** Votes were cast on the versions people saw. Edit dates are not stored per pair.
- **Some 2026 answers are AI-written.** The account-age columns support the plan's secondary.

## Files

`X2/se_pull.py` (pull), `X2/se_fill.py` (gap fill), `X2/se_users.py` (account-age thresholds), `X2/se_build.py` (rules and parquet),
`X2/se_raw/` (raw pages, `state.json`, `funnel.json`, logs), `X2/se_items.parquet`.

<!-- done -->
