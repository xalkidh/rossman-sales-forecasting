# Data quality notes

- Date range 2013-01-01 to 2015-07-31, no missing calendar days.
- 180 stores have no records between 2014-07-01 and 2014-12-31
  (reason not stated in the dataset). Checked: stores in this group
  differ in mix (more store type d, assortment a) but H1 2014 sales
  per store are only ~4% lower. Effect on the chain average is ~0.7%,
  so all stores are kept; a balanced-panel run is used as robustness check.
- Open=0 days and days with fewer than 500 open stores (Sundays,
  major holidays) are excluded from the target series.
- Naive promo uplift (+26%) is confounded by weekday. Controlled uplift
  by weekday: Mon +57%, Tue +44%, Wed +37%, Thu +33%, Fri +23%.
- Promos are chain-wide (all open stores or none on any given day) and follow
  a roughly 14-day pattern (5 weekdays on, 9 days off). The pattern matches
  the value 14 days earlier on 85% of days, with deviations in clusters, so
  the actual promo calendar is used as a regressor instead of assuming a
  fixed cycle.
- Several kept days (e.g. 1 Nov, 31 Oct, 6 Jan) are regional holidays with
  partial store closures (540-810 stores open). The open share is used to
  flag or exclude them, since the average comes from a non-random subset.
  - Target series: 772 of 942 days. Excluded: 134 Sundays and 27 holidays
  with almost all stores closed (3 of them, ~430 stores open, look like
  regional holidays and are excluded because the open subset is not
  representative).
- Only 7 holiday-flagged days remain in the target series, too few to
  estimate a holiday effect directly. Holidays are handled through
  proximity features (day before / after a closure) instead.
- School holidays are used as the share of open stores affected, since
  they differ by federal state.
  - Partial closures: 9 kept days had 49-93% of stores open (15 Aug, 31 Oct,
  1 Nov, 6 Jan, 20 Nov 2013 and 19 Nov 2014). They recur on the same dates
  each year, so they are most likely regional public holidays (not stated
  in the dataset). They are excluded because the average would come from a
  non-random subset of stores. Two of them carry no state_holiday flag, so
  the open share is a better criterion than the flag.
- The promo pattern alternates weekly (promo week / no-promo week) with 13
  phase breaks in ~134 weeks. Within a week promo is all-or-nothing. Some
  breaks coincide with Easter 2013 and New Year weeks, others have no
  obvious cause.
- test.csv contains the promo calendar for 2015-08-01 to 2015-09-17 (48
  days), which is the forecast horizon. It has no sales, so the final
  forecast cannot be validated and backtesting is the evidence of quality.