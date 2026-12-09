echo "=== SUDO ==="
sudo -n true 2>&1 && echo "sudo: 免密可用" || echo "sudo: 需要密码"
echo "=== DOCKER ==="
docker version --format "{{.Server.Version}}" 2>&1 | head -3
systemctl is-active docker 2>&1
echo "=== PIP/venv ==="
python3 -m pip --version 2>&1 | head -2
python3 -m venv --help >/dev/null 2>&1 && echo "venv: OK" || echo "venv: 缺 ensurepip"
echo "=== NETWORK ==="
timeout 8 curl -s -o /dev/null -w "baidu=%{http_code}\n" https://www.baidu.com 2>&1
timeout 8 curl -s -o /dev/null -w "vps18080=%{http_code}\n" http://67.216.201.237:18080/health 2>&1
timeout 8 curl -s -o /dev/null -w "cf=%{http_code}\n" https://1.1.1.1 2>&1
echo "=== VAULT ==="
ls -d /mnt/d/Workspace/Obsidian_Vault 2>&1 && ls /mnt/d/Workspace/Obsidian_Vault | head -8
echo "=== SYSTEMD SERVICES ==="
systemctl list-units --type=service --state=running --no-pager --no-legend 2>/dev/null | head -10
echo "=== LISTEN PORTS ==="
ss -tlnp 2>/dev/null | head -10