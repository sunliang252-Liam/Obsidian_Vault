set +e
echo "=== VENV/PIP ==="
python3 -m venv /tmp/vtest >/dev/null 2>&1 && echo "venv: ????" || echo "venv: ??"
/tmp/vtest/bin/pip --version 2>&1 | head -1
rm -rf /tmp/vtest
echo "=== PKG COUNT ==="
dpkg -l 2>/dev/null | grep -c "^ii"
echo "=== DOCKER DESKTOP EXE ==="
[ -f "/mnt/c/Program Files/Docker/Docker/Docker Desktop.exe" ] && echo "Docker Desktop ???" || echo "Docker Desktop ???"
echo "=== HOME SIZE ==="
du -sh /home/syj-lss 2>/dev/null
echo "=== DISTRO SIZE ==="
df -h / | tail -1