# Kollamparambil Family Platform — Project Ownership Handover & Operations Manual

This document contains everything the new owner or maintainer needs to assume **100% independent control** of the Kollamparambil Family platform (`kollamparampil.com`), operate it smoothly on a **2 vCPU / 2 GB RAM** VPS, and perform routine administration, backups, and disaster recovery.

---

## 1. Live URLs & Core Architecture

- **Public Website (Nuxt 4 SSR)**: `https://kollamparampil.com` (and `https://www.kollamparampil.com`)
- **Backend API & Admin Portal (Django 5.2 + Unfold)**: `https://api.kollamparampil.com/admin/`
- **Admin Directory & Guide (Built-in)**: `https://api.kollamparampil.com/admin/directory-guide/`
- **Health Endpoint**: `https://api.kollamparampil.com/health/`

### Production Server Stack (`Ubuntu 24.04 LTS` — 2 vCPU, 2 GB RAM + 2 GB Swap, 40 GB SSD)
All application services run in isolated Docker containers defined in `infra/production/docker-compose.yml` under `/opt/familysite`:

| Container | Role | Memory Cap | Network |
| :--- | :--- | :---: | :--- |
| `traefik` | HTTPS reverse proxy (Let's Encrypt TLS, HSTS, gzip, rate-limiting) | 192 MB | `app_web` (Ports 80, 443) |
| `familysite-frontend` | Nuxt 4 Nitro SSR (`NODE_OPTIONS=--max-old-space-size=256`) | 384 MB | `app_web` |
| `familysite-backend` | Django + Gunicorn (`2 workers × 2 threads`, `MALLOC_ARENA_MAX=2`) | 450 MB | `app_web`, `internal` |
| `familysite-db` | PostgreSQL 16 Alpine (`shared_buffers=128MB`) | 256 MB | `internal` (not public) |
| `familysite-redis` | Redis 7 Alpine (`maxmemory 64mb`, caches D3 tree & overview) | 128 MB | `internal` (not public) |
| `watchtower` | Polls GHCR every 5 minutes and auto-updates `backend` & `frontend` | 128 MB | Docker socket |

### Host-Level Security & Automation Services
- **UFW Firewall**: Only `22/tcp` (OpenSSH), `80/tcp`, and `443/tcp` are open.
- **SSH Hardening**: Key-only login (`PasswordAuthentication no`, `PermitRootLogin prohibit-password`).
- **Fail2Ban**: Active `sshd` brute-force jail.
- **CrowdSec + Firewall Bouncer**: Kernel-level IP blocking (`crowdsec-firewall-bouncer-iptables`) parsing SSH logs and Traefik JSON access logs (`/opt/familysite/infra/production/traefik/logs/access.log`).
- **Unattended Upgrades**: Automatic Ubuntu security updates.
- **Log & Disk Controls**: Docker `json-file` log rotation (`10m × 3`), `systemd-journald` capped at `150M`, Traefik `logrotate` (7 days), and automated weekly `docker image prune -f`.
- **Scheduled Cron Jobs** (`deploy` user crontab):
  - `00:05 IST` daily: Generates automated birthday, wedding anniversary, and remembrance posters (`generate_daily_posters`).
  - `02:00 IST` daily: Runs `/opt/familysite/infra/scripts/backup.sh` → stores gzipped PostgreSQL dumps + media archives in `/var/backups/familysite` (7-day retention).
  - `03:00 IST` every Sunday: Runs `docker image prune -f` to keep disk usage lean.

---

## 2. Complete Ownership Transfer Checklist

To transfer **full, independent ownership** with zero dependency on the previous developer, complete every item below:

| # | Asset / Service | What to Receive | New Owner's Immediate Action |
| :---: | :--- | :--- | :--- |
| **1** | **VPS Hosting Panel** | Hosting account login (email/password) & billing ownership for IPv4 `148.113.26.234` | Change panel email, password, 2FA, and billing card. Rotate VPS root password via `sudo passwd root`. |
| **2** | **VPS SSH Access** | Dedicated handover SSH keypair (`familysite_handover_ed25519`) | Connect with the handover key, add your own personal SSH key if desired, then **remove the previous developer's key** (Section 3 below). |
| **3** | **Domain & DNS Registrar** | Control of `kollamparampil.com` (`A` records `@`, `www`, `api` → `148.113.26.234`) | Verify registrar email, auto-renewal, and 2FA. |
| **4** | **GitHub Repository & GHCR** | Repository transfer (`Settings → Danger Zone → Transfer ownership`) or mirror to your GitHub account/org | Update `OWNER_LC` in VPS `/opt/familysite/.env` and `git remote` (Section 4 below) so CI/CD & Watchtower deploy from your GitHub account. |
| **5** | **Family Email Account** | Control of `kollamparampilkudumbam@gmail.com` | Used for Let's Encrypt SSL expiry alerts (`infra/production/traefik/traefik.yml`) and Django `admin` superuser. |
| **6** | **Django Admin Superusers** | Login credentials for `https://api.kollamparampil.com/admin/` (`admin` and `arunphilip`) | Log in and change passwords via **Users & Access → Users → Set password**. |
| **7** | **Production Secrets (`.env`)** | Located on VPS at `/opt/familysite/.env` (`chmod 600`) | Keep private (never commit to Git). Optionally rotate `DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD`. |

---

## 3. SSH Access & Revoking Previous Developer Access

### Connecting with the Handover Key
Save the provided private key file (`familysite_handover_ed25519`) in your `~/.ssh/` folder:

```bash
# On macOS / Linux (set strict permissions first)
chmod 600 ~/.ssh/familysite_handover_ed25519

# Connect to VPS as deploy user
ssh -i ~/.ssh/familysite_handover_ed25519 deploy@148.113.26.234
```

### Revoking the Previous Developer's Key (After Verifying Your Own Access)
Once you have verified that you can SSH in successfully with the handover key (or your own newly added key), remove the original developer key (`familysite-vps-2026`):

```bash
# Preview keys first
cat ~/.ssh/authorized_keys
sudo cat /root/.ssh/authorized_keys

# Remove the old developer key from both deploy and root
sed -i '/familysite-vps-2026/d' ~/.ssh/authorized_keys
sudo sed -i '/familysite-vps-2026/d' /root/.ssh/authorized_keys
```

---

## 4. Transferring GitHub & CI/CD Auto-Deployment (`OWNER_LC`)

When the GitHub repository is transferred to a new GitHub username or organization (for example, `kollamparampil-org`):

1. **GitHub Actions**: Push any commit (or manually trigger **Actions → Production Deploy → Run workflow**) on `main`. GitHub Actions automatically builds and publishes:
   - `ghcr.io/<new_owner_lowercase>/family-backend:latest`
   - `ghcr.io/<new_owner_lowercase>/family-frontend:latest`
2. **Package Visibility (or PAT)**:
   - Make both GHCR packages **Public** under GitHub Packages settings *(simplest — requires no token on VPS)*, **OR** run `docker login ghcr.io` as `deploy` on the VPS with a GitHub PAT having `read:packages`.
3. **Update the VPS**:
   ```bash
   cd /opt/familysite
   git remote set-url origin https://github.com/<NEW_OWNER>/familysite.git
   # Update OWNER_LC in .env to lowercase GitHub username/org
   sed -i 's/^OWNER_LC=.*/OWNER_LC=<new_owner_lowercase>/' /opt/familysite/.env
   cd /opt/familysite/infra/production
   docker compose pull
   docker compose up -d
   ```
Watchtower will automatically track and deploy every future push to `main` within 5 minutes.

---

## 5. Everyday Operations Runbook

### Check System Health, RAM & Disk
```bash
ssh deploy@148.113.26.234
docker ps
docker stats --no-stream
free -h
df -h /
```

### View Logs
```bash
docker logs --tail 100 -f familysite-backend
docker logs --tail 100 -f familysite-frontend
docker logs --tail 100 -f traefik
docker logs --tail 50 watchtower
```

### Restart or Manually Pull Latest Images
```bash
cd /opt/familysite/infra/production
docker compose pull
docker compose up -d
```

### Reset a Django Admin Password from the VPS
```bash
docker exec -it familysite-backend python manage.py changepassword admin
```

### Manually Run Daily Celebration Posters
```bash
# Dry run (preview only)
docker exec familysite-backend python manage.py generate_daily_posters --dry-run

# Generate for today
docker exec familysite-backend python manage.py generate_daily_posters
```

### Run a Manual Backup & Restore From Backup
Backups are stored daily in `/var/backups/familysite/`:
```bash
# Trigger manual backup now
/opt/familysite/infra/scripts/backup.sh
ls -lh /var/backups/familysite/

# Restore a PostgreSQL backup (replace filename)
source /opt/familysite/.env
gunzip -c /var/backups/familysite/db_YYYYMMDD_HHMMSS.sql.gz | docker exec -i familysite-db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"

# Restore media archive (recreate backend afterwards so bind mount refreshes)
sudo tar -xzf /var/backups/familysite/media_YYYYMMDD_HHMMSS.tar.gz -C /opt/familysite/Backend
sudo chown -R 100:102 /opt/familysite/Backend/media
cd /opt/familysite/infra/production && docker compose up -d --force-recreate backend
```

### Check Security Services (UFW, Fail2Ban, CrowdSec)
```bash
sudo ufw status verbose
sudo fail2ban-client status sshd
sudo cscli decisions list
sudo cscli bouncers list

# If a legitimate IP is ever accidentally banned by CrowdSec:
sudo cscli decisions delete --ip <IP_ADDRESS>
```

---

## 6. Using the Django Admin Portal

Log in at `https://api.kollamparampil.com/admin/`.
- The **Dashboard** shows live member counts, branch distribution (click any branch to filter), actionable alerts (e.g., unlinked committee members), and recent updates.
- Open **Overview → Directory & Admin Guide** (`/admin/directory-guide/`) for a complete map of every admin section, which website page it updates, and step-by-step instructions for non-technical family administrators.
