"""Held-out pilot figures, exported as scalable vectors for the HTML report."""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

FIGURES = Path(__file__).resolve().parents[2] / 'reports' / 'figures'
INK = '#23354a'
PUBLISHED = '#50657c'
EVOLVED = '#a94b12'
CALIBRATED = '#643cab'
EMPTY = '#c1cbd4'


def axes(height):
    fig, ax = plt.subplots(figsize=(8.5, height), layout='constrained')
    ax.spines[['top', 'right', 'left']].set_visible(False)
    ax.spines['bottom'].set_color('#a9b4bd')
    ax.tick_params(axis='both', length=0, colors=INK, pad=6)
    ax.grid(axis='x', color='#e3e8ec')
    ax.set_axisbelow(True)
    return fig, ax


def save(fig, name):
    FIGURES.mkdir(parents=True, exist_ok=True)
    path = FIGURES / (name + '.svg')
    with matplotlib.rc_context({'svg.fonttype': 'none', 'svg.hashsalt': name}):
        fig.savefig(path, metadata={'Date': None})
    plt.close(fig)
    return 'figures/' + path.name


def accuracy(groups, methods, name):
    fig, ax = axes(3.1 if len(groups)==2 else 3.7)
    for i, (method, color) in enumerate(methods):
        ys = [j + (i-(len(methods)-1)/2)*0.24 for j in range(len(groups))]
        vals = [values[i]*100 for _, values in groups]
        ax.barh(ys, vals, height=0.19, label=method, color=color)
        for y, value in zip(ys, vals):
            ax.text(value+1, y, f'{value:.1f}%', va='center', color=INK, fontsize=10)
    ax.set_yticks(range(len(groups)), [label for label, _ in groups])
    ax.invert_yaxis()
    ax.set_xlim(0, 113)
    ax.set_xticks(range(0,101,25))
    ax.xaxis.set_major_formatter(PercentFormatter(100))
    ax.set_xlabel('Held-out balanced accuracy')
    ax.legend(loc='lower left', bbox_to_anchor=(0,1.01), ncol=len(methods), frameon=False)
    return save(fig, name)


def gains(groups):
    fig, ax = axes(2.6)
    ax.axvline(0, color=INK, lw=1)
    for y, (_, gain, (low, high)) in enumerate(groups):
        ax.errorbar(gain, y, xerr=[[gain-low],[high-gain]], fmt='o', color=EVOLVED,
                    capsize=5, markersize=8, lw=2)
        ax.annotate(f'{gain:+.1f}', (gain,y), xytext=(0,10),
                    textcoords='offset points', ha='center', color=INK)
    ax.set_yticks(range(len(groups)), [g[0] for g in groups])
    ax.set_ylim(len(groups)-0.6, -0.7)
    ax.set_xlim(-1, max(g[2][1] for g in groups)+2)
    ax.set_xlabel('Change in held-out balanced accuracy (percentage points)')
    return save(fig, 'python-pilot-paired-gains')


def evolution_branches(candidates, winner):
    from matplotlib.colors import LinearSegmentedColormap
    from statistics import mean

    assert len(candidates) == 13
    fig, ax = plt.subplots(figsize=(9, 3.1), layout='constrained')
    palette = LinearSegmentedColormap.from_list('scores', ['#fff7ed', '#a94b12'])
    scores = [100 * c['score'] for c in candidates]
    values, labels = [], []
    parent = 0
    for first in (1, 5, 9):
        children = scores[first:first+4]
        values.append(children + [mean(children)])
        name = f'Round {(first-1)//4+1}'
        source = 'published' if parent == 0 else f'edit {parent}'
        labels.append(f'{name}\nParent: {source} ({scores[parent]:.0f}%)')
        parent = min(range(first+4), key=lambda i: (-scores[i], len(candidates[i]['criteria'])))
    assert candidates[parent]['criteria'] == winner['criteria']
    ax.imshow(values, cmap=palette, vmin=75, vmax=100, aspect='auto')
    for r, row in enumerate(values):
        for col, value in enumerate(row):
            score = f'{value:.2f}'.rstrip('0').rstrip('.') + '%'
            label = score if col == 4 else f'Edit {4*r+col+1}\n{score}'
            ax.text(col, r, label, ha='center', va='center',
                    color='white' if value >= 90 else INK,
                    weight='bold' if col == 4 else 'normal')
    ax.axvline(3.5, color='white', lw=5)
    ax.set_xticks(range(5), ['Sibling 1','Sibling 2','Sibling 3','Sibling 4','Round mean'])
    ax.xaxis.tick_top()
    ax.set_yticks(range(3), labels)
    ax.tick_params(length=0, pad=7)
    ax.spines[:].set_visible(False)
    return save(fig, 'python-evolution-branch-scores')


def all_edit_trajectory(scores):
    from statistics import mean
    fig, (ax, by_round) = plt.subplots(1,2,figsize=(11.0,4.1),layout='constrained',
                                       gridspec_kw={'width_ratios':[2.4,1]})
    for panel in (ax,by_round):
        panel.set_ylim(72,102)
        panel.set_yticks(range(75,101,5))
        panel.yaxis.set_major_formatter(PercentFormatter(100))
        panel.grid(axis='y',color='#e0e6e8')
        panel.spines[['top','right']].set_visible(False)
    for i in (4.5,8.5):
        ax.axvline(i,color='#bcc7ce',lw=.9)
    for x,label in [(2.5,'Round 1'),(6.5,'Round 2'),(10.5,'Round 3')]:
        ax.text(x,100.8,label,ha='center',fontsize=9)
    for field,label,color,marker in [('development','Development',PUBLISHED,'s'),
                                     ('test','Held out',EVOLVED,'o')]:
        offset=-.12 if field=='development' else .12
        ax.scatter([r['edit']+offset for r in scores],[100*r[field] for r in scores],
                   color=color,marker=marker,s=35,label=label,zorder=3)
        means=[mean(100*r[field] for r in scores if r['round']==k) for k in (1,2,3)]
        by_round.plot([1,2,3],means,color=color,marker=marker)
    ax.set_xticks(range(13),['Orig.']+[str(i) for i in range(1,13)])
    ax.set_ylabel('Balanced accuracy')
    ax.set_xlabel('Frozen edit')
    by_round.set_xticks([1,2,3])
    by_round.set_xlabel('Evolution round')
    by_round.set_title('Mean of four siblings',fontsize=11)
    ax.legend(loc='lower right',ncol=2,frameon=True)
    return save(fig,'python-all-edits-heldout')
