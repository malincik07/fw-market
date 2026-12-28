"""Checks for the DCA–HPM model and its Streamlit interface."""

import math
import random
import unittest
from dataclasses import replace

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from market import Market, TABLE_1, TABLE_7, moments, monte_carlo, simulate, summarize


class MarketTests(unittest.TestCase):
    def test_baseline(self):
        path = simulate(TABLE_1, 4101)
        self.assertAlmostEqual(path.price.iloc[0], 112.8288445864)
        self.assertEqual(len(path), 10_000)
        expected = [0.002763, 0.2720, 0.674463, 0.147621, 0.147453, 0.148771,
                    0.129163, 0.108713, 0.073854]
        np.testing.assert_allclose(moments(path), expected, atol=0.00005)

    def test_inverse_hill_uses_kth_largest_value(self):
        data = pd.DataFrame({"return_pct": -np.arange(1, 120)})
        expected = sum(math.log(i / 114) for i in range(114, 120)) / 6
        self.assertAlmostEqual(moments(data)["Inverse Hill index"], expected)

    def test_table_7_timing(self):
        params = replace(TABLE_7, initial_price=110, initial_f=0.3)
        market = Market(params, 9)
        self.assertEqual(len(market.agents), 2)
        market.change = -0.02
        market.step()
        rng = random.Random(9)
        gap = math.log(1.1)
        df = -0.120 * gap + 0.708 * rng.gauss(0, 1)
        dc = 1.500 * -0.02 + 2.147 * rng.gauss(0, 1)
        attraction = -0.336 + 1.839 * (-0.4) + 19.671 * gap**2
        self.assertAlmostEqual(market.f, 1 / (1 + math.exp(-attraction)))
        self.assertAlmostEqual(market.gap, gap + 0.01 * (0.3 * df + 0.7 * dc))

    def test_price_and_warmup(self):
        params = replace(TABLE_7, fundamental=80, initial_price=120)
        path = simulate(params, 43, 500, 0)
        np.testing.assert_allclose(path.price, 120 * np.exp(path.return_pct.cumsum() / 100))
        np.testing.assert_allclose(path.chartists + path.fundamentalists, 1)
        np.testing.assert_array_equal(path.iloc[100:], simulate(params, 43, 400, 100))

    def test_same_shocks(self):
        path = simulate(TABLE_1, 27, 300, 0)
        other = simulate(replace(TABLE_1, alpha_n=0), 27, 300, 0)
        np.testing.assert_array_equal(path.iloc[:2], other.iloc[:2])
        self.assertFalse(path.equals(other))
        pd.testing.assert_frame_equal(path, simulate(TABLE_1, 27, 300, 0))
        self.assertFalse(path.equals(simulate(TABLE_1, 28, 300, 0)))

    def test_paired_estimates(self):
        results = monte_carlo({"A": TABLE_1, "B": TABLE_7}, 12, 4, 400, 100)
        self.assertEqual(results.shape, (8, 9))
        expected = results.xs("B", level=1) - results.xs("A", level=1)
        diff = summarize(results).loc["B − A"]
        np.testing.assert_allclose(diff["SE"], expected.sem())
        np.testing.assert_allclose(diff["Mean"], expected.mean())
        np.testing.assert_allclose(diff["Upper 95%"], expected.mean() + 3.182446305 * expected.sem())

    def test_no_shocks(self):
        flat = simulate(replace(TABLE_1, sigma_f=0, sigma_c=0), days=200)
        values = moments(flat)
        self.assertEqual(values["Mean absolute return (%)"], 0)
        self.assertEqual(values.isna().sum(), 8)

    def test_streamlit(self):
        app = AppTest.from_file("app.py", default_timeout=60).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.title[0].value, "Franke–Westerhoff")
        self.assertEqual(len(app.get("plotly_chart")), 4)
        app.selectbox(key="calibration").select("Table 7").run()
        next(button for button in app.button if button.label == "Run simulation").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["active"]["sigma_f"], TABLE_7.sigma_f)
