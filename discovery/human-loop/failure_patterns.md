# Failure patterns for a research interview

| What went wrong | What changes on the next run |
| --- | --- |
| A short, convincing decay curve hid a slow excitation. | Try to reproduce the readings with a model whose lowest energy is different. [Earlier control](../../checks/yang_mills/transfer_moments.py) |
| A finite-time energy estimate was read as a lower bound. | Write the direction of the inequality and check it on a known spectrum. [Source trace](../../checks/yang_mills/spectral-support.md) |
| A single probe was treated as covering every field excitation. | Name the probe, state the scope of its conclusion, and identify possible invisible modes. [Hidden-mode example](../../checks/yang_mills/hidden_mode.py) |

After the interview, add a row only if the feedback reveals a repeatable mistake or a test that would catch it. Record a scientific hunch as the next experiment's hypothesis. Keep an unanswered question open.
