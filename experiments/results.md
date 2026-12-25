# RabbitMQ outage experiment (Assignment Service only)

Setup: one machine, PostgreSQL 16 and RabbitMQ without Docker, one uvicorn process,
synthetic data, 100 sequential requests per row, broker stopped with `rabbitmqctl stop_app`.
Shelter consumer not running. schema.sql was fixed locally for this run.

| phase | request | n | p50 ms | p95 ms |
|---|---|---|---|---|
| normal | create | 100 | 6.4 | 15.3 |
| normal | approve | 100 | 5.8 | 13.2 |
| broker down | create | 100 | 6.2 | 6.8 |
| broker down | approve | 100 | 5.6 | 6.1 |
| recovered | create | 100 | 6.4 | 8.8 |
| recovered | approve | 100 | 5.8 | 7.9 |

Events waiting in the outbox during the outage: 100. All published 2 s after restart. Pending afterwards: 0.
