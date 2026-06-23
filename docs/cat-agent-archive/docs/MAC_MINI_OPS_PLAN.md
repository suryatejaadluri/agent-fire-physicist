# Mac Mini Ops Plan — Agent Expansion & Remaining Tasks

**Machine:** Mac Mini M4 16GB (jarvis-ops@100.126.9.91 via Tailscale)
**Status:** Online, OpenClaw v2026.2.17, Gateway running under jarvis-ops
**Date:** 2026-02-19

---

## Current State (7 Agents)

| Agent | ID | Model | Channel | Status |
|-------|-----|-------|---------|--------|
| Alfred | main | claude-opus-4-6 | Telegram, Discord, WhatsApp | Active |
| Life Coach | life-coach | claude-sonnet-4-6 | Telegram, Discord | Active |
| Dr. Sunita | family-health | claude-sonnet-4-6 | Telegram (group) | Active |
| Natasha | comms-logistics | claude-sonnet-4-6 | Telegram | Active |
| Capture Agent | capture-agent | claude-sonnet-4-6 | Telegram | Active |
| Content Engine | content-engine | claude-sonnet-4-6 | Discord | Active |
| Cipher | content-research | claude-opus-4-6 | Discord | Active |

---

## Remaining Tasks on Mac Mini

### Priority 1: Complete Today/This Week

- [x] **Chrome profile sharing** — Amazon, Swiggy logged in on Chrome (Feb 17)
- [x] **Claude Code auth** — Authenticated on Mac Mini Ghostty (Feb 17)
- [ ] **UPS battery backup** — Order APC BX600C-IN (₹3,399) to protect Mac Mini from power outages
- [x] **WhatsApp re-link** — Linked on jarvis-ops Chrome (Feb 19)
- [x] **LinkedIn rate limiter** — Added to browser_direct.py: 30/hour, 150/day, 8s min delay (Feb 18)
- [x] **Gmail scripts fixed** — `pip install requests` on Mac Mini, gmail-read.py + gmail-send.py working (Feb 18)
- [x] **Cron delivery fixed** — All 6 broken Discord delivery configs re-written via `openclaw cron edit` (Feb 18)
- [x] **Shell scripts macOS-compat** — Fixed `date -d` (GNU) → Python datetime in theme-sync.sh + weekly-investor-update.sh (Feb 18)
- [x] **Natasha IDENTITY.md** — Filled in from SOUL.md (was empty template) (Feb 18)
- [x] **Chrome: LinkedIn login** — Logged in on jarvis-ops Chrome (Feb 19)
- [x] **Cipher agent registered** — content-research agent was unregistered in OpenClaw; registered with Sonnet, Discord binding, IDENTITY set (Feb 18)
- [x] **Overnight research scripts fixed** — 3 scripts had wrong CLI flags, now migrated to OpenClaw cron (18 total cron jobs) (Feb 18-19)
- [x] **Security isolation** — Created `jarvis-ops` local user (no Apple ID), migrated all agents from personal account, 86 files path-updated (Feb 19)
- [x] **Always-on config** — sleep 0, autorestart 1, hibernate 0, standby 0, FileVault off, password-after-screensaver never (Feb 19)
- [x] **OpenClaw updated** — v2026.2.15 → v2026.2.17 (Sonnet 4.6 support) (Feb 19)
- [x] **Chrome profile (jarvis-ops)** — Amazon, Swiggy, LinkedIn, WhatsApp, Mindvalley, Masterclass, David Ghiyam (Feb 19)

### Priority 2: This Month

- [x] **Model tiering** — Alfred+Cipher on Opus 4.6, all others on Sonnet 4.6 (Feb 19)
- [ ] **Session rotation** — Auto-compact sessions before 100K tokens; set up cron job
- [ ] **Cloudflare Tunnel** — Free public URL for webhooks (eliminates any future VPS need)
- [ ] **Heartbeat enable** — Enable heartbeats for all agents (currently only Alfred has 1h heartbeat)
- [x] **Browser script v4** — Stealth-hardened Playwright with persistent profile, anti-bot detection (stealth JS, human delays, viewport jitter), 8/8 services logged in including LinkedIn (Feb 19)
- [x] **Cron migration** — All 15 cron jobs verified on Mac Mini, delivery configs fixed (Feb 18)

### Priority 3: Before 20 Agents

- [ ] **Agent architecture plan** — Define all 20 agents, their roles, models, channels
- [ ] **Cost model** — Calculate projected monthly Anthropic API spend at 20 agents
- [ ] **Monitoring dashboard** — Build a simple status page (Mark III?) showing all agent health
- [ ] **Backup strategy** — Automated backup of ~/.openclaw to iCloud or external SSD
- [ ] **IDFC FIRST WOW card** — Apply for zero-forex FD-backed card for agent spending

---

## New Agent Plan (6 → 20)

### Phase 1: Utility Agents (Agents 7-10) — Month 1

| # | Agent Name | Role | Model | Channel | Est. Cost |
|---|-----------|------|-------|---------|-----------|
| 7 | **Researcher** | Deep web research, competitor analysis, market intelligence | Opus | Discord | ~$20/mo |
| 8 | **Scheduler** | Calendar management, meeting prep, time blocking, Apple Reminders sync | Sonnet | Telegram | ~$5/mo |
| 9 | **Finance Tracker** | Expense tracking, runway calculation, invoice generation, tax prep | Sonnet | Telegram | ~$5/mo |
| 10 | **DevOps** | Monitor Mac Mini health, restart crashed agents, rotate sessions, run backups | Sonnet | Discord | ~$5/mo |

### Phase 2: Business Agents (Agents 11-14) — Month 2

| # | Agent Name | Role | Model | Channel | Est. Cost |
|---|-----------|------|-------|---------|-----------|
| 11 | **Sales Navigator** | LinkedIn lead detection, outreach sequencing, CRM updates | Opus | Telegram | ~$25/mo |
| 12 | **Customer Success** | Onboarding flows, support ticket triage, feedback collection | Sonnet | Telegram | ~$8/mo |
| 13 | **Legal / Compliance** | Contract review, terms drafting, regulatory research | Opus | Discord | ~$15/mo |
| 14 | **Investor Relations** | Investor update drafts, pitch deck iterations, fundraise tracking | Sonnet | Discord | ~$8/mo |

### Phase 3: Domain Agents (Agents 15-18) — Month 2-3

| # | Agent Name | Role | Model | Channel | Est. Cost |
|---|-----------|------|-------|---------|-----------|
| 15 | **GIS Analyst** | Wildfire perimeter analysis, satellite imagery, damage scoring | Opus | Discord | ~$30/mo |
| 16 | **Claims Processor** | Insurance claims triage, evidence pack generation, adjuster reports | Opus | Discord | ~$25/mo |
| 17 | **Data Pipeline** | ETL workflows, data quality checks, API integrations | Sonnet | Discord | ~$10/mo |
| 18 | **Report Generator** | Client-facing reports, dashboards, visualizations | Sonnet | Discord | ~$8/mo |

### Phase 4: Personal Agents (Agents 19-20) — Month 3

| # | Agent Name | Role | Model | Channel | Est. Cost |
|---|-----------|------|-------|---------|-----------|
| 19 | **Shopping Agent** | Product research, price comparison, order management (Amazon, Flipkart, Instacart) | Sonnet | Telegram | ~$8/mo |
| 20 | **Social Media** | Content scheduling, engagement tracking, trend analysis, posting | Sonnet | Telegram/Discord | ~$8/mo |

### Cost Projection

| Phase | Agents | Monthly API Cost | Running Total |
|-------|--------|-----------------|---------------|
| Current | 7 | ~$85/mo | $85/mo |
| Phase 1 | 10 | +$35/mo | ~$115/mo |
| Phase 2 | 14 | +$56/mo | ~$171/mo |
| Phase 3 | 18 | +$73/mo | ~$244/mo |
| Phase 4 | 20 | +$16/mo | **~$260/mo** |

### Cost Optimization Levers
- **Model tiering**: Opus (~$15/$75 per M tokens) for critical agents, Sonnet (~$3/$15) for simple ones
- **Session compaction**: Keep sessions under 50K tokens, auto-rotate weekly
- **Heartbeat tuning**: 1h for critical agents, 4h for background agents, disabled for on-demand
- **Prompt caching**: OpenClaw's cache reduces repeat system prompt costs
- **Batch processing**: Group non-urgent tasks for off-peak processing

---

## Architecture Diagram (Target State)

```
┌─────────────────────────────────────────────────────────────┐
│                 Mac Mini M4 16GB (Always-On)                │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  OpenClaw Gateway (port 18789)                       │  │
│  │                                                      │  │
│  │  CORE (7):     Alfred, Life Coach, Dr. Sunita,      │  │
│  │                Natasha, Capture, Content Engine,      │  │
│  │                Cipher (Content Research)              │  │
│  │                                                      │  │
│  │  UTILITY (4):  Researcher, Scheduler, Finance,      │  │
│  │                DevOps                                │  │
│  │                                                      │  │
│  │  BUSINESS (4): Sales Nav, Customer Success,         │  │
│  │                Legal, Investor Relations              │  │
│  │                                                      │  │
│  │  DOMAIN (4):   GIS Analyst, Claims Processor,       │  │
│  │                Data Pipeline, Report Generator       │  │
│  │                                                      │  │
│  │  PERSONAL (2): Shopping Agent, Social Media          │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                             │
│  ┌─────────────┐  ┌──────────────┐  ┌─────────────────┐   │
│  │ Chrome +    │  │ Playwright   │  │ Knowledge DBs   │   │
│  │ Profiles    │  │ (headless)   │  │ (SQLite)        │   │
│  │ (Amazon,    │  │              │  │                 │   │
│  │  LinkedIn,  │  │ browser_     │  │ knowledge.db    │   │
│  │  Instacart) │  │ direct.py    │  │ content_config  │   │
│  └─────────────┘  └──────────────┘  └─────────────────┘   │
│                                                             │
│  ┌─────────────┐  ┌──────────────┐  ┌─────────────────┐   │
│  │ Cron Jobs   │  │ MCP Servers  │  │ Cloudflare      │   │
│  │ (heartbeats │  │ (tools)      │  │ Tunnel (future) │   │
│  │  audits)    │  │              │  │                 │   │
│  └─────────────┘  └──────────────┘  └─────────────────┘   │
└─────────────────────────────────────────────────────────────┘
         │                              │
    Tailscale                    Telegram/Discord
    (M4 Pro access)              (5 Telegram bots,
                                  2 Discord bots)
```

---

## Key Decisions Still Needed

1. **Which agents get Opus vs Sonnet?** — Suggestion: Opus for agents that need deep reasoning (Alfred, Researcher, GIS, Claims, Sales Nav, Legal), Sonnet for everything else
2. **Channel strategy** — Add more Telegram bots? Use Discord channels? Group chats?
3. **Agent-to-agent communication** — Which agents need to talk to each other?
4. **Shopping agent payment flow** — Amazon Pay wallet limit? IDFC card?
5. **LinkedIn automation limits** — How aggressive? Risk tolerance for account flagging?
6. **Backup frequency** — Daily? Weekly? To iCloud or external SSD?
