#	FAO index → Mongolian price	Expectation
H1	Cereals → first-grade flour	Positive. Mongolia imports wheat and flour
H2	Sugar → sugar	Positive, if the NSO panel's sugar is imported (check)
H3	Oils → vegetable oil	Positive, same check
H4	Dairy → loose milk	About zero, since milk is mostly domestic. A negative control
H5	Meat → mutton and beef	Weak or zero. Your mutton goes mainly to Iran, Uzbekistan and Hong Kong, not to world benchmarks. A negative control

# Set rules
- the livestock proxy must reach Spearman ≥ 0.7 against the national loss series for 1996–2017;
- the 80% prediction interval must cover at least about 60% of outcomes, otherwise widen it or show direction only;
- COVID window: 2020-02 to 2020-06.
- Failure rule: write what you will do if a test fails, such as report it and drop the claim. Otherwise the thresholds can be argued away afterwards.
- a model counts as useful only if its skill score beats the baseline with a bootstrap interval that excludes zero.