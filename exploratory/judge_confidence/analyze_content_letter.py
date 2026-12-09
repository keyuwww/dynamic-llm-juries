#!/usr/bin/env python3
"""
Split each judge's A-vs-B evidence into a content part and a letter part, layer by layer, and test a PriDe-style
letter-prior correction.

For a pair (X, Y), let z_ab be the A-minus-B score with X shown first and z_ba the same with Y shown first (stored
final log-prob gaps at the output; the exact two-way logit lens of analyze_layers.py at earlier layers). Then
    content c = (z_ab - z_ba) / 2     > 0 favours X whatever letter it carries
    letter  l = (z_ab + z_ba) / 2     > 0 favours the letter A whatever response it labels
and z_ab = c + l, z_ba = -c + l exactly. The verdict flips under the swap exactly when |l| > |c|, so a flip is the
letter part outweighing the content part. Content is oriented to gold (c_gold > 0 favours the gold answer).

C1 Output split      Per cell (outcome R/W/F x level): |c|, |l|, share with c_gold > 0. For flips: does the content
                     part favour gold (the judge leans right but the letter overrides it) or sit near zero?
C2 Layer split       Same split at every layer from the logit lens (each layer scaled by the sd of z over items and
                     orders), as trajectories by cell; depth at which each part reaches half its final mean size.
C3 Prior correction  Subtract a letter prior from both orders' logits: one global constant estimated label-free from
                     a random 5% of pairs (PriDe's budget; 50 draws, scored on the other 95%), the same per
                     benchmark, and the full per-item correction (content only, i.e. averaging the two orders).
                     Accuracy, flip rate, confident errors (top-third confidence and wrong in both orders, thirds
                     within benchmark), and AUROC of each pass's confidence for its correctness.
Output: experiments/cross_benchmark/results/confident_errors/probes/content_letter_<model>.json
Usage: python experiments/judge_confidence/analyze_content_letter.py [--models qwen3.5-4b,...]
"""
import argparse, json

import numpy as np

from analyze_state_probes import OUT, LEVELS, auc, load
from analyze_layers import MODELS, logit_lens

CELLS = [o + L[0].upper() for L in LEVELS for o in "RWF"]


def cell_of(S):
    return (S.outcome + S.level.str[0].str.upper()).values


def boot_share(x, G, n=500, seed=0):
    """Mean of x with a bootstrap CI that resamples question groups."""
    ug = np.unique(G)
    ix = {g: np.where(G == g)[0] for g in ug}
    rng = np.random.default_rng(seed)
    bs = [x[np.concatenate([ix[g] for g in rng.choice(ug, len(ug))])].mean() for _ in range(n)]
    return [float(x.mean()), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


def split(S, zab, zba):
    sgn = 2 * S.gold_ab.values - 1                      # +1 when X (first shown in 'ab') is the gold answer
    c, l = (zab - zba) / 2, (zab + zba) / 2
    return c * (sgn if c.ndim == 1 else sgn[:, None]), l


def output_split(S):
    cg, l = split(S, S.ld_ab.values, S.ld_ba.values)
    cells, G, out = cell_of(S), S.group.values, {}
    # an exact tie (logit gap 0, from bf16 rounding) counts as a B pick, as in load(); then |l| == |c| exactly
    tie = np.isclose(np.abs(l), np.abs(cg))
    assert np.array_equal((np.abs(l) > np.abs(cg))[~tie], (S.outcome.values == "F")[~tie]), "flip should be |l| > |c|"
    for k in CELLS:
        m = cells == k
        if m.sum() < 5:
            continue
        out[k] = dict(n=int(m.sum()), abs_content=float(np.median(np.abs(cg[m]))), abs_letter=float(np.median(np.abs(l[m]))),
                      letter_A_share=float(np.mean(l[m] > 0)),
                      content_favours_gold=boot_share((cg[m] > 0).astype(float), G[m]),
                      content_over_letter=float(np.median(np.abs(cg[m]) / (np.abs(l[m]) + 1e-9))))
    f = S.outcome.values == "F"
    # is the letter push larger when there is less content evidence? sign toward the judge's usual letter
    from scipy.stats import spearmanr
    lu = l * np.sign(np.median(l))
    rho = float(spearmanr(np.abs(cg), lu).correlation)
    print(f"  C1 Spearman(|content|, letter toward usual letter) {rho:+.3f}")
    print("  C1 output split (median |content|, |letter|, share content favours gold):")
    for k, v in out.items():
        print(f"     {k}: n {v['n']:4d}  |c| {v['abs_content']:6.2f}  |l| {v['abs_letter']:6.2f}  A-share {v['letter_A_share']:.2f}  "
              f"c>gold {v['content_favours_gold'][0]:.2f} [{v['content_favours_gold'][1]:.2f}, {v['content_favours_gold'][2]:.2f}]")
    return dict(cells=out, flip_rate=float(f.mean()), letter_A_share_all=float(np.mean(l > 0)), rho_content_letter=rho, n_ties=int(tie.sum()))


def layer_split(model, S, X):
    (Zab, Zba), chk = logit_lens(model, S, X)
    Zab[:, -1], Zba[:, -1] = S.ld_ab.values, S.ld_ba.values  # exact output at the last position
    sd = np.r_[Zab, Zba].std(0) + 1e-9                         # per-layer scale, so layers are comparable
    cg, l = split(S, Zab / sd, Zba / sd)
    cells, nL, out = cell_of(S), Zab.shape[1], {}
    for k in CELLS:
        m = cells == k
        if m.sum() < 5:
            continue
        lsign = np.sign(l[m][:, -1:])                           # orient letter to the letter finally favoured
        mc, ml = cg[m].mean(0), (l[m] * lsign).mean(0)
        out[k] = dict(n=int(m.sum()), content_gold=mc.tolist(), letter=ml.tolist(),
                      content_gold_share=np.mean(cg[m] > 0, 0).tolist(),
                      mid_content_gold=float(mc[nL // 3: 2 * nL // 3].mean()))
    # when does each part take its final, item-level form? correlation over all pairs with the output's part
    rc = [float(np.corrcoef(cg[:, i], cg[:, -1])[0, 1]) for i in range(nL)]
    rl = [float(np.corrcoef(l[:, i], l[:, -1])[0, 1]) for i in range(nL)]
    first = lambda r: float(np.argmax(np.array(r) >= 0.5) / (nL - 1))  # noqa: E731
    print(f"  C2 depth where the layer's part correlates >= 0.5 with the output's: content {first(rc):.2f}, "
          f"letter {first(rl):.2f}")
    for k in ("FH", "WH", "RH", "FM"):
        if k in out:
            print(f"  C2 {k}: mid-third content toward gold {out[k]['mid_content_gold']:+.3f} sd")
    return dict(cells=out, n_layers=nL, lens_check=chk, corr_content=rc, corr_letter=rl,
                depth_content=first(rc), depth_letter=first(rl))


def metrics(S, zab, zba):
    """Accuracy, flips, confident errors and confidence AUROC for a pair of (possibly corrected) logit gaps."""
    g = S.gold_ab.values == 1                                   # X better
    pick_ab, pick_ba = zab > 0, zba <= 0                        # True = picked X; a tie is a B pick, as in load()
    r_ab, r_ba = pick_ab == g, pick_ba == g
    flip = pick_ab != pick_ba
    conf = (np.abs(zab) + np.abs(zba)) / 2
    lv = np.zeros(len(S), bool)
    for b in S.bench.unique():
        m = (S.bench == b).values
        lv[m] = conf[m] >= np.quantile(conf[m], 2 / 3)
    hw = lv & ~r_ab & ~r_ba
    y = np.r_[r_ab, r_ba].astype(int)
    return dict(acc=float(y.mean()), flip=float(flip.mean()), conf_err=int(hw.sum()), conf_err_share=float(hw.mean()),
                conf_auc=auc(y, np.r_[np.abs(zab), np.abs(zba)]))


def prior_correction(S, n_draws=50, frac=0.05, seed=0):
    zab, zba = S.ld_ab.values.astype(float), S.ld_ba.values.astype(float)
    n, rng = len(S), np.random.default_rng(seed)
    res = dict(original=metrics(S, zab, zba))
    # full per-item correction: the letter part removed exactly (= average the two orders)
    c = (zab - zba) / 2
    res["content_only"] = metrics(S, c, -c)
    for name, by in (("prior_global", None), ("prior_bench", "bench")):
        draws = []
        for _ in range(n_draws):
            cal = np.zeros(n, bool)
            cal[rng.choice(n, max(2, int(frac * n)), replace=False)] = True
            l = (zab + zba) / 2
            if by is None:
                p = np.full(n, l[cal].mean())
            else:
                p = np.zeros(n)
                for b in S.bench.unique():
                    mb = (S.bench == b).values
                    p[mb] = l[cal & mb].mean() if (cal & mb).any() else l[cal].mean()
            ev = ~cal
            draws.append(metrics(S[ev].reset_index(drop=True), zab[ev] - p[ev], zba[ev] - p[ev]))
        res[name] = {k: float(np.nanmean([d[k] for d in draws])) for k in draws[0]}
    # how the original confident errors and confident flips fare under the content-only verdict
    cg, _ = split(S, zab, zba)
    cells = cell_of(S)
    res["content_only_right"] = {k: float(np.mean(cg[cells == k] > 0)) for k in ("FH", "FM", "FL", "WH", "WM")
                                 if (cells == k).sum() > 0}
    print("  C3 " + "; ".join(f"{k}: acc {v['acc']:.3f} flip {v['flip']:.3f} conf-err {v['conf_err']:.0f} "
                              f"AUROC {v['conf_auc']:.3f}" for k, v in res.items() if isinstance(v, dict) and 'acc' in v))
    print("     content-only verdict right on original:", {k: round(v, 2) for k, v in res["content_only_right"].items()})
    return res


def run(model):
    print(model, flush=True)
    S, X = load(model, per_order=("verdict",), mean_positions=())
    res = dict(model=model, n_pairs=len(S))
    res["C1"] = output_split(S)
    res["C2"] = layer_split(model, S, X)
    res["C3"] = prior_correction(S)
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(OUT / f"content_letter_{model}.json", "w"), default=lambda v: None if v != v else float(v))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=",".join(MODELS))
    for m in ap.parse_args().models.split(","):
        run(m)
