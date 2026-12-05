import os,glob,re
base=os.path.join("wiki","syntheses","行业")
files=[p for p in glob.glob(os.path.join(base,"*","*.md"))]
print("pages:",len(files))
for p in files:
    t=open(p,encoding="utf-8").read()
    name=os.path.basename(p)[:-3]
    m=re.search(r"成分股 / 可评分 \| ([\d ]+ / [\d ]+)",t)
    if not m or m.group(1).strip().endswith("/ 0"):
        print("EMPTY-DATA",p, m.group(1) if m else "no-table")
# dirs and their files
for d in sorted(glob.glob(os.path.join(base,"*"))):
    if os.path.isdir(d):
        fs=os.listdir(d)
        if len(fs)==0: print("EMPTY-DIR",d)
