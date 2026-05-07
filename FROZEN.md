# Frozen — v1 Claude Code Implementation

This repository is the **v1 implementation** of Antoine Tabet's internship discovery system, built as a multi-agent workflow on top of [Claude Code](https://docs.claude.com/en/docs/claude-code) with [MCP servers](https://modelcontextprotocol.io/) for tool access.

**Frozen on:** May 7, 2026
**Frozen at commit:** `9fb311c`
**Last working state:** 239 applications scored end-to-end, daily 8am ET cron via `launchd`.

## Why frozen

Active development continues in [`internship-tracker`](https://github.com/tabetant/internship-tracker), a from-scratch Python rewrite of the orchestration layer using the Anthropic SDK directly, deployed on AWS Fargate with EventBridge scheduling and Terraform-managed infrastructure.

The two repos serve different purposes:

| | `internship-tracker-claudecode` (this repo) | `internship-tracker` |
|---|---|---|
| **Runtime** | Claude Code subagents + MCP servers | Python + Anthropic SDK |
| **Scheduler** | macOS `launchd` | AWS EventBridge |
| **Infra** | Local laptop | AWS Fargate, Terraform-managed |
| **Demonstrates** | Agentic workflow design, prompt engineering, MCP integration | Production AI engineering, infra-as-code, Docker, AWS |
| **Status** | **Frozen** — preserved as artifact | Active development |

This repo is preserved to demonstrate the agentic workflow approach end-to-end. No further commits are planned. Bug fixes, if any, happen upstream in the production repo.
