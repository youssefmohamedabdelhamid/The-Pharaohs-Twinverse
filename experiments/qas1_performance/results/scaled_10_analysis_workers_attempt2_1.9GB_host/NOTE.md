# 10 analysis workers, attempt 2 (11 Dec 2026, ~05:30 local / 03:2x UTC)

All 30 analysis jobs completed (result p95 6.46 s). During the run the Docker VM (1.9 GB of memory) ran
out of memory once more: the kernel's OOM killer stopped one uvicorn child process of `core-api`
(`python3.12`, uid 10001; logged by uvicorn as "Child process [8] died") and uvicorn started a new one.
6 of 306 background browse requests failed with a connection error at that moment (98.04 % success).
Attempt 1 is kept in `../scaled_10_analysis_workers_attempt1_host_oom/`.
