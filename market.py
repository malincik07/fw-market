"""Franke and Westerhoff, BERG 78, Section 3 and Tables 1 and 7."""

import math
from dataclasses import dataclass, replace

import mesa
import numpy as np
import pandas as pd
from scipy.stats import t


@dataclass(frozen=True)
class Parameters:
    phi: float = 0.12
    chi: float = 1.50
    sigma_f: float = 0.758
    sigma_c: float = 2.087
    alpha_0: float = -0.327
    alpha_n: float = 1.79
    alpha_p: float = 18.43
    mu: float = 0.01
    beta: float = 1.0
    fundamental: float = 100.0
    initial_price: float = 100.0
    initial_f: float = 0.5


TABLE_1 = Parameters()
TABLE_7 = replace(TABLE_1, alpha_0=-0.336, alpha_n=1.839, alpha_p=19.671,
                  sigma_f=0.708, sigma_c=2.147)


class Trader(mesa.Agent):
    """One agent represents the average order of a strategy."""

    def __init__(self, market, response, sigma):
        super().__init__(market)
        self.response = response
        self.sigma = sigma

    def demand(self, signal):
        return self.response * signal + self.sigma * self.random.gauss(0, 1)


class Market(mesa.Model):
    def __init__(self, params, seed):
        super().__init__(seed=seed)
        self.params = params
        self.fundamentalist = Trader(self, params.phi, params.sigma_f)
        self.chartist = Trader(self, params.chi, params.sigma_c)
        self.gap = math.log(params.initial_price / params.fundamental)
        self.change = 0.0
        self.f = params.initial_f

    def step(self):
        p = self.params
        f = self.f
        demand_f = self.fundamentalist.demand(-self.gap)
        demand_c = self.chartist.demand(self.change)

        # Both decisions use the price and shares before today's trade.
        attraction = p.alpha_n * (2 * f - 1) + p.alpha_0 + p.alpha_p * self.gap**2
        self.f = 1 / (1 + math.exp(-p.beta * attraction))
        self.change = p.mu * (f * demand_f + (1 - f) * demand_c)
        self.gap += self.change
        if not -690 < self.gap < 690:
            raise ValueError("The price path is unstable. Reduce price impact or trader responses.")


def simulate(params=TABLE_1, seed=4101, days=10_000, warmup=2_000):
    market = Market(params, seed)
    for _ in range(warmup):
        market.step()

    rows = []
    for _ in range(days):
        f = market.f
        market.step()
        rows.append((market.gap, 100 * market.change, f, 1 - f))

    data = pd.DataFrame(rows, columns=["log_gap", "return_pct", "fundamentalists", "chartists"])
    data.index = pd.RangeIndex(1, days + 1, name="day")
    data["price"] = params.fundamental * np.exp(data.log_gap)
    return data


def acf(values, max_lag=100):
    x = np.asarray(values, dtype=float)
    if len(x) <= max_lag:
        raise ValueError("The series must be longer than the largest lag.")
    if np.ptp(x) == 0:
        return np.full(max_lag, np.nan)
    x = x - x.mean()
    total = np.sum(x**2)
    return np.array([np.sum(x[k:] * x[:-k]) / total for k in range(1, max_lag + 1)])


def moments(data):
    """The nine moments in Section 2.1, including the smoothing in footnote 5."""
    r = data.return_pct.to_numpy()
    v = np.abs(r)
    tail = np.sort(v)[::-1]
    k = round(0.05 * len(tail))
    threshold = tail[k - 1]  # The kth largest observation, Appendix, p. 30.
    hill = np.mean(np.log(tail[:k]) - np.log(threshold)) if threshold > 0 else np.nan
    rho = acf(v, 101)
    result = {
        "Return ACF (1)": acf(r, 1)[0],
        "Inverse Hill index": hill,
        "Mean absolute return (%)": v.mean(),
        "Absolute return ACF (1)": rho[:2].mean(),
    }
    for lag in (5, 10, 25, 50, 100):
        result[f"Absolute return ACF ({lag})"] = rho[lag - 2:lag + 1].mean()
    return pd.Series(result)


def monte_carlo(scenarios, first_seed=4100, runs=50, days=10_000, warmup=2_000):
    rows = []
    for seed in range(first_seed, first_seed + runs):
        for name, params in scenarios.items():
            path = simulate(params, seed, days, warmup)
            rows.append({"seed": seed, "scenario": name, **moments(path)})
    return pd.DataFrame(rows).set_index(["seed", "scenario"])


def summarize(results):
    """Confidence intervals across seeds. Subtract paired observations first."""
    samples = {name: results.xs(name, level="scenario")
               for name in results.index.unique("scenario")}
    if len(samples) == 2:
        a, b = samples
        samples[f"{b} − {a}"] = samples[b] - samples[a]

    tables = {}
    for name, sample in samples.items():
        mean = sample.mean(skipna=False)
        se = sample.sem(skipna=False)
        margin = t.ppf(0.975, len(sample) - 1) * se
        tables[name] = pd.DataFrame({"Mean": mean, "SE": se, "Lower 95%": mean - margin,
                                     "Upper 95%": mean + margin})
    return pd.concat(tables, names=["Scenario", "Moment"])
