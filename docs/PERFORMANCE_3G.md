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
