# Schemas

This folder contains machine-checkable schemas for the most important runtime files in `token_eater`.

The initial v1 scope covers:

- topic configuration
- notebook binding
- shortlisted source pool
- active run lock
- run event log entries
- token usage records

These schemas are intended to reduce drift between prompts, templates, scripts, and persisted runtime state.
