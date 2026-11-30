# Three-port hardware calibration

[Measurement #29](https://github.com/shunyaekam/oo-research/issues/29) asks for the phase-averaged return contrast in a symmetric three-port network, independently for two inputs. The public sources below give hardware precedents. A dataset satisfying its two-input, four-phase protocol and uncertainty requirements has yet to be identified.

| Source | What the hardware contributes | Limit for #29 |
| --- | --- | --- |
| [Suzuki et al., Optics Express (2006)](https://doi.org/10.1364/OE.14.002335) and [MIT RLE Progress Report 148, Fig. 4](https://www.rle.mit.edu/media/pr148/29.pdf#page=105) | Output coupling ratios at 1530 nm across straight coupling lengths for three designed spacings and two polarizations. The report attributes the near-zero return to fabrication asymmetry and describes appreciable transition-region coupling for the two narrower spacings. | Published traces for input 1. Physical length varies across devices. The figure provides neither independent phase calibration nor raw detector data or a simultaneous uncertainty analysis. |
| [Spagnolo et al., Nature Communications (2013)](https://doi.org/10.1038/ncomms2616) | A directly coupled three-waveguide tritter tuned for balanced splitting, followed by multiphoton interference measurements. | The reported coincidence scans vary input photon delays. The balance setting gives one operating point for the propagation phase. |
| [Ehrhardt et al., Science Advances (2021)](https://pmc.ncbi.nlm.nih.gov/articles/PMC7909875/) | A triangular array of three birefringent guides implements a six-mode triangular prism when polarization is included. | The experiment probes correlated-photon interference in the prism. Its paper and supplement do not establish a raw four-phase scan for the three-mode protocol. |

## Replay the published figure

Run from the repository root.

```sh
python3 lab-network/evidence/three-port/replay.py
```

The checked-in JSON records two manually picked marker triplets from the solid TM curves in Figure 4(a). It includes the source PDF hash, chart coordinates and wavelength. The original can be inspected with Poppler.

```sh
pdftoppm -f 105 -l 105 -scale-to 4000 -x 430 -y 2265 -W 805 -H 340 -png report.pdf panel
```

At zero straight interaction length the two off-port markers overlap at this resolution. At 7200 μm the three output fractions are approximately 0.03, 0.57, and 0.40. The script converts chart coordinates to coupling ratios and renormalizes their small rounding difference. It calculates the return-minus-mean-other contrast at each setting separately. The contrast changes from about 0.91 to −0.46. The latter setting even puts the plotted return below the ideal model's pointwise minimum of 1/9, consistent with the source's warning about asymmetry. These approximations document a substantial departure in the published figure. Plot resolution and experimental uncertainty are different quantities, and the figure alone cannot supply a confidence interval.

For a #29 decision, retain each device identifier and the mapping from controlled setting to independently calibrated phase. Request all three raw output channels, dark readings, detector response and input normalization, with repetitions for both launch ports. Agree the uncertainty procedure with the lab before viewing the readings and document which calibrations constrain asymmetry, detuning, and differential loss. The replay keeps the phase-average decision unavailable for the figure snapshot.
