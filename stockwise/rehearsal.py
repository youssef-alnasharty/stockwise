"""Synthetic contract rehearsal. No file reader or real-data entry point."""

import numpy as np
from .inventory import positive, ratio, State, proposal, step


def rehearse(history, labels, dates, keys):
    if tuple(keys) != ("fixture-A", "fixture-B") or list(dates) != list(range(1, 8)):
        raise ValueError("synthetic keys and contiguous dates required")
    if np.shape(history) != (28, 2) or np.shape(labels) != (7, 2):
        raise ValueError("incomplete")
    past = positive(np.asarray(history, dtype=float))
    actual = positive(np.asarray(labels, dtype=float))
    frozen = np.repeat(past[-7:].mean(0)[None, :], 7, axis=0)
    rolling = []
    z = np.zeros(2)
    state = State((z, z), (z,))
    for i in range(14, 35):
        level = past[i - 7 : i].mean(0)
        order = proposal(state, level, 1)
        if i >= 28:
            rolling.append(level)
            past = np.vstack([past, actual[i - 28]])
        state, _ = step(state, order, 1, past[i])

    def metrics(pred):
        err = np.array(pred) - actual
        return dict(
            wape=ratio(abs(err).sum(), actual.sum()),
            bias=ratio(err.sum(), actual.sum()),
            mae=abs(err).mean(),
            n=err.size,
        )

    return metrics(rolling), metrics(frozen), rolling


def final_run():
    raise PermissionError("No approved holdout runner in P4")
