# FW Market

A local simulator of the Franke–Westerhoff DCA–HPM market. Two Mesa agents represent fundamentalists and chartists. Their market shares change every day.

## Start the app

Extract the entire [FW-Market.zip](https://github.com/malincik07/fw-market/releases/latest/download/FW-Market.zip) or clone this repository. Keep the files together, including the hidden `.streamlit` folder.

| System | Start |
| --- | --- |
| Windows 10/11 x64 | Double-click **run.bat**. |
| macOS, Apple Silicon or Intel | Double-click **run.command**. You can also run `sh run.sh` in Terminal from this folder. |
| Linux, x86-64 or ARM64 with glibc | Open a terminal in the folder and run `sh run.sh`. |

**First launch** needs an internet connection and can take several minutes. The launcher verifies the [uv](https://github.com/astral-sh/uv/releases/tag/0.14.0) download and installs Python 3.12.16 and the required packages in a user cache. No Python installation or administrator privileges are required. On Linux, have `tar`, `gzip`, `sha256sum` and either `curl` or `wget` available.

**Later launches** reuse the local environment while the requirements stay the same. You can share the same ZIP with another computer. Each machine prepares its own environment.

Streamlit opens in your browser. If it stays closed, open the local address printed in the terminal. Keep the terminal open while using the app and press Ctrl+C to stop the server.

## Try a comparison

Start with **Table 1**. Under **Strategy choice**, change **Herding** from 1.79 to 1.00. Keep seed 4101, click **Run simulation**, then open **Comparison**. Both scenarios use the same standard normal draws.

- **Market** shows price, daily log returns, 20-day rolling volatility and strategy shares. Drag over a chart to zoom, double-click to reset and use the camera to save a PNG.
- **Statistics** shows the nine moments for the full sample, a return histogram and two autocorrelation functions. Changing the chart window leaves these estimates unchanged.
- **Comparison** pairs Tables 1 and 7 when a preset is active. Editing a model parameter pairs the last selected preset with the custom market.
- **Monte Carlo** repeats that comparison. Set **First Monte Carlo seed** and **Replications** under **Simulation**, apply changes with **Run simulation**, then click **Run Monte Carlo**. Select the difference under **Estimates** for paired intervals.

**Reset** restores the chosen preset and default simulation settings. **Random** changes the single-run seed only. Parameter limits in the controls are practical input bounds.

## Replay a run

Use **Export → Save settings** to download the applied parameters, seeds and software versions. Select **Load settings** to restore the experiment. Run Monte Carlo again if needed. Use the same software versions for exact replay.

**Export** saves the current time series and moments as CSV. In Monte Carlo it saves the moments for each seed and the summary with standard errors and 95% intervals.

The default simulation discards 2,000 days and keeps 10,000. The single path uses seed 4101. Monte Carlo uses 50 pairs with seeds 4100–4149. These are project settings. Day 1 is the first retained close, and its return includes the move from the preceding close.

## Manual setup and notebook

The four experiments in `FW-Market.ipynb` use the same `market.py` as the app. Saved outputs are included. To rerun them, or if automatic setup is unavailable, install 64-bit Python 3.12 or 3.13 and open a terminal in this folder.

**Windows**

```bat
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```

**macOS and Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

For the notebook, use the same environment's Python executable in place of `python` below.

```sh
python -m pip install jupyterlab ipywidgets
python -m jupyterlab FW-Market.ipynb
```

To run the tests, use `python -m unittest discover -s tests -v` in that environment.

## Source

Franke, R. and Westerhoff, F. *Structural Stochastic Volatility in Asset Pricing Dynamics: Estimation and Model Contest*. [BERG Working Paper 78](https://hdl.handle.net/10419/45552) (2011), pp. 4–5 and 7–12, Tables 1 and 7 (pp. 12 and 27). [Journal version](https://doi.org/10.1016/j.jedc.2011.10.004) (2012).

The code uses the working paper's DCA–HPM estimates without re-estimation. The inverse Hill index uses the kth largest absolute return as its threshold (Appendix, p. 30). Autocorrelations use the full-sample mean and sum of squared deviations at each lag. Monte Carlo intervals describe sampling variation across seeds.
