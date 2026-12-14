# Naskah 115 Detik (14 Slide) — BSL + MO-BPBO International Conference Explainer

| # | Adegan (yang terlihat) | Kalimat VO (English) | Perkiraan detik |
|---|---|---|---|
| 1 | **Hook (Slide 14) & Overview:** Kurva Pareto Front + judul lengkap paper, lalu zoom out 14 slide | Optimal stock portfolios must balance expected return against market risk. Here is how our integrated framework solves this challenge. | 0.3 – 5.8 |
| 2 | **Slide 01 (Volatile Markets):** Grafik candlestick + persamaan `E[r_P]` & `Var(r_P)` | Financial markets constantly shift with macroeconomic conditions and investor behavior, making portfolio allocation challenging. | 6.0 – 12.4 |
| 3 | **Slide 02 (Mean-Variance Fragility):** Neraca miring + kartu error estimasi | Classical Mean-Variance models rely on historical data, making weights unstable when market expectations change. | 12.6 – 19.4 |
| 4 | **Slide 03 (Black–Scholes IV):** Rumus `C_i^BS`, `σ_i,IV = arg min ...` + kurva opsi | To capture forward-looking risk, we extract Black–Scholes implied volatility directly from observed option prices. | 19.6 – 26.6 |
| 5 | **Slide 04 (IV Covariance Matrix):** Matriks `Σ_IV = D_IV ρ D_IV` + bukti PSD | Combining implied volatilities with historical correlations produces a valid, positive semidefinite covariance matrix. | 26.8 – 33.8 |
| 6 | **Slide 05 (BL Prior & Views):** Prior `π_IV` & views `Q = P μ + ε` | Next, we compute market equilibrium returns as our prior, and model investor views with their uncertainties. | 34.0 – 41.0 |
| 7 | **Slide 06 (BSL Posterior):** Diagram fusi Bayesian `μ_BSL` & `M_BSL` | The Black–Scholes–Litterman model fuses both sources into an updated posterior return distribution. | 41.2 – 48.4 |
| 8 | **Slide 07 (MO-BPBO Formulation):** Formulasi MOOP `min F(w)` & inisialisasi `x_i^0` | We then formulate portfolio allocation as a bi-objective problem, initialized across a population of search agents. | 48.6 – 56.0 |
| 9 | **Slide 08 (Pareto & Prey Selection):** Dominasi Pareto, `CD(x_i)`, & `x_prey^t` | Using non-dominated sorting and crowding distance, MO-BPBO selects the least-crowded leader on the Pareto front as the guiding prey. | 56.2 – 63.8 |
| 10 | **Slide 09 (4 Movement Strategies):** Individual, Cooperative, Competition, & Relocation | Search agents explore and exploit via four predatory strategies: individual hunting, cooperative hunting, competition, and relocation jumps. | 64.0 – 71.8 |
| 11 | **Slide 10 (Elitist Selection):** `J^t = X^t ∪ Q^t`, `A^{t+1}`, & leader refresh | Elitist environmental selection preserves top solutions across generations and refreshes the guiding prey and swarm centroid. | 72.0 – 80.0 |
| 12 | **Slide 11 (FTSE-100 Data & Screening):** 4,465 opsi, 22 ADR, no-arbitrage bounds, Brent `< 10^-10` | For empirical validation, we screen four thousand four hundred sixty-five FTSE one hundred option contracts using no-arbitrage bounds and Brent inversion. | 80.2 – 88.4 |
| 13 | **Slide 12 (Repair Operators):** Simplex repair & NP-hard MIQP `O(N_asset log N_con)` | We enforce both convex simplex budgets and NP-hard cardinality constraints via an exact closed-form repair operator. | 88.6 – 97.0 |
| 14 | **Slide 13 (Setup & 8 Benchmarks) & Slide 14 (Pareto Front):** `r_f=0.04, δ=2.5, τ=0.05`, 8 MAs, `ε`-constraint + SLSQP | Benchmarked against eight multi-objective algorithms over thirty seeds, MO-BPBO achieves a well-distributed Pareto front of optimal portfolios. | 97.2 – 115.0 |

---

- **Total kata:** ~240 kata (kecepatan presenter konferensi internasional yang tenang & jelas: ±2,1 kata/detik → pas untuk 115 detik!)
- **Total karakter (perkiraan kredit ElevenLabs):** **~1.750 karakter**
