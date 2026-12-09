#!/usr/bin/env python3
"""
Layer-by-layer view of confident errors (HW) vs confident right answers (HR), on the forced-verdict activations
from probe_states_modal.py. Same cells as analyze_state_probes.py (own forced verdicts, within-model thirds).

L1 Separability per layer   W vs R within each level, at b_end and verdict (order-averaged, centred within
                            benchmark). Two probes, grouped
                            5-fold CV by question: mass-mean (difference of standardised class means) and
                            PCA(32) + logistic. Permutation null for the best layer (max over layers, 200 label
                            shuffles, mass-mean) so the peak is not cherry-picked. Text baseline for reference.
L2 Logit lens               Per order, per layer: final RMSNorm, then (w_A - w_B) . h with the model's own unembedding
                            rows (fetch_lens_weights.py). Aligned so that > 0 favours the answer finally picked,
                            averaged over both orders (cancels letter bias). Checked against the stored final logits.
L3 Probe lens               Per layer, a logistic probe (cross-fitted, all pairs) trained to read the final A/B pick
                            from that layer; a learned stand-in for a tuned lens, reliable in early layers too.
                            For both lenses: mean support by layer and cell, the share of HW / HR pairs whose mean
                            support over the middle third of depth favours the other answer ("overturned late"), the
                            commitment depth (first layer after which the lens agrees with the pick to the end),
                            and AUROC of each layer's lens support for HW vs HR (no training on HW / HR labels).
L4 Directions               Per layer: cosine between the error directions (mean W - mean R) at high and at low
                            confidence, with split-half reliability of each; HW position on the LW -> HR axis.
L5 Added value             Within high confidence: does a layer's W-vs-R probe add to the model's own confidence
                            (mean P of the picked answer)? Per layer, a logistic combiner of logit(confidence) and the
                            mass-mean probe score, trained on inner out-of-fold scores (nested CV); AUROC vs
                            confidence alone, with a bootstrap CI of the gain at a depth fixed in advance (0.75).
F1 Flips                    Flip (different answer when the order is swapped) vs consistent, within each level, per
                            layer, from one order's activations (q_end, b_end, verdict); same probes, permutation null
                            and text baseline as L1, plus that order's own confidence and the gain over it.
F2 Flips beyond the output  Same labels; nested CV of that order's output features (signed A-vs-B logit, its size,
                            letter picked, benchmark) alone vs plus the layer's probe; gain at 0.75 depth. F2t adds the
                            item's text features to the comparator (mid and high only).
Outputs: experiments/cross_benchmark/results/confident_errors/probes/layers_<model>.json
Usage: python experiments/judge_confidence/analyze_layers.py [--models qwen3.5-4b,...]
"""
import argparse, json

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from analyze_state_probes import HERE, OUT, LEVELS, auc, baseline_auc, boot_ci, folds, load, text_feats

LENS = HERE / "results" / "lens_weights"
MODELS = ["qwen3.5-4b", "qwen3.5-9b", "gpt-oss-20b", "gpt-oss-120b"]
N_PERM = 200


def massmean_scores(Xl, y, fo):
    """Out-of-fold mass-mean scores for every layer at once. Xl: (n, L, h) float32."""
    s = np.full((len(y), Xl.shape[1]), np.nan)
    for k in np.unique(fo):
        tr, te = fo != k, fo == k
        if y[tr].sum() < 3 or (1 - y[tr]).sum() < 3:
            continue
        mu, sd = Xl[tr].mean(0), Xl[tr].std(0) + 1e-6
        Z = (Xl[tr] - mu) / sd
        d = Z[y[tr] == 1].mean(0) - Z[y[tr] == 0].mean(0)               # (L, h)
        s[te] = np.einsum("nlh,lh->nl", (Xl[te] - mu) / sd, d)
    return s


def logit_scores(Xl, y, fo, l):
    s = np.full(len(y), np.nan)
    for k in np.unique(fo):
        tr, te = fo != k, fo == k
        if y[tr].sum() < 3:
            continue
        m = make_pipeline(StandardScaler(), PCA(n_components=min(32, tr.sum() - 1), random_state=0),
                          LogisticRegression(C=0.05, max_iter=3000)).fit(Xl[tr][:, l], y[tr])
        s[te] = m.predict_proba(Xl[te][:, l])[:, 1]
    return s


def layer_aucs(y, S):
    return [auc(y[~np.isnan(S[:, l])], S[~np.isnan(S[:, l]), l]) for l in range(S.shape[1])]


def separability(S, X, F):
    out = []
    for p in ("b_end", "verdict"):
        for L in LEVELS:
            m = (S.level == L).values & S.outcome.isin(["W", "R"]).values
            y, G, Xl = (S.outcome[m] == "W").astype(int).values, S.group.values[m], X[p][m]
            fo = folds(G, 5, 0)
            mm = layer_aucs(y, massmean_scores(Xl, y, fo))
            lg = [auc(y, logit_scores(Xl, y, fo, l)) for l in range(Xl.shape[1])]
            rng = np.random.default_rng(1)
            null = []
            for _ in range(N_PERM):
                yp = rng.permutation(y)
                null.append(np.nanmax(layer_aucs(yp, massmean_scores(Xl, yp, fo))))
            best = int(np.nanargmax(mm))
            out.append(dict(position=p, level=L, n_w=int(y.sum()), n_r=int((1 - y).sum()), massmean=mm, logistic=lg,
                            best_layer=best, best_auc=mm[best], perm_p=float((np.sum(np.array(null) >= mm[best]) + 1)
                                                                            / (N_PERM + 1)),
                            null95=float(np.percentile(null, 95)), baseline=baseline_auc(F[m], y, G)))
            print(f"  L1 {p:7s} {L:4s} best layer {best} mass-mean {mm[best]:.3f} (null95 {out[-1]['null95']:.3f}, "
                  f"p {out[-1]['perm_p']:.3f}); logistic max {np.nanmax(lg):.3f}; baseline {out[-1]['baseline']:.3f}",
                  flush=True)
    return out


def logit_lens(model, S, X):
    w = np.load(LENS / f"{model}.npz")
    d, g, eps, off = w["w_a"] - w["w_b"], w["norm"], float(w["eps"]), float(w["norm_offset"])
    Z = {}
    for o in ("ab", "ba"):
        h = X["verdict_" + o].astype(np.float32)                          # (n, L, h)
        hn = h / np.sqrt((h ** 2).mean(-1, keepdims=True) + eps) * (off + g)
        Z[o] = hn @ d
        Z[o + "_raw"] = h[:, -1] @ d
        Z[o][:, -1] = Z[o + "_raw"]                                       # the last hidden state is already normed
    chk = {}
    for o in ("ab", "ba"):
        ld = S["ld_" + o].values
        chk[o] = dict(corr=float(np.corrcoef(Z[o][:, -1], ld)[0, 1]),
                      sign_agree=float(np.mean(np.sign(Z[o][:, -1]) == np.sign(ld))))
    return (Z["ab"], Z["ba"]), chk


def probe_lens(S, X):
    """Per layer, out-of-fold P(letter A) from a probe trained on the final pick; returned as logits."""
    n, L = len(S), X["verdict_ab"].shape[1]
    fo = folds(S.group.values, 5, 0)
    out = {o: np.full((n, L), np.nan) for o in ("ab", "ba")}
    for l in range(L):
        Xa, Xb = X["verdict_ab"][:, l].astype(np.float32), X["verdict_ba"][:, l].astype(np.float32)
        for k in range(5):
            tr, te = fo != k, fo == k
            Xt = np.r_[Xa[tr], Xb[tr]]
            yt = np.r_[S.ld_ab.values[tr] > 0, S.ld_ba.values[tr] > 0].astype(int)
            m = make_pipeline(StandardScaler(), PCA(n_components=64, random_state=0),
                              LogisticRegression(C=0.05, max_iter=3000)).fit(Xt, yt)
            out["ab"][te, l] = m.decision_function(Xa[te])
            out["ba"][te, l] = m.decision_function(Xb[te])
    return out["ab"], out["ba"]


def lens_summary(S, Zab, Zba, name):
    """Support for the finally picked answer, averaged over orders; trajectory metrics by cell."""
    sup = (np.sign(S.ld_ab.values)[:, None] * Zab + np.sign(S.ld_ba.values)[:, None] * Zba) / 2
    L = sup.shape[1]
    mid = slice(L // 3, 2 * L // 3)
    agree = sup > 0
    # commitment depth: first layer from which the lens agrees with the pick through the last layer
    tail = np.flip(np.cumprod(np.flip(agree, 1), 1), 1).astype(bool)
    commit = np.where(tail.any(1), tail.argmax(1), L) / (L - 1)
    cells = {}
    for c in ["LW", "LR", "MW", "MR", "HW", "HR"]:
        m = ((S.level.str[0].str.upper() + S.outcome) == c).values
        if m.sum() == 0:
            continue
        cells[c] = dict(n=int(m.sum()), mean=np.nanmean(sup[m], 0).tolist(),
                        q25=np.nanpercentile(sup[m], 25, 0).tolist(), q75=np.nanpercentile(sup[m], 75, 0).tolist(),
                        overturned=float(np.mean(sup[m][:, mid].mean(1) < 0)), commit=float(np.mean(commit[m])))
    hm = (S.level == "high").values & S.outcome.isin(["W", "R"]).values
    y, G = (S.outcome[hm] == "W").astype(int).values, S.group.values[hm]
    # lower support for the pick = more internal doubt; AUROC of (-support) for W, per layer
    per_layer = [auc(y, -sup[hm, l]) for l in range(L)]
    lm = (S.level == "low").values & S.outcome.isin(["W", "R"]).values
    per_layer_low = [auc((S.outcome[lm] == "W").astype(int).values, -sup[lm, l]) for l in range(L)]
    com = auc(y, commit[hm])
    ov = auc(y, -sup[hm][:, mid].mean(1))
    best = int(np.nanargmax(per_layer))
    lo, hi = boot_ci(y, -sup[hm, best], G)
    print(f"  {name}: HW overturned mid {cells['HW']['overturned']:.2f} vs HR {cells['HR']['overturned']:.2f}; "
          f"commit depth HW {cells['HW']['commit']:.2f} vs HR {cells['HR']['commit']:.2f} (AUROC {com:.3f}); "
          f"best layer {best} AUROC {per_layer[best]:.3f} [{lo:.2f}, {hi:.2f}]", flush=True)
    return dict(cells=cells, auc_high=per_layer, auc_low=per_layer_low, auc_commit=com, auc_overturn=ov,
                best_layer=best, best_auc=per_layer[best], best_ci=[lo, hi])


def directions(S, X):
    Xv = X["verdict"]
    rng = np.random.default_rng(0)

    def diff(mw, mr):
        return Xv[mw].mean(0) - Xv[mr].mean(0)                              # (L, h)

    def cos(a, b):
        return (a * b).sum(-1) / (np.linalg.norm(a, axis=-1) * np.linalg.norm(b, axis=-1) + 1e-9)

    def cell(c):
        return ((S.level.str[0].str.upper() + S.outcome) == c).values

    def split_half(c1, c2, n=20):
        a, b = np.where(cell(c1))[0], np.where(cell(c2))[0]
        r = []
        for _ in range(n):
            pa, pb = rng.permutation(a), rng.permutation(b)
            h1 = Xv[pa[:len(a) // 2]].mean(0) - Xv[pb[:len(b) // 2]].mean(0)
            h2 = Xv[pa[len(a) // 2:]].mean(0) - Xv[pb[len(b) // 2:]].mean(0)
            r.append(cos(h1, h2))
        return np.mean(r, 0)
    dh, dl = diff(cell("HW"), cell("HR")), diff(cell("LW"), cell("LR"))
    cross = cos(dh, dl)
    rh, rl = split_half("HW", "HR"), split_half("LW", "LR")
    # LW -> HR axis per layer, positions of HW and MW (in-sample means; the cross-fitted version is B4)
    ax = Xv[cell("HR")].mean(0) - Xv[cell("LW")].mean(0)
    pos = {c: (((Xv[cell(c)].mean(0) - Xv[cell("LW")].mean(0)) * ax).sum(-1) / (ax ** 2).sum(-1)).tolist()
           for c in ["MW", "HW", "LR", "MR"]}
    # disattenuated cosine: divide by the geometric mean of the split-half reliabilities (Spearman-Brown corrected)
    sb = lambda r: 2 * np.clip(r, 1e-6, None) / (1 + np.clip(r, 1e-6, None))
    return dict(cos_high_low=cross.tolist(), rel_high=rh.tolist(), rel_low=rl.tolist(),
                cos_disatt=(cross / np.sqrt(sb(rh) * sb(rl))).tolist(), axis_pos=pos)


def added_value(S, X, depth=0.75, n_boot=500):
    m = (S.level == "high").values & S.outcome.isin(["W", "R"]).values
    y, G, Xl = (S.outcome[m] == "W").astype(int).values, S.group.values[m], X["verdict"][m]
    c = np.log(S.conf.values[m] / (1 - S.conf.values[m] + 1e-9) + 1e-9)
    return gain_over_conf(y, G, Xl, c, depth, n_boot, "L5")


def gain_over_conf(y, G, Xl, c, depth=0.75, n_boot=500, tag=""):
    """AUROC of (logit confidence + per-layer mass-mean probe), nested CV, vs confidence alone (low c = positive)."""
    fo = folds(G, 5, 0)
    nL = Xl.shape[1]
    comb = np.full((len(y), nL), np.nan)
    for k in range(5):
        tr, te = fo != k, fo == k
        inner = massmean_scores(Xl[tr], y[tr], folds(G[tr], 4, 1))         # out-of-fold scores on the training part
        mu, sd = Xl[tr].mean(0), Xl[tr].std(0) + 1e-6
        Z = (Xl[tr] - mu) / sd
        d = Z[y[tr] == 1].mean(0) - Z[y[tr] == 0].mean(0)
        test = np.einsum("nlh,lh->nl", (Xl[te] - mu) / sd, d)
        for l in range(nL):
            ok = ~np.isnan(inner[:, l])
            f = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
            f.fit(np.c_[c[tr][ok], inner[ok, l]], y[tr][ok])
            comb[te, l] = f.predict_proba(np.c_[c[te], test[:, l]])[:, 1]
    base = auc(y, -c)
    curve = [auc(y, comb[:, l]) for l in range(nL)]
    l0 = int(round(depth * (nL - 1)))
    ug = np.unique(G)
    ix = {g: np.where(G == g)[0] for g in ug}
    rng = np.random.default_rng(0)
    gains = []
    for _ in range(n_boot):
        i = np.concatenate([ix[g] for g in rng.choice(ug, len(ug))])
        if 0 < y[i].sum() < len(i):
            gains.append(auc(y[i], comb[i, l0]) - auc(y[i], -c[i]))
    lo, hi = np.percentile(gains, [2.5, 97.5])
    print(f"  {tag} confidence alone {base:.3f}; + layer {l0} probe {curve[l0]:.3f} (gain {curve[l0] - base:+.3f}, "
          f"95% CI {lo:+.3f} to {hi:+.3f}); best layer {int(np.nanargmax(curve))} {np.nanmax(curve):.3f}", flush=True)
    return dict(conf_auc=base, combined=curve, layer=l0, gain=curve[l0] - base, gain_ci=[float(lo), float(hi)])


def massmean_fast(Z, y, fo):
    """Mass-mean on activations already standardised over the whole subset (label-free), so label permutations only
    recompute class means. Z: (n, L, h) float32."""
    s = np.full((len(y), Z.shape[1]), np.nan)
    for k in np.unique(fo):
        tr, te = fo != k, fo == k
        y1 = y[tr] == 1
        if y1.sum() < 3 or (~y1).sum() < 3:
            continue
        d = Z[tr][y1].mean(0) - Z[tr][~y1].mean(0)
        s[te] = np.einsum("nlh,lh->nl", Z[te], d)
    return s


def flips(S, X, F, n_perm=100, positions=("q_end", "b_end", "verdict")):
    """F1: flip vs consistent (right or wrong in both orders) within each level, from ONE order's forward pass.
    Order-averaged activations would mix both passes, and at the verdict they encode whether the two picks share a
    letter, which is the flip itself; one order asks whether a single pass already shows the item is fragile."""
    out = []
    for o in ("ab", "ba"):
        for p in positions:
            for L in LEVELS:
                m = (S.level == L).values & (S.q_clean.values if p == "q_end" else True)
                y, G = (S.outcome[m] == "F").astype(int).values, S.group.values[m]
                Xl = X[p + "_" + o][m].astype(np.float32)
                for b in S.bench[m].unique():
                    mb = (S.bench[m] == b).values
                    Xl[mb] -= Xl[mb].mean(0)
                fo = folds(G, 5, 0)
                Z = (Xl - Xl.mean(0)) / (Xl.std(0) + 1e-6)
                mm = layer_aucs(y, massmean_fast(Z, y, fo))
                pa = S["p_a_" + o].values[m]
                c1 = np.maximum(pa, 1 - pa)
                c = np.log(c1 / (1 - c1 + 1e-9) + 1e-9)
                best = int(np.nanargmax(mm))
                lg = auc(y, logit_scores(Xl, y, fo, best))                   # logistic only at the mass-mean best layer
                r = dict(order=o, position=p, level=L, n_f=int(y.sum()), n_c=int((1 - y).sum()), massmean=mm,
                         logistic_at_best=lg, best_layer=best, best_auc=mm[best], conf_auc=auc(y, -c), baseline=baseline_auc(F[m], y, G))
                if o == "ab":
                    rng = np.random.default_rng(1)
                    null = [np.nanmax(layer_aucs(yp, massmean_fast(Z, yp, fo)))
                            for yp in (rng.permutation(y) for _ in range(n_perm))]
                    r.update(null95=float(np.percentile(null, 95)),
                             perm_p=float((np.sum(np.array(null) >= mm[best]) + 1) / (n_perm + 1)))
                    if p != "q_end":
                        r["gain"] = gain_over_conf(y, G, Xl, c, tag=f"F1 {p} {L}")
                print(f"  F1 {o} {p:7s} {L:4s} n_F {r['n_f']:3d} best layer {best} mass-mean {mm[best]:.3f} "
                      f"(null95 {r.get('null95', float('nan')):.3f}); logistic there {lg:.3f}; "
                      f"own conf {r['conf_auc']:.3f}; baseline {r['baseline']:.3f}", flush=True)
                out.append(r)
    return out


def out_feats(ld, bench):
    """Everything the output of one pass shows: signed A-vs-B logit, its size, the letter picked, benchmark."""
    return np.c_[ld, np.abs(ld), ld > 0, pd.get_dummies(bench).values.astype(float)]


def gain_over_outputs(y, G, Z, O, depth=0.75, n_boot=500):
    """Nested CV: logistic on output features O alone vs O + the layer's mass-mean probe score. Z standardised."""
    fo = folds(G, 5, 0)
    nL = Z.shape[1]
    base, comb = np.full(len(y), np.nan), np.full((len(y), nL), np.nan)
    mk = lambda: make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=3000))  # noqa: E731
    for k in range(5):
        tr, te = fo != k, fo == k
        base[te] = mk().fit(O[tr], y[tr]).predict_proba(O[te])[:, 1]
        inner = massmean_fast(Z[tr], y[tr], folds(G[tr], 4, 1))
        y1 = y[tr] == 1
        test = np.einsum("nlh,lh->nl", Z[te], Z[tr][y1].mean(0) - Z[tr][~y1].mean(0))
        for l in range(nL):
            ok = ~np.isnan(inner[:, l])
            comb[te, l] = mk().fit(np.c_[O[tr][ok], inner[ok, l]], y[tr][ok]).predict_proba(np.c_[O[te], test[:, l]])[:, 1]
    b = auc(y, base)
    curve = [auc(y, comb[:, l]) for l in range(nL)]
    l0 = int(round(depth * (nL - 1)))
    ug = np.unique(G)
    ix = {g: np.where(G == g)[0] for g in ug}
    rng = np.random.default_rng(0)
    gains = []
    for _ in range(n_boot):
        i = np.concatenate([ix[g] for g in rng.choice(ug, len(ug))])
        if 0 < y[i].sum() < len(i):
            gains.append(auc(y[i], comb[i, l0]) - auc(y[i], base[i]))
    lo, hi = np.percentile(gains, [2.5, 97.5])
    return dict(output_auc=b, combined=curve, layer=l0, gain=curve[l0] - b, gain_ci=[float(lo), float(hi)])


def flips_vs_outputs(S, X, F=None, levels=LEVELS):
    """F2: does one pass's hidden state predict a flip beyond what that pass outputs (letter, logit, benchmark)?
    With F (text features), the comparator also gets the item's text features (F2t)."""
    out = []
    for o in ("ab", "ba"):
        for p in ("b_end", "verdict"):
            for L in levels:
                m = (S.level == L).values
                y, G = (S.outcome[m] == "F").astype(int).values, S.group.values[m]
                Xl = X[p + "_" + o][m].astype(np.float32)
                for b in S.bench[m].unique():
                    mb = (S.bench[m] == b).values
                    Xl[mb] -= Xl[mb].mean(0)
                Z = (Xl - Xl.mean(0)) / (Xl.std(0) + 1e-6)
                O = out_feats(S["ld_" + o].values[m], S.bench.values[m])
                if F is not None:
                    O = np.c_[O, F[m]]
                r = dict(order=o, position=p, level=L, **gain_over_outputs(y, G, Z, O))
                print(f"  F2{'t' if F is not None else ''} {o} {p:7s} {L:4s} outputs alone {r['output_auc']:.3f}; + layer {r['layer']} probe "
                      f"{r['combined'][r['layer']]:.3f} (gain {r['gain']:+.3f}, 95% CI {r['gain_ci'][0]:+.3f} to "
                      f"{r['gain_ci'][1]:+.3f}); best layer {int(np.nanargmax(r['combined']))} {np.nanmax(r['combined']):.3f}",
                      flush=True)
                out.append(r)
    return out


def run_flips2t(model):
    print(model, flush=True)
    S, X = load(model, per_order=("b_end", "verdict"), mean_positions=())
    f = OUT / f"layers_{model}.json"
    res = json.load(open(f))
    res["F2t"] = flips_vs_outputs(S, X, text_feats(S), levels=("mid", "high"))
    json.dump(res, open(f, "w"), default=lambda v: None if v != v else float(v))


def run_flips2(model):
    print(model, flush=True)
    S, X = load(model, per_order=("b_end", "verdict"), mean_positions=())
    f = OUT / f"layers_{model}.json"
    res = json.load(open(f))
    res["F2"] = flips_vs_outputs(S, X)
    res["F2t"] = flips_vs_outputs(S, X, text_feats(S), levels=("mid", "high"))
    json.dump(res, open(f, "w"), default=lambda v: None if v != v else float(v))


def run_flips(model):
    print(model, flush=True)
    S, X = load(model, per_order=("q_end", "b_end", "verdict"), mean_positions=())
    F = text_feats(S)
    f = OUT / f"layers_{model}.json"
    res = json.load(open(f))
    res["F1"] = flips(S, X, F)
    json.dump(res, open(f, "w"), default=lambda v: None if v != v else float(v))


def run_flips_q(model):
    """Redo only the F1 q_end rows on pairs where q_end precedes every answer (see analyze_state_probes.load)."""
    print(model, flush=True)
    S, X = load(model, per_order=("q_end",), mean_positions=())
    f = OUT / f"layers_{model}.json"
    res = json.load(open(f))
    res["F1"] = [r for r in res.get("F1", []) if r["position"] != "q_end"] + flips(S, X, text_feats(S), positions=("q_end",))
    json.dump(res, open(f, "w"), default=lambda v: None if v != v else float(v))


def center(S, X):
    # centre within benchmark: HW and HR differ in benchmark mix, which a probe could otherwise read
    for p in ("b_end", "verdict"):
        for b in S.bench.unique():
            m = (S.bench == b).values
            X[p][m] -= X[p][m].mean(0)


def run_added(model):
    print(model, flush=True)
    S, X = load(model)
    center(S, X)
    f = OUT / f"layers_{model}.json"
    res = json.load(open(f))
    res["L5"] = added_value(S, X)
    json.dump(res, open(f, "w"), default=lambda v: None if v != v else float(v))


def run(model):
    print(model, flush=True)
    S, X = load(model, per_order=("verdict",))
    F = text_feats(S)
    center(S, X)
    res = dict(model=model, n_pairs=len(S), n_layers=int(X["verdict"].shape[1]))
    res["L1"] = separability(S, X, F)
    (Zab, Zba), res["lens_check"] = logit_lens(model, S, X)
    print("  logit-lens check (corr with stored final logit diff):", res["lens_check"], flush=True)
    res["L2"] = lens_summary(S, Zab, Zba, "logit lens")
    Pab, Pba = probe_lens(S, X)
    res["L3"] = lens_summary(S, Pab, Pba, "probe lens")
    res["L4"] = directions(S, X)
    res["L5"] = added_value(S, X)
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(OUT / f"layers_{model}.json", "w"), default=lambda v: None if v != v else float(v))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=",".join(MODELS))
    ap.add_argument("--only-added", action="store_true", help="add L5 to existing layers_<model>.json")
    ap.add_argument("--only-flips", action="store_true", help="add F1 (flip vs consistent) to layers_<model>.json")
    ap.add_argument("--only-flips2", action="store_true", help="add F2 (flips beyond the output) to layers_<model>.json")
    ap.add_argument("--only-flips-q", action="store_true", help="redo F1 q_end rows on clean pairs only")
    ap.add_argument("--only-flips2t", action="store_true", help="add F2t (F2 with text features too)")
    a = ap.parse_args()
    for m in a.models.split(","):
        (run_added if a.only_added else run_flips if a.only_flips else run_flips_q if a.only_flips_q else
         run_flips2 if a.only_flips2 else
         run_flips2t if a.only_flips2t else run)(m)
