#!/bin/bash

# https://nginx.org/en/linux_packages.html
# https://nginx.org/packages/mainline/ubuntu/

# https://www.wiz.io/blog/nginx-http2-rce-vulnerabilities
# https://ubuntu.com/security/CVE-2026-123007
# https://security-tracker.debian.org/tracker/CVE-2026-123007

sudo apt-get update
sudo apt-get install -y curl gnupg2 ca-certificates lsb-release ubuntu-keyring
#sudo apt-get install -y ufw

# Add nginx
curl https://nginx.org/keys/nginx_signing.key | gpg --dearmor | sudo tee /usr/share/keyrings/nginx-archive-keyring.gpg >/dev/null
gpg --dry-run --quiet --no-keyring --import --import-options import-show /usr/share/keyrings/nginx-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/nginx-archive-keyring.gpg] https://nginx.org/packages/ubuntu `lsb_release -cs` nginx" | sudo tee /etc/apt/sources.list.d/nginx.list
echo -e "Package: *\nPin: origin nginx.org\nPin: release o=nginx\nPin-Priority: 900\n" | sudo tee /etc/apt/preferences.d/99nginx

sudo apt update && sudo apt install -y nginx
sudo systemctl enable nginx
#systemctl status nginx

#sudo ufw allow 'Nginx HTTP'
