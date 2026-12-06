# LaTeX

`spawn_latex` shows formulas as solid 3D characters. LaTeX doesn't need to be installed.

```python
from ue_spawn import spawn_latex
from unreal_engine import FVector

spawn_latex(r'\int_{-\infty}^{\infty} e^{-x^2}\,dx = \sqrt{\pi}',
            location=FVector(0, 0, 300))
```

Click a formula to edit its source; ++ctrl+enter++ or ++escape++ when done.

## More examples

```python
spawn_latex(r'x = \frac{-b \pm \sqrt{b^2-4ac}}{2a}')
spawn_latex(r'\begin{pmatrix} \cos\theta & -\sin\theta \\ \sin\theta & \cos\theta \end{pmatrix}')
spawn_latex(r'|x| = \begin{cases} \textcolor{skyblue}{x} & \text{if } x \ge 0 \\ '
            r'\textcolor{orange}{-x} & \text{otherwise} \end{cases}')
spawn_latex(r'Let $f:\mathbb{C}\to\mathbb{C}$ be \textbf{entire} and bounded.')
```

## Options

| Option | Does |
| --- | --- |
| `size` | UU per em |
| `depth` | Thickness in UU (default 0.18 em) |
| `color` | Linear RGB; `\color{...}` and `\textcolor{...}{...}` work in the source |
| `anchor` | What sits at `location`: `'bottom'` (lower left), `'baseline'` or `'center'` |
| `edit` | Start editing at once |

`spawn_focused_latex()` puts an empty formula in front of you, ready to type. The proxy (`actor.get_py_proxy()`) has `set_source()`, `source`, `errors`, `edit()` and `finish()`.

## In the tests

Copied from the code when this site is built. `LATEX_EXAMPLES` in `test_spawn.py` lists the formulas it shows.

::: test Content/Scripts/test_spawn.py test_latex open
