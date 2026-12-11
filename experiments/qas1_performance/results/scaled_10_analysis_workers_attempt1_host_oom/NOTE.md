# Attempt 1 with 10 analysis workers: invalid run (host out of memory)

Run on 10 Dec 2026 ~22:08 UTC, Windows 11 + Docker Desktop. The Docker engine had 1.9 GB of memory.
At 22:08:23 the Linux kernel's OOM killer stopped the object store process (`weed`, SeaweedFS); the
container restarted, but 25 of the 30 analysis jobs had already failed three times with
`EndpointConnectionError` (object store unreachable). The raw data are kept here unchanged as evidence.
This run is not used as a performance result; it is reported in Milestone 3, Section 6.1.
