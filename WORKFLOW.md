# AgentQ — Full Client Workflow
# ==============================
# Step-by-step: Dari dapat client sampai production deployed.

## FLOW OVERVIEW
```
DAPAT CLIENT → INTERVIEW → ISI SPEC.YAML → DEPLOY → HANDOVER → MAINTENANCE
   (15 min)     (30 min)     (10 min)      (auto)     (5 min)     (ongoing)
```

---

## STEP 1: INTERVIEW CLIENT (30 min)

| Tanya | Contoh Jawapan | Spec Field |
|-------|---------------|------------|
| "Apa nama project?" | toko-makmur | `project_name` |
| "Aplikasi apa?" | Node.js backend e-commerce | `application`, `app_version` |
| "Budget bulanan?" | RM200 (~$50 USD) | `budget_monthly` |
| "Perlu database?" | Ya, PostgreSQL untuk produk & order | `database.enabled` |
| "Ada domain?" | toko-makmur.com | `dns.enabled`, `dns.domain` |
| "SSL?" | Ya, mesti HTTPS | `cdn.ssl` |
| "Traffic expectation?" | 100-500 users sehari | Tentukan `instance_type` |
| "Perlu backup?" | Ya, daily | `backup.enabled` |
| "Office IP untuk SSH?" | 203.1.2.3 | `ssh_cidr` |
| "Deadline?" | 3 hari | Planning priority |

---

## STEP 2: ISI SPEC.YAML (10 min)

```bash
# 1. Copy template
cp spec-template.yaml projects/toko-makmur/spec.yaml

# 2. Edit — isi semua yang bold
nano projects/toko-makmur/spec.yaml

# 3. Verify — AgentQ check
agentq-deploy --check projects/toko-makmur/spec.yaml
```

**Example filled spec:**
```yaml
project_name: "toko-makmur"
client_name: "Toko Makmur Sdn Bhd"
environment: "production"
region: "ap-southeast-1"
budget_monthly: 50

compute:
  enabled: true
  instance_type: "t3.micro"
  application: "nodejs"
  app_version: "20"
  ports: [80, 443, 5000]
  ssh_cidr: "203.1.2.3/32"

database:
  enabled: true
  type: "rds"
  engine: "postgres"
  version: "16"
  instance: "db.t4g.micro"

cdn:
  enabled: true
  domain: "toko-makmur.com"
  ssl: true

dns:
  enabled: true
  domain: "toko-makmur.com"
  records: ["@", "api", "www"]
```

---

## STEP 3: DEPLOY (AUTO — 5-10 min)

```bash
# AgentQ baca spec → generate IaC → scan → deploy
agentq-deploy "deploy ikut spec projects/toko-makmur/spec.yaml"
```

**AgentQ akan:**
1. ✅ Baca spec.yaml (exact — no guessing)
2. ✅ requirement-agent: verify spec complete
3. ✅ iac-agent: generate Terraform exactly ikut spec
4. ✅ security-agent: Checkov + Trivy scan
5. ✅ deployer-agent: tofu validate
6. ✅ cost-agent: cost estimate (compare dengan budget)
7. ✅ reporting-agent: output laporan profesional

---

## STEP 4: HANDOVER TO CLIENT (5 min)

Output files dihantar ke client:
```
projects/toko-makmur/infrastructure/
├── provider.tf          ← AWS config
├── ec2.tf               ← Server specs
├── rds.tf               ← Database specs
├── cloudfront.tf        ← CDN config
├── security_groups.tf   ← Firewall rules
├── route53.tf           ← DNS records
├── security_report.md   ← PASS/FAIL + findings
├── cost_estimate.md     ← Monthly cost breakdown
└── client_report.md     ← Professional BM report
```

**Hantar ke client:**
```
Assalamualaikum En/Ms [Client],

Infrastructure setup untuk [project] telah siap direka.

Ringkasan:
- Server: t3.micro, Ubuntu 24.04, Node.js 20
- Database: PostgreSQL 16, db.t4g.micro
- Domain: toko-makmur.com dengan SSL
- Anggaran kos: ~$48/bulan (RM216)

Lampiran: security report, cost estimate, architecture specs.

Bila ingin proceed ke deployment? Saya akan handle 
proses deployment dan handover credentials.
```

---

## STEP 5: MAINTENANCE (Ongoing)

```bash
# Weekly security audit (cron)
agentq-deploy "audit security untuk toko-makmur"

# Monthly cost review
agentq-deploy "cost review untuk semua client"

# Update infrastructure
agentq-deploy "tambah auto-scaling untuk toko-makmur"

# Emergency debug
agentq-deploy "debug error untuk toko-makmur"
```

---

## QUICK COMMANDS

| Task | Command |
|------|---------|
| New client | `cp spec-template.yaml projects/NAMA/spec.yaml && edit` |
| Deploy | `agentq-deploy "deploy ikut spec projects/NAMA/spec.yaml"` |
| Security scan | `agentq-deploy "security audit NAMA"` |
| Cost review | `agentq-deploy "cost untuk NAMA"` |
| Add service | `agentq-deploy "tambah RDS untuk NAMA"` |
| Fix error | `agentq-deploy "fix error deploy untuk NAMA"` |

---

## MONEY TALK (Bila client tanya harga)

| Service | Cost/month (USD) | Cost/month (RM) |
|---------|-----------------|-----------------|
| **Tier 1: Landing Page** (S3 + CloudFront) | $2-5 | RM9-23 |
| **Tier 2: Web App Basic** (EC2 t3.nano + RDS) | $25-35 | RM113-158 |
| **Tier 3: Web App Standard** (EC2 t3.small + RDS + CloudFront + SSL) | $48-65 | RM216-293 |
| **Tier 4: Production** (Multi-AZ, backup, monitoring) | $100-150 | RM450-675 |

**Fee anda:** Quote berdasarkan complexity, bukan AWS cost.
- Setup: RM200-500 (one-time)
- Maintenance: RM100-300/bulan
- Emergency support: RM50/jam
