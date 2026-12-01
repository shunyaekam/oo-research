# Yang–Mills research interview · Round one

**Abstract.** Could two fields give exactly the same early readings even if only one has a minimum excitation energy? This is a toy experiment about what the readings can establish. Aryan delegated the choice of the first test.

**Spec.** Fix the time step and normalize each signal to one at time zero. Construct two nonnegative energy distributions. One must have a positive lowest energy. The other must reach arbitrarily close to zero without putting any weight at zero. Compare their signals at times 0, 1, 2 and 3 in exact arithmetic, then predict time 4. Applied the [failure patterns](failure_patterns.md) before drawing conclusions.

![Equal readings through time three followed by two visibly different tails](../../checks/yang_mills/human-loop/signal.png)

| Model | Lowest excitation energy, in inverse time-step units | Signal at 0, 1, 2, 3 | Signal at 4 |
| --- | ---: | --- | ---: |
| A · two allowed energies | 0.237401… | 1, 1/2, 1/3, 1/4 | 7/36 |
| B · continuous energies | Arbitrarily close to 0 | 1, 1/2, 1/3, 1/4 | 1/5 |

~~~mermaid
flowchart TD
    A["Same four exact readings"] --> B["Two allowed energies"]
    A --> C["Energies down to zero"]
    B --> D["Later signal fades faster"]
    C --> E["Later signal fades more slowly"]
~~~

**Why these models?** A component with energy E keeps a fraction x = exp(−E) of its signal at each step. Model A has equal weights on x = (1 ± 1/√3)/2. Its largest x is below one, so even its slowest component fades at a definite rate. Model B spreads its weight uniformly over 0 < x < 1, so it includes components that fade as slowly as you like. Its signal at time t is the integral of x to the power t, or 1/(t+1). The two-point choice in A matches the first four moments of B exactly. The equality at time zero is the normalization. [Code and exact checks](../../checks/yang_mills/human-loop/moments.py)

**Decision.** Four exact samples cannot distinguish these two models. A fifth separates this pair. Establishing a Yang–Mills gap requires an argument from the dynamics of the actual field that constrains every sufficiently late time and covers all probes. [Physics target](../../checks/yang_mills/spectral-support.md)

**Interview.** Which choice in the experiment should we challenge, and why? A sentence or voice note is enough. If you delegate the choice, the next question is what property of the actual field could rule out a tail like B. The next round should record your idea, what would falsify it, and what the test changed.
