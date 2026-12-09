set +e
echo "=== DOCKER DESKTOP ==="
if [ -f "/mnt/c/Program Files/Docker/Docker/Docker Desktop.exe" ]; then echo "installed"; else echo "not-installed"; fi
echo "=== ENSUREPIP ==="
python3 -m ensurepip --version 2>&1 | head -2
echo "=== PYTHON PKGS IN DISTRO ==="
ls /usr/lib/python3/dist-packages 2>/dev/null | head -12
echo "=== WSL VERSION ==="
wsl.exe --version 2>&1 | iconv -f UTF-16LE -t UTF-8 2>/dev/null | head -5