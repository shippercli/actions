# Shipper CLI GitHub Action

This composite action installs Shipper and provider plugins into an isolated Composer tool directory, then runs the CLI against the checked-out application. It does not modify the application's `composer.json`, `composer.lock`, or `vendor` directory.

## Usage

```yaml
name: Deploy

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: shippercli/actions/.github/actions/shipper@92aa9fcfd445ca39548b99f07d4f096f6b07074f
        with:
          command: apply
          project: api
          profile: production
          force: true
          cli-version: '^1.0'
          providers: |
            shippercli/provider-cpanel:^1.0
        env:
          CPANEL_API_TOKEN: ${{ secrets.CPANEL_API_TOKEN }}
```

When multiple provider packages are published, list each package in the same
tool environment:

```yaml
with:
  providers: |
    vendor/provider-one:^1.0
    vendor/provider-two:^1.0
```

The `providers` value contains one Composer package per line. Each package may include a Composer constraint after `:`. All packages are installed together with `shippercli/cli`, so plugin discovery sees them from the same Composer installation.

## Inputs

| Input | Required | Default | Description |
| --- | --- | --- | --- |
| `command` | Yes | - | `validate`, `plan`, `apply`, `status`, `logs`, `rollback`, or `destroy` |
| `project` | Except for `validate` | - | Project name from `shipper.yml` |
| `profile` | No | - | Deployment profile. Shipper uses `production` when omitted |
| `force` | No | `false` | Skip confirmation prompts |
| `release` | No | - | Provider release identifier for rollback |
| `lines` | No | - | Maximum log lines |
| `working-directory` | No | `.` | Directory containing `shipper.yml` |
| `php-version` | No | `8.3` | PHP used for the isolated tool installation |
| `cli-version` | No | `^1.0` | Composer constraint for `shippercli/cli` |
| `providers` | Yes | - | Provider Composer packages, one per line |

## Installation and caching

Each invocation sets up PHP and Composer and resolves the requested package constraints in a fresh Composer project under `$RUNNER_TEMP`. This lets compatible package releases reach workflows that use version ranges. Pin exact versions to keep the CLI and provider versions fixed. The action runs Shipper from the configured `working-directory`.

The isolated `vendor/bin` directory is added to `PATH` for later steps in the
same job, so workflows can run additional `shipper` lifecycle or diagnostic
commands without another installation.

Pin this action to a release tag or commit SHA, such as `@v1` or `@<sha>`, rather than `@main`.

## Environment variables

Provider credentials are passed through the action step's `env` block. See each provider package's documentation for the required variables. Preview deployments may also pass `GITHUB_PR_NUMBER` and `GITHUB_HEAD_REF`.

## Output

| Output | Description |
| --- | --- |
| `exit-code` | Exit code returned by the Shipper command |
