"""Daily FEFO transitions. Vectors index independent store/product pairs."""

import numpy as np
from dataclasses import dataclass


@dataclass(frozen=True)
class State:
    lots: tuple  # earliest expiry first, last bucket includes today's receipts
    pipeline: tuple  # due today first


def positive(x):
    if not np.isfinite(x).all() or np.any(x < 0):
        raise ValueError("quantity must be finite and nonnegative")
    return x


def consume(lots, receipt, demand):
    left = []
    for i, lot in enumerate(lots):
        available = lot + (receipt if i == len(lots) - 1 else 0)
        taken = np.minimum(available, demand)
        left.append(available - taken)
        demand = demand - taken
    return tuple(left[1:] + [np.zeros_like(receipt)]), demand, left[0]


def proposal(state, forecast, lead, reserve=0):
    """Forecast is a daily level at this origin. Age usable supply up to arrival."""
    if type(lead) is not int or not 1 <= lead <= len(state.pipeline):
        raise ValueError("invalid lead")
    positive(forecast)
    positive(reserve)
    lots = state.lots
    for receipt in state.pipeline[: lead - 1]:
        lots, _, _ = consume(lots, receipt, forecast)
    return np.maximum(0, forecast + reserve - sum(lots) - state.pipeline[lead - 1])


def step(state, order, transit, demand, injection=0):
    if (
        not state.lots
        or type(transit) is not int
        or not 1 <= transit <= len(state.pipeline)
    ):
        raise ValueError("invalid state or transit")
    for x in (*state.lots, *state.pipeline, demand, order, injection):
        positive(x)
        if np.shape(x) and np.shape(x) != np.shape(demand):
            raise ValueError("unaligned quantities")
    queue = list(state.pipeline)
    queue[transit - 1] = queue[transit - 1] + order
    receipt = queue.pop(0)
    queue.append(np.zeros_like(receipt))
    lots, unmet, expired = consume(state.lots, receipt + injection, demand)
    sold = demand - unmet
    closing = sum(lots)
    error = sum(state.lots) + injection + receipt - sold - expired - closing
    pending = sum(queue)
    if any(
        np.max(np.abs(x)) > 1e-8
        for x in (
            error,
            sold + unmet - demand,
            sum(state.pipeline) + order - receipt - pending,
        )
    ):
        raise ArithmeticError("balance failure")
    return State(lots, tuple(queue)), dict(
        receipts=receipt,
        fulfilled=sold,
        unmet=unmet,
        expired=expired,
        closing=closing,
        stockouts=(unmet > 1e-8).astype(float),
        ordered=order,
        exposure=(sum(state.lots) + injection + receipt + closing) / 2,
    )


def ratio(a, b):
    return float(a / b) if b else None


def score(t, n, days):
    return dict(
        fill=ratio(t["fulfilled"], t["fulfilled"] + t["unmet"]),
        service=1 - t["stockouts"] / n,
        frequency=t["stockouts"] / n,
        wasteRate=ratio(t["expired"], t["opening"] + t["receipts"]),
        average=t["exposure"] / n,
        turnover=ratio(t["fulfilled"] * days, t["exposure"]),
    )
