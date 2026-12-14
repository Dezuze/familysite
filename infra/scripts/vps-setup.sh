#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Kollamparambil Family - Ubuntu 24.04 VPS Provisioning & Hardening Script
# Target: 2 vCPU / 4 GB RAM / 40 GB SSD
# ==============================================================================

DEPLOY_USER="${DEPLOY_USER:-deploy}"
APP_DIR="${APP_DIR:-/opt/familysite}"
SWAP_SIZE="${SWAP_SIZE:-2G}"
TIMEZONE="${TIMEZONE:-Asia/Kolkata}"

echo "=== [1/8] Updating system packages & timezone ($TIMEZONE) ==="
export DEBIAN_FRONTEND=noninteractive
timedatectl set-timezone "$TIMEZONE" || true
apt-get update -y
apt-get upgrade -y
apt-get install -y \
  ca-certificates \
  curl \
  gnupg \
  lsb-release \
  git \
  ufw \
  fail2ban \
  unattended-upgrades \
  apt-listchanges \
  logrotate \
  jq \
  acl

echo "=== [2/8] Configuring $SWAP_SIZE swap file & kernel tuning ==="
if ! swapon --show | grep -q '/swapfile'; then
  fallocate -l "$SWAP_SIZE" /swapfile || dd if=/dev/zero of=/swapfile bs=1M count=2048
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  grep -q '/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

cat > /etc/sysctl.d/99-familysite.conf <<'EOF'
vm.swappiness=10
vm.vfs_cache_pressure=50
net.core.somaxconn=1024
EOF
sysctl --system >/dev/null

# Cap systemd journal size so logs never fill the 40 GB SSD
mkdir -p /etc/systemd/journald.conf.d
cat > /etc/systemd/journald.conf.d/99-limit.conf <<'EOF'
[Journal]
SystemMaxUse=150M
MaxRetentionSec=14day
EOF
systemctl restart systemd-journald || true

echo "=== [3/8] Creating non-root deploy user & syncing SSH keys ==="
if ! id -u "$DEPLOY_USER" >/dev/null 2>&1; then
  adduser --disabled-password --gecos "" "$DEPLOY_USER"
fi
usermod -aG sudo "$DEPLOY_USER"
echo "$DEPLOY_USER ALL=(ALL) NOPASSWD:ALL" > "/etc/sudoers.d/90-$DEPLOY_USER"
chmod 440 "/etc/sudoers.d/90-$DEPLOY_USER"

if [ -f /root/.ssh/authorized_keys ]; then
  mkdir -p "/home/$DEPLOY_USER/.ssh"
  cp /root/.ssh/authorized_keys "/home/$DEPLOY_USER/.ssh/authorized_keys"
  chown -R "$DEPLOY_USER:$DEPLOY_USER" "/home/$DEPLOY_USER/.ssh"
  chmod 700 "/home/$DEPLOY_USER/.ssh"
  chmod 600 "/home/$DEPLOY_USER/.ssh/authorized_keys"
fi

echo "=== [4/8] Hardening SSH (key-only authentication) ==="
if [ -s /root/.ssh/authorized_keys ]; then
  cat > /etc/ssh/sshd_config.d/99-hardening.conf <<'EOF'
PermitRootLogin prohibit-password
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
MaxAuthTries 4
ClientAliveInterval 300
ClientAliveCountMax 2
X11Forwarding no
EOF
  mkdir -p /run/sshd
  sshd -t
  systemctl reload ssh || systemctl restart ssh || systemctl restart ssh.socket
else
  echo "WARNING: /root/.ssh/authorized_keys is empty; skipping PasswordAuthentication no to prevent lockout."
fi

echo "=== [5/8] Configuring UFW firewall ==="
ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

echo "=== [6/8] Configuring Fail2Ban & Unattended Upgrades ==="
cat > /etc/fail2ban/jail.local <<'EOF'
[DEFAULT]
bantime = 1h
findtime = 10m
maxretry = 5
backend = systemd

[sshd]
enabled = true
port = ssh
EOF
systemctl enable --now fail2ban
systemctl restart fail2ban

cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT::Periodic::AutocleanInterval "7";
EOF
systemctl enable --now unattended-upgrades

echo "=== [7/8] Installing Docker Engine & Compose v2 ==="
if ! command -v docker >/dev/null 2>&1; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo \
    "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu \
    $(. /etc/os-release && echo "$VERSION_CODENAME") stable" > /etc/apt/sources.list.d/docker.list
  apt-get update -y
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi

cat > /etc/docker/daemon.json <<'EOF'
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  },
  "live-restore": true
}
EOF
systemctl enable --now docker
systemctl restart docker
usermod -aG docker "$DEPLOY_USER"

# Ensure valid Docker config.json exists for Watchtower bind mount
for UHOME in /root "/home/$DEPLOY_USER"; do
  mkdir -p "$UHOME/.docker"
  if [ ! -f "$UHOME/.docker/config.json" ]; then
    echo '{}' > "$UHOME/.docker/config.json"
  fi
done
chown -R "$DEPLOY_USER:$DEPLOY_USER" "/home/$DEPLOY_USER/.docker"

echo "=== [8/8] Installing CrowdSec + Firewall Bouncer + Traefik Log Collection ==="
if ! command -v cscli >/dev/null 2>&1; then
  curl -s https://install.crowdsec.net | bash
  apt-get update -y
  apt-get install -y crowdsec crowdsec-firewall-bouncer-iptables
fi

cscli collections install crowdsecurity/linux crowdsecurity/sshd crowdsecurity/traefik crowdsecurity/http-cve crowdsecurity/base-http-scenarios || true

mkdir -p "$APP_DIR/infra/production/traefik/logs"
touch "$APP_DIR/infra/production/traefik/logs/access.log"

cat > /etc/crowdsec/acquis.d/traefik.yaml <<EOF
filenames:
  - ${APP_DIR}/infra/production/traefik/logs/access.log
labels:
  type: traefik
EOF

cat > /etc/logrotate.d/familysite-traefik <<EOF
${APP_DIR}/infra/production/traefik/logs/access.log {
    daily
    rotate 7
    compress
    delaycompress
    missingok
    notifempty
    copytruncate
}
EOF

systemctl enable --now crowdsec crowdsec-firewall-bouncer
systemctl restart crowdsec crowdsec-firewall-bouncer

echo "=== VPS provisioning complete! ==="
