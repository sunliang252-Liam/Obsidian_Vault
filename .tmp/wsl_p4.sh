set +e
echo "=== VPS FROM WSL ==="
timeout 10 curl -s -o /dev/null -w "vps_18080=%{http_code}\n" http://67.216.201.237:18080/health
echo "curl_rc=$?"
echo "=== GATEWAY ==="
ip route show default | head -2
GW=$(ip route show default | awk '{print $3}')
echo "gw=$GW"
timeout 6 curl -s -o /dev/null -w "host_clash=%{http_code}\n" -x http://$GW:7890 http://67.216.201.237:18080/health
echo "clash_rc=$?"