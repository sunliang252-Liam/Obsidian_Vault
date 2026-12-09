#!/bin/bash
set -x
cd /mnt/f/vps_snapshot || exit 1
mkdir -p extract
date
tar xzf snapshot.tar.gz -C extract
echo "tar_exit=$?"
date
ls -lh extract
