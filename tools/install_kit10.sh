#!/usr/bin/env bash
# install_kit10.sh - the lead's atomic install of KIT10+KIT10B (Jev at three decision points) into the live kit and
# the nine orch dirs. Pinned to the reviewed stage (REV-KIT10B PASS-WITH-FIXES). Dated backup first; aborts before any
# write when a pin or a live baseline does not match. Never runs install.sh, never touches a repo's ORCH.md.
set -euo pipefail
K=/home/lukas/orch-kit-staging/KIT10; L=$HOME/orch-kit; S=$HOME/orch-kit-staging
pin() { [ "$(md5sum "$1" | cut -c1-12)" = "$2" ] || { echo "PIN MISMATCH $1 (want $2, got $(md5sum "$1" | cut -c1-12))"; exit 1; }; }
# 1. the reviewed stage
pin $K/jev.py 6347c776c9f6; pin $K/test_jev.sh 385184e60c05; pin $K/ORCH-BASE.md e76801bab61f
pin $K/jev.sh 8dcb6079e3e9; pin $K/install.sh 43fa61a2a447; pin $K/ORCH-ECONOMY.md b3cb62f96598
# 2. the live baselines the stage was derived from
for f in ORCH-BASE.md:575e64530f3f ORCH-ECONOMY.md:51646d5d33d6 install.sh:f84c6e59a30b; do pin $L/${f%%:*} ${f##*:}; done
[ ! -e $L/jev.sh ] && [ ! -e $L/jev.py ] || { echo "jev.sh/jev.py already in the live kit"; exit 1; }
# 3. the stage's own tests, run by the lead
r=$(cd $S && timeout -s KILL 150 bash KIT10/test_jev.sh 2>&1 | tail -1); echo "staged tests: $r"
[ "$r" = "tests: 77, failed: 0" ] || { echo "staged tests not green: $r"; exit 1; }
# 4. backup
B=$HOME/orch-kit.bak-KIT10-$(date +%Y-%m-%d-%H%M%S); cp -a $L "$B"; mkdir -p "$B.repos"
echo "backup: $B"
# 5. install into the kit root (atomic per file)
for f in jev.sh jev.py ORCH-BASE.md ORCH-ECONOMY.md install.sh; do
  cp -p $K/$f $L/$f.new
  case $f in jev.sh|jev.py) chmod 755 $L/$f.new ;; *) chmod 644 $L/$f.new ;; esac
  mv -f $L/$f.new $L/$f
done
# 6. the nine orch dirs: the two tools always; the economy doc only where it is still the live baseline
for repo in factory-multiline memPortulaca openBella oraFR shadow splatworld teacher videoED_v01 orch-kit-staging; do
  o=$HOME/$repo/orch; [ -d "$o" ] || { echo "no orch dir: $repo"; continue; }
  cp -p $K/jev.sh $K/jev.py $o/ && chmod 755 $o/jev.sh $o/jev.py
  if [ -f $o/ORCH-ECONOMY.md ]; then
    m=$(md5sum $o/ORCH-ECONOMY.md | cut -c1-12)
    if [ "$m" = 51646d5d33d6 ]; then mkdir -p "$B.repos/$repo"; cp -p $o/ORCH-ECONOMY.md "$B.repos/$repo/"; cp -p $K/ORCH-ECONOMY.md $o/ORCH-ECONOMY.md.new && mv -f $o/ORCH-ECONOMY.md.new $o/ORCH-ECONOMY.md; echo "$repo: tools + ORCH-ECONOMY.md"
    else echo "$repo: tools only (ORCH-ECONOMY.md is $m, not the baseline)"; fi
  else echo "$repo: tools only (no ORCH-ECONOMY.md)"; fi
done
# 7. verify
for f in jev.sh jev.py ORCH-BASE.md ORCH-ECONOMY.md install.sh; do cmp -s $K/$f $L/$f && echo "kit $f $(md5sum $L/$f | cut -c1-12) ok"; done
echo "curve on the live kit: $(bash $L/test/curve.sh $L 2>&1 | tail -1)"
echo "docs diff vs backup: ORCH-BASE +$(diff "$B/ORCH-BASE.md" $L/ORCH-BASE.md | grep -c '^>') line; ORCH-ECONOMY +$(diff "$B/ORCH-ECONOMY.md" $L/ORCH-ECONOMY.md | grep -c '^>') line; install.sh +$(diff "$B/install.sh" $L/install.sh | grep -c '^>') line"
echo "INSTALL OK"
