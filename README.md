# Grafana Plotter

Grafana Plotter is a small Python CLI for rendering static charts from
Prometheus-compatible APIs without installing or maintaining Grafana image
renderer.

The first version queries `/api/v1/query_range` directly and writes PNG or SVG
charts using Matplotlib. The query and rendering code is kept separate from the
CLI so a small HTTP service can wrap it later.

## Install

```shell
python -m pip install -e ".[dev]"
```

## Render a Chart

Create a YAML config like [examples/prometheus-chart.yaml](examples/prometheus-chart.yaml),
then run:

```shell
grafana-plotter render examples/prometheus-chart.yaml
```

The command fetches each configured query for the requested time range and saves
the image to `chart.output`.

## Configuration

```yaml
datasource:
  type: prometheus
  # Replace this with your PMM server.
  url: https://pmm.example.com/prometheus
  bearer_token_env: PMM_API_KEY
  tls_verify: true

chart:
  title: CPU Usage
  output: out/cpu.png
  width: 1200
  height: 700
  timezone: UTC
  y_label: Percent
  range:
    from: now-6h
    to: now
  queries:
    - legend: CPU busy
      expr: 100 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100
      step: 60s
```

Supported time expressions are `now`, offsets like `now-6h`, Unix timestamps,
and ISO 8601 timestamps. Query steps use compact durations like `30s`, `5m`, or
`1h`.

For PMM, set `datasource.url` to the Prometheus API prefix, usually
`https://<PMM_SERVER_URL>/prometheus`. The client appends
`/api/v1/query_range`, so requests go to the same API family as:

```shell
curl -H "Authorization: Bearer <YOUR_API_KEY>" \
  "https://<PMM_SERVER_URL>/prometheus/api/v1/query?query=up" -k
```

For authentication, use `bearer_token_env` with the name of an environment
variable that contains the API key:

```shell
export PMM_API_KEY="<YOUR_API_KEY>"
```

Do not run the sample with `pmm.example.com` unchanged. Replace it with a real
hostname or IP address that your machine can resolve and reach.

You can also use `bearer_token` directly in config, or basic auth with
`username` plus `password` or `password_env`.

Use `bearer_token_env` only for an environment variable name, not the API key
itself. If you want to put the key directly in YAML, use:

```yaml
datasource:
  bearer_token: <YOUR_API_KEY>
```

If your datasource uses a self-signed or otherwise untrusted certificate, set
`datasource.tls_verify` to `false` to skip certificate validation.

## Tests

```shell
pytest
```
