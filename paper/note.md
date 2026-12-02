# A selection-matched audit of record leverage

Fix a station, analysis window, and set of return periods. For each complete summer, let $X_i$ be its maximum homogenized daily maximum temperature. The audit asks how far a return-level estimate moves when the hottest observed summer is withheld, and how large that movement typically is when the same record-selection rule is applied to the reference samples. The case series, inclusion flags, and full-precision estimates are archived with the results. [Station data and provenance](../data/README.md) · [Annual maxima](../validation/kamloops-summer-maxima.csv) · [Case results](../validation/case.json)

## Distribution and estimators

Write $Z=(X-\mu)/\sigma$ with $\sigma>0$ and use the convention $F(x)=\exp\{-(1+\xi Z)^{-1/\xi}\}$ on $1+\xi Z>0$. The Gumbel limit at $\xi=0$ is $F(x)=\exp\{-\exp(-Z)\}$. Negative shape gives upper endpoint $\mu-\sigma/\xi$, and positive shape gives lower endpoint $\mu-\sigma/\xi$. With $g(p)=-\log(-\log p)$, the quantile is

$$
Q(p)=\mu+\sigma h_\xi(g(p)),\qquad
h_\xi(g)=
\begin{cases}
(\exp(\xi g)-1)/\xi,&\xi\ne0,\\
g,&\xi=0 .
\end{cases}
$$

The return level is $z_T=Q(1-1/T)$ for $T>1$. A return level here is a fitted summer-maximum quantile at the specified conditions. The shape in this note has the opposite sign from SciPy's shape argument. [GEV reference implementation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.genextreme.html)

For ordered observations $x_{(1)}\le\cdots\le x_{(n)}$, the sample probability-weighted moments are

$$
b_r=\frac1n\sum_{i=r+1}^n
\frac{\binom{i-1}{r}}{\binom{n-1}{r}}x_{(i)},\qquad r=0,1,2 .
$$

Set $\ell_1=b_0$, $\ell_2=2b_1-b_0$, and $\ell_3=6b_2-6b_1+b_0$. For $\xi<1$, the GEV population equations are

$$
\lambda_1=\mu+\sigma\frac{\Gamma(1-\xi)-1}{\xi},\qquad
\lambda_2=\sigma\Gamma(1-\xi)\frac{2^\xi-1}{\xi},\qquad
\frac{\lambda_3}{\lambda_2}=2\frac{3^\xi-1}{2^\xi-1}-3 .
$$

The ratio is strictly increasing in $\xi$. After adding three and dividing by two, it is the ratio of the integrals of $\exp(\xi u)$ over $[0,\log 3]$ and $[0,\log 2]$. Its log derivative is the difference of the corresponding weighted means of $u$ and is positive. The GEV fit solves the ratio equation for $\widehat\xi$ using $\ell_3/\ell_2$, then solves the first two equations for scale and location. At $\xi=0$ the moments are $\lambda_1=\mu+\gamma\sigma$ and $\lambda_2=\sigma\log2$, with Euler's constant $\gamma$. The two-parameter Gumbel fit uses those equations directly. L-moment fits are compared quantity by quantity against an independent implementation, including the finite endpoint and the return levels. [Probability-weighted moment derivation](https://www.stat.cmu.edu/technometrics/80-89/VOL-27-03/v2703251.pdf) · [Independent comparisons](../validation/independent-lmom.csv)

## Record leverage and finite-sample reference

Let $j=\operatorname{argmax}_i X_i$, breaking ties at the earliest row, and fit again after deleting row $j$. The reported temperature change is $\widehat z_T-\widehat z_T^{(-j)}$. Its signed standardized version is

$$
D_T=\frac{\widehat z_T-\widehat z_T^{(-j)}}{\widehat\sigma}.
$$

The denominator is the full-sample scale. For a positive affine transformation $a+bX$, the L-moment fit transforms location and scale to $a+b\widehat\mu$ and $b\widehat\sigma$, with shape unchanged. The deleted row is unchanged. Both the numerator and denominator are multiplied by $b$, leaving $D_T$ invariant. Thus, at fixed generating shape $\xi$, the iid stationary reference can use zero location and unit scale. Each simulated sample reselects its maximum and refits both samples. [Audit implementation](../src/record_leverage/audit.py)

For one predeclared period and shape, let $D_0$ be the observed score and $D_1,\ldots,D_B$ independent reference scores. The Monte Carlo p-value is

$$
p_{\xi,T}=\frac{1+\sum_{b=1}^B \mathbf{1}\{D_b\ge D_0\}}{B+1}.
$$

Under the specified iid model, invariance makes the scores exchangeable when the reference is drawn independently of the observed sample. With distinct scores, the descending rank of the observed score is uniform on $\{1,\ldots,B+1\}$, so rejection at level $\alpha$ has probability $\lfloor(B+1)\alpha\rfloor/(B+1)$. This probability averages jointly over the observed data and the simulated reference. Conditioning on a realized reference can give a different rejection rate. The software draws a fresh reference by default and returns the seed for replay. The archived case uses a named fixed seed. [Monte Carlo rank and nuisance-parameter theory](https://jeanmariedufour.research.mcgill.ca/Dufour_2006_JE_MCT.pdf) · [Repeated-reference experiment](../validation/REVIEW_STUDY.md)

With ties, weak comparison charges every equal reference score against rejection, so the p-value is at least the randomized rank p-value. The score sorts all observations after subtracting the sample minimum, which gives identical floating-point computations for permutations of a sample. Conceptually apply one extended scoring rule to all samples, assigning $+\infty$ on fit failure. The implementation counts failed reference scores in the upper tail and abstains on a failed observation for that model. With the same validity rule applied symmetrically, abstention only removes possible rejections from the conservative rank test. A finite L-moment fit that excludes an input from fitted support is a separate adequacy warning and still has a defined deletion score. [Reference-bank diagnostics](../validation/reference_quality.csv) · [Tie regressions](../tests/test_core.py)

For observations rounded to a known grid of step $h>0$ and origin $c$, the optional reference draws the latent $X$ at the prespecified location, scale and shape, then applies $\operatorname{round}((X-c)/h)$ with half-step ties to even. The measured sample and simulated samples are scored in these bin units. Reported fit levels and shifts are converted to the original units. When the nuisance parameters and measurement rule are fixed by the null, the scores are exchangeable over independently generated reference samples and observations. Rounding breaks the continuous model's location and scale invariance because changing either parameter can change the distribution across bins. Fitted nuisance values therefore give a descriptive sensitivity check. [Calibration experiments](../validation/CALIBRATION_SCOPE.md) · [Implementation](../src/record_leverage/audit.py)

For a predeclared finite grid $\mathcal G$, set $p_{\mathcal G,T}=\max_{\xi\in\mathcal G}p_{\xi,T}$. If the generating shape $\xi_0$ is in the grid, then $\{p_{\mathcal G,T}\le\alpha\}\subseteq\{p_{\xi_0,T}\le\alpha\}$. The grid maximum therefore controls the pointwise level on that grid. For a predeclared collection $\mathcal T$ of periods, the union bound gives the scan p-value $\min(1,|\mathcal T|\min_{T\in\mathcal T}p_{\mathcal G,T})$ with no independence requirement across periods. The guarantee covers the specified shape points and periods. Shared uniforms across shapes can stabilize comparisons, and shape-grid sensitivity between points remains an empirical question. [Case ranks and scan](../validation/case.json) · [Off-grid experiments](../validation/simulation_rates.csv)

## Two Gumbel checks

For the fitted two-parameter Gumbel, put $M=\max_i X_i$, $W=(M-\bar X)/\widehat\sigma$, and $a_T=g(1-1/T)-\gamma$. Then $\widehat z_T=\bar X+a_T\widehat\sigma$ and $\widehat\sigma=\ell_2/\log2$. Also

$$
\ell_2=\frac{\sum_{i<j}|X_i-X_j|}{n(n-1)} .
$$

Deleting $M$ removes a sum of $n(M-\bar X)$ from the numerator and changes the denominator to $(n-1)(n-2)$. Since $\bar X-\bar X^{(-j)}=(M-\bar X)/(n-1)$, substitution gives

$$
D_T=
\left[\frac1{n-1}+\frac{n a_T}{(n-1)(n-2)\log 2}\right]W
-\frac{2a_T}{n-2}.
$$

The coefficient of $W$ is positive at the supplied periods. The fitted maximum statistic $\widehat F(M)^n$ from the hydrological goodness-of-fit literature is strictly increasing in $W+\gamma$, giving the same right-tail ranking under the same Gumbel fits. The Gumbel shift adds an estimate in temperature units to this ranking. In the GEV fit, re-estimating shape can change how samples are ranked. [Hydrological maximum statistic, equation (8)](https://hess.copernicus.org/articles/14/1909/2010/hess-14-1909-2010.pdf) · [Algebraic unit test](../tests/test_core.py) · [Matched examples](../validation/matched_examples.json)

In the rounded Gumbel audit, write $U=nM-\sum_i X_i$ and $G=\sum_{i<j}|X_i-X_j|$ for the integer-bin sample. Since $W=(n-1)\log(2)\,U/G$, comparing two valid scores at a fixed period reduces to comparing the integer cross-products $U_1G_2$ and $U_2G_1$. The sign of the coefficient determines the direction at other periods. This counts equal ratios as ties even when fitting the two samples separately would produce slightly different floating-point values. The reported physical change and diagnostic score retain their floating-point representations. [Integer-bin implementation](../src/record_leverage/_rounded_gumbel.py) · [Rounded-rank regressions](../tests/test_audit.py)

A secondary check fixes the Gumbel scale at $\beta$ and fits only location by maximum likelihood. Write $m=\min_i e^{-X_i/\beta}/\sum_i e^{-X_i/\beta}$. The two fitted locations differ by

$$
\Delta=\beta\log\!\left[\frac{n(1-m)}{n-1}\right].
$$

The exponential transforms have independent exponential distributions with a common rate. Their normalized vector is uniform on the simplex. Restricting every coordinate to be at least $u$ leaves a translated simplex whose $(n-1)$-dimensional volume is multiplied by $(1-nu)^{n-1}$ for $0\le u\le 1/n$. Thus $\Pr(m\ge u)=(1-nu)^{n-1}$ and the right-tail probability for $\Delta$ is $1-(1-nm)^{n-1}$. In this subproblem every return-level difference equals the location difference, since the scale is held fixed. [Direct numerical check](../validation/case.json)

## Support-aware case comparison

The case adds stationary and location-trend GEV likelihood fits. Put $\mu_i=\mu+\eta t_i$ with $t_i=(\mathrm{year}_i-2021)/10$ and set $\eta=0$ for the stationary fit. For $u_i=(x_i-\mu_i)/\sigma$, set $a_i=\log(1+\xi u_i)/\xi$ with limit $a_i=u_i$ at $\xi=0$. The optimizer minimizes

$$
-\log L=n\log\sigma+\sum_i\left[(1+\xi)a_i+\exp(-a_i)\right]
$$

with $\xi\in[-0.5,0.5]$ and $1+\xi u_i\ge10^{-8}$ at fitted observations. The optimizer scales temperature and centers and scales time, then returns the fitted parameters in the caller's coordinates. It compares converged fits from deterministic starts and any feasible warm start, including a positive-boundary start for trends with free shape. The returned solution has the highest reevaluated likelihood among these fits. Support uses the standardized residual with an exact fallback for cancellation near the endpoint. The full and withheld fits use the same reference year $t=0$. The stationary profile describes log-likelihood loss at each grid point. [Constrained optimizer](../src/record_leverage/core.py) · [Stationary likelihood profile and fit results](../validation/case.json)

If all observations lie on an affine location line, setting that line as the fitted location sends the log likelihood to infinity as the scale tends to zero. At positive shape there is another sufficient condition. Take a lower supporting affine line through $k$ of $n$ observations and let the fitted scale shrink. Each zero residual contributes $-\log\sigma+O(1)$ and each positive residual contributes $(\log\sigma)/\xi+O(1)$. This path diverges when $k\xi>n-k$. The fitter checks the lower hull for this condition, including repeated contacts, and reports proven degeneracy. [Degeneracy and time-coordinate checks](../tests/test_core.py)

The case also adds a location step $\kappa\mathbf{1}\{\mathrm{year}_i\ge2013\}$ at the contributing-station change. For each proposed step, the likelihood uses the series after subtracting that step and refits the linear location model. The profile searches over a grid spanning the observed temperature range in either direction and refines around the best grid point. The return levels include the fitted step at the same 2021 date. This is a sensitivity calculation for the homogenized record. [Step profile and fits](../validation/case.json) · [Station provenance](../data/README.md)

For each support-valid full fit, simulate at the original time coordinates and refit with the same estimator. The empirical 0.025 and 0.975 quantiles of representative full-fit estimates give a percentile interval at $t=0$. To get a range for the shift in an independent series, reselect and delete the maximum within each simulated draw, then take the same quantiles of the paired within-draw shifts. The range conditions on the generating fit and describes repeated-series variation in the statistic. The case records separate successful-refit counts and displays a range or interval when at least 90% of its replicates are finite. Both are suppressed if the original full fit excludes a sample point. Coverage for two different targets is evaluated separately, using the true generating return level and the observed shift in a held-out series. [Fit and interval table](../validation/case-fits.csv) · [Coverage experiments](../validation/INTERVAL_STUDY.md)

## Scope of the evidence

The simulations quantify alert rates under stationary generating shapes and compare detection against a standardized maximum, a top-two gap and a maximum standardized by trimmed L-moments. They also probe one-year shifts, a warming trend, and serial dependence under a stationary reference. Trial Monte Carlo errors condition on the simulated reference bank unless stated otherwise. One sensitivity experiment moves a single block toward its generating upper endpoint while keeping all values in support. Another adds the available-day peaks of incomplete summers to the station-source fit. Independent likelihood coverage experiments preserve the observed time coordinates in the trend simulations. Two additional station windows were specified before inspecting temperatures. Their observed shifts are descriptive, and their simulated alert rates condition on the fitted generating shapes. Continuous shape control and causal attribution require separate evidence. [Simulation design](../validation/PERFORMANCE.md) · [Endpoint and missing-year sensitivity](../validation/STRESS_SCOPE.md) · [Likelihood coverage](../validation/MLE_INTERVAL_STUDY.md) · [External check](../validation/EXTERNAL_CHECK.md)

![Stationary calibration, known-shape and default-grid shock alerts, and fitted support conflicts.](../validation/simulation.svg)
