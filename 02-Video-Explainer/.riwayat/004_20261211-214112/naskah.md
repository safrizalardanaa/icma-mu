# Naskah 90 Detik (11 Slide) — BSL + MO-BPBO Explainer (English, Male Professional)

| # | Adegan (yang terlihat) | Kalimat VO (English) | Perkiraan detik |
|---|---|---|---|
| 1 | **Hook (Slide 11) & Overview:** Kurva Pareto Front + judul lengkap paper, lalu zoom out 11 slide | Optimal stock portfolios must balance expected return against market risk. Here is how our integrated framework solves this challenge. | 0.3 – 5.8 |
| 2 | **Slide 01 (Volatile Markets):** Grafik candlestick + persamaan `E[r_P]` & `Var(r_P)` | Financial markets constantly shift with macroeconomic conditions and investor behavior, making portfolio allocation challenging. | 6.0 – 12.8 |
| 3 | **Slide 02 (Mean-Variance Fragility):** Neraca miring + kartu error estimasi | Classical Mean-Variance models rely on historical data, making weights unstable when market expectations change. | 13.0 – 20.0 |
| 4 | **Slide 03 (Black–Scholes IV):** Rumus `C_i^BS`, `σ_i,IV = arg min ...` + kurva opsi | To capture forward-looking risk, we extract Black–Scholes implied volatility directly from observed option prices. | 20.2 – 27.4 |
| 5 | **Slide 04 (IV Covariance Matrix):** Matriks `Σ_IV = D_IV ρ D_IV` + bukti PSD | Combining implied volatilities with historical correlations produces a valid, positive semidefinite covariance matrix. | 27.6 – 34.8 |
| 6 | **Slide 05 (BL Prior & Views):** Prior `π_IV = δ Σ_IV w*` & views `Q = P μ + ε` | Next, we compute market equilibrium returns as our prior, and model investor views with their uncertainties. | 35.0 – 42.2 |
| 7 | **Slide 06 (BSL Posterior):** Diagram fusi Bayesian `μ_BSL` & `M_BSL` | The Black–Scholes–Litterman model fuses both sources into an updated posterior return distribution. | 42.4 – 49.6 |
| 8 | **Slide 07 (MO-BPBO Formulation):** Formulasi MOOP `min F(w)` & inisialisasi `x_i^0` | We then formulate portfolio allocation as a bi-objective problem, initialized across a population of search agents. | 49.8 – 57.4 |
| 9 | **Slide 08 (Pareto & Prey Selection):** Dominasi Pareto, `CD(x_i)`, & `x_prey^t` | Using non-dominated sorting and crowding distance, MO-BPBO selects the least-crowded leader on the Pareto front as the guiding prey. | 57.6 – 65.2 |
| 10 | **Slide 09 (4 Movement Strategies):** Individual, Cooperative, Competition, & Relocation | Search agents explore and exploit via four predatory strategies: individual hunting, cooperative hunting, competition, and relocation jumps. | 65.4 – 73.4 |
| 11 | **Slide 10 (Elitist Selection) & Slide 11 (Pareto Front):** `J^t = X^t ∪ Q^t`, `A^{t+1}`, & kurva Pareto penuh | Finally, elitist environmental selection preserves top solutions across generations, yielding a diverse Pareto front of optimal portfolios. | 73.6 – 90.0 |

---

- **Total kata:** ~185 kata (kecepatan presenter konferensi yang tenang & jelas: ±2,1 kata/detik → pas untuk 90 detik!)
- **Total karakter (perkiraan kredit ElevenLabs):** **~1.350 karakter**
