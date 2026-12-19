# Technology choices and trade-offs

Status: **partly superseded** (19 Dec 2026). The voice layer is now LiveKit +
a LangGraph cascade (Gemini STT and LLM, Polly TTS); see the 19 Dec entries
in [decisions.md](decisions.md). The Kafka, Kubernetes, data and compute
sections still apply. Nothing here is built yet; coding starts
once these choices are accepted. All AWS resources go in the project's selected
Region, **ap-southeast-2 (Sydney)**. Prices are rough estimates from public list
prices. Check the AWS and Google pricing pages before relying on them.

Guiding rule: **pick the simplest service that handles demo scale (a few
calls at once) and costs near zero when idle.** Add heavier infrastructure
only when a measured need appears.

## Summary

| Layer | Choice now | Main alternative(s) | Why this choice |
|---|---|---|---|
| Voice (speech in/out) | Gemini Live (hybrid) | Nova 2.5 Sonic; Transcribe + Bedrock + Polly | Already works; similar cost; Sonic isn't offered in-Region in Sydney |
| Agent logic / tools | Plain Python + model function calling | Strands Agents, Bedrock AgentCore, LangGraph | Few tools; easy to read and test |
| Backend | FastAPI (Python) | Node.js | Already built; boto3 and Gemini SDKs |
| Frontend | React + Vite, static | Next.js | Already built; no server rendering needed |
| Compute | One EC2 Graviton instance (Docker) | ECS Fargate + ALB; EKS (Kubernetes); Lambda | Cheapest always-on option for WebSockets; can be stopped |
| Edge / HTTPS | CloudFront | ALB with ACM certificate | Free tier; HTTPS + WebSockets; serves frontend too |
| Data | DynamoDB on-demand | RDS Postgres | Pay per request, $0 when idle, simple key lookups |
| FAQ knowledge | In-process search over a FAQ file | Bedrock Knowledge Base (S3 Vectors or OpenSearch) | $0; enough for a small FAQ |
| Async events | None now; SQS / EventBridge when needed | Kafka (Amazon MSK) | Pay per use vs. ~$100–540/month baseline |
| Infrastructure as code | AWS CDK (Python) | Terraform, console clicks | Same language as backend; one-command teardown |
| Observability | CloudWatch Logs (7-day retention) | OpenTelemetry + Grafana | Built in, free under 5 GB |
| Safety | Identity check + prompt rules; Bedrock Guardrails later | None | Customer data needs protecting |
| Cost control | AWS Budgets + spend limit + call caps | Nothing | Avoids surprise bills |

## Kafka: not now

**What it is:** a durable event log. Many producers write events, and many
consumers read them at their own pace, with replay.

**When it pays off:** thousands of events per second, many independent
consumers (analytics, fraud, CRM sync), event replay, or a team that already
runs it.

**Why not for Chime now:**
- **Cost:** Amazon MSK Serverless has a cluster-hour charge of roughly
  $540/month before any traffic. The smallest provisioned MSK cluster
  (2–3 brokers) costs roughly $80–110/month. Self-hosting Kafka on EC2 is cheaper
  but means running it yourself.
- **Scale:** a demo has a handful of calls and maybe a few events per call
  (call ended, ticket created).
- **Complexity:** topics, partitions, consumer groups and schema management
  add a lot to learn without improving the demo.

**What we use instead, when needed:**
- **SQS:** queue "call ended → summarise and save" jobs. About $0.40 per
  million requests; the free tier covers a demo.
- **EventBridge:** fan out "ticket created" to several targets (an email, a
  CRM webhook). Pay per event.
- **Revisit Kafka if:** more than one team or service needs the same call-event
  stream, replay matters, or volume reaches thousands of events per second.

## Kubernetes (Amazon EKS): not now

**What it is:** a platform for running many containerised services, with
scheduling, scaling, service discovery and rolling deploys.

**When it pays off:** many services and teams, portability across clouds, or
an existing platform team.

**Why not for Chime now:**
- **Cost:** the EKS control plane alone is about $73/month ($0.10/hour) before
  any worker nodes. Nodes, a load balancer and NAT add more. Realistically
  that's $120+/month.
- **Scale:** we have **one** backend service and one static frontend.
- **Learning load:** manifests, Helm, ingress controllers, IAM roles for
  service accounts. It's a project of its own.

**What we use instead:**
- **Docker** on one EC2 instance now. The same container image runs on **ECS
  Fargate** later, and on Kubernetes if you ever need it. Packaging the app in
  Docker keeps that path open at no cost.
- **Revisit Kubernetes if:** there are 5+ services, several teams, or a
  requirement to run on more than one cloud.

## Voice: the three options

| | A. Nova 2.5 Sonic | B. Cascade (Transcribe → Bedrock → Polly) | C. Hybrid: Gemini Live + AWS |
|---|---|---|---|
| Works in Sydney? | Only via Global cross-Region inference (may be blocked by project rules; one test call decides) | Yes, fully in-Region | Voice runs on Google; everything else in Sydney |
| Latency | Low (one model) | Higher (+1–2 s, three hops) | Low (one model) |
| Interruptions | Built in | We build it | Built in (already working) |
| Exact text control and logging | Captions only | Full text at every step | Captions only |
| Voice choice | Nova voices | Any Polly voice | Gemini voices |
| Voice cost per 5-min call | ~$0.08–0.15 | ~$0.10–0.17 (cheaper with Polly standard voices) | ~$0.08–0.15 |
| Vendors | AWS only | AWS only | Google + AWS |
| Data residency | Processed outside Sydney | Stays in Sydney | Audio processed by Google |
| Work from today | Replace provider | Replace provider + build turn-taking | Smallest: add tools and data |

**Choice: C now, test A with one call, and fall back to B if the project
must be AWS-only.** The browser code and the `/ws/voice` protocol stay the
same for all three. Only `backend/app/providers/` changes.

## Agent framework

| Option | Pros | Cons |
|---|---|---|
| **Plain Python + model function calling (choice)** | Nothing extra to learn; every line visible; easy to test | We write the tool loop ourselves (small) |
| Strands Agents (AWS open-source SDK) | Tool loop, AWS integrations, bidirectional streaming support | Another abstraction; voice support is newer |
| Bedrock AgentCore | Managed runtime, memory, identity and gateway for agents | More services and cost; check availability in Sydney |
| LangGraph | Rich graphs for multi-step flows | Heavy for 3–5 tools |

Revisit Strands or AgentCore if the flow grows beyond a handful of tools or
needs long-term memory.

## Compute

| Option | Monthly (always on) | Pros | Cons |
|---|---|---|---|
| **EC2 t4g.small + Docker (choice)** | ~$15 (about $1 when stopped) | Cheapest; WebSockets just work; stop between demos | We patch the instance; no autoscaling |
| ECS Fargate + ALB | ~$35–40 | No servers to manage; rolling deploys | Load balancer ~$20 baseline |
| EKS | $120+ | Standard platform at scale | Overkill (see above) |
| Lambda + API Gateway WebSocket | Pay per use | $0 idle | Poor fit for long, two-way audio streams to a model |
| App Runner | — | Simple | Not suited to long-lived WebSockets; not offered in every Region |

## Data and knowledge

- **DynamoDB (choice):** orders, tickets and transcripts are looked up by ID.
  On-demand billing is fractions of a cent per call. A 30-day TTL deletes
  transcripts automatically.
- **RDS Postgres:** better for ad-hoc reporting and joins, but about $15–20/month
  minimum and more to manage. Revisit if reporting needs grow.
- **FAQ:** in-process search over a small FAQ file now. A Bedrock Knowledge
  Base on **S3 Vectors** later if the FAQ grows. **Avoid OpenSearch
  Serverless** (over $100/month even when idle).
- **Redis/ElastiCache:** not needed. Session state lives in memory for the
  length of a call.

## Infrastructure as code

- **AWS CDK in Python (choice):** same language as the backend, and `cdk destroy`
  removes everything. Must set `nat_gateways=0`, because the default VPC adds
  NAT gateways at about $35/month each.
- **Terraform:** multi-cloud and widely used, but another language.
- **Console clicks:** fast once, but not repeatable and easy to forget to clean up.

## Out of scope (for now)

- **Amazon Connect / phone numbers:** a real contact-centre product, but the
  project rules exclude phone calls.
- **Multi-Region, cross-Region replication, Lambda@Edge, StackSets:** not
  allowed in this AWS project.
- **Group calls (up to 4 people):** dropped for 1:1 customer support, pending
  your confirmation.
