set +e
echo "=== VPS FROM WSL ==="
curl -s -m 8 -o /dev/null -w "vps_18080=%{http_code}\n" http://67.216.201.237:18080/health
echo "rc=$?"
curl -s -m 6 -o /dev/null -w "cf_1.1.1.1=%{http_code}\n" https://1.1.1.1
echo "rc=$?"
echo "=== HOST GATEWAY / PROXY REACH ==="
GW=$(ip route show default | awk '{print $3}')
echo "gateway=$GW"
curl -s -m 5 -o /dev/null -w "host_clash_7890=%{http_code}\n" -x http://$GW:7890 http://67.216.201.237:18080/health
echo "rc=$?"
echo "=== HOME PROJECTS ==="
ls -la /home/syj-lss 2>/dev/null | tail -15
ls /home/syj-lss/*/ 2>/dev/null | head -30
echo "=== APT ==="
apt list --installed 2>/dev/null | wc -l
dpkg -l | grep -E "postgres|sqlite|jq|python3-pip" | head -5
echo "=== DOCKER DESKTOP PROC ==="
ls /mnt/c/Program\ Files/Docker/Docker/Docker\ Desktop.exe 2>/dev/null && echo "Docker Desktop ???"
echo "=== VHDX REAL USAGE ==="
du -sh / 2>/dev/null | tail -1