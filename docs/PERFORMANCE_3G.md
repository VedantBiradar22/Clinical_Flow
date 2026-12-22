# Key page performance on 3G

## Method

Run `npm run build` followed by `npm run benchmark:3g` in `frontend`. The benchmark uses headless Chrome and a local gzip-compressed production build. Set `CHROME_PATH` if Chrome is installed elsewhere. Node 22 or later is required.

The default Fast 3G profile uses 1,600 Kbit/s download, 750 Kbit/s upload and 150 ms latency. Each screen is measured three times with cold cache. The check fails if any sample reaches 2,000 ms. It records the maximum of LCP, the first visible heading and the last simulated API response. Fictional API fixtures have a delay equal to the profile latency. Real hosting, server response time, authentication and provider calls are excluded.

Use `BENCHMARK_PROFILE=slow` to test 400 Kbit/s download, 200 Kbit/s upload and 400 ms latency. On PowerShell, set `$env:BENCHMARK_PROFILE='slow'` before running the command. Set `BENCHMARK_RUNS` to change the sample count.

## Results on 16 December 2026

| Screen | Fast 3G median | Fast 3G max |
| --- | ---: | ---: |
| Landing | 1.312 s | 1.352 s |
| Login | 1.200 s | 1.240 s |
| Register | 1.220 s | 1.286 s |
| Patient dashboard | 1.492 s | 1.541 s |
| Booking | 1.457 s | 1.459 s |
| Doctor dashboard | 1.526 s | 1.589 s |
| Clinical notes | 1.615 s | 1.659 s |
| Receptionist dashboard | 1.618 s | 1.754 s |
| Clinic dashboard | 1.433 s | 1.455 s |
| Platform clinics | 1.388 s | 1.388 s |
| Platform activity | 1.308 s | 1.343 s |

All 33 Fast 3G samples passed. A separate single-run Slow 3G check of the first nine screens took approximately 3.1–4.4 seconds and failed the target. The two-second target remains unmet on Slow 3G. Measure the deployed site with real staging data and network conditions before making a production performance guarantee.

The frontend now loads feature styles with their screens and uses system font fallbacks without a blocking external font stylesheet. CI runs the Fast 3G benchmark after building.

## Benchmark validation and diagnostics

The benchmark requires a successful application document and a visible heading inside the app. Authenticated screens must also complete a simulated API request. Set `BENCHMARK_TRACE=1` to print resource sizes and completion times.

A Slow 3G resource trace showed the main JavaScript taking about 2.4 seconds to arrive, followed by screen chunks and simulated API latency. Experiments grouping shared dashboard components improved some individual samples but still missed two seconds and increased initial downloads. The existing bundle layout was retained.

## Latest verification

With the stricter checks, all 33 Fast 3G samples passed. The slowest was the receptionist dashboard at 1.633 s. All 11 single-run Slow 3G samples exceeded two seconds, ranging from 3.168 s to 4.423 s. These are local simulations with the backend excluded.
