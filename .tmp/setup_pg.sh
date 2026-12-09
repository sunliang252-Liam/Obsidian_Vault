#!/bin/bash
# 本地 Ubuntu 24.04 (WSL) 上安装 PostgreSQL 16 并建库（分步执行，便于排错）
# 用法: wsl -d Ubuntu -u root -e bash /mnt/d/Workspace/Obsidian_Vault/.tmp/setup_pg.sh [step]
set -uo pipefail
STEP="${1:-all}"

pgver() { ls /usr/lib/postgresql 2>/dev/null | sort -V | tail -1; }

step_apt() {
  echo "== 1) apt 源与连通性 =="
  . /etc/os-release 2>/dev/null; echo "  发行版: $PRETTY_NAME"
  echo "  现有源:"; grep -h "^URIs\|^deb " /etc/apt/sources.list /etc/apt/sources.list.d/*.sources /etc/apt/sources.list.d/*.list 2>/dev/null | head -5
  echo "  -- 测试 archive.ubuntu.com --"
  timeout 12 curl -sI -o /dev/null -w "   archive.ubuntu.com: %{http_code} %{time_total}s\n" http://archive.ubuntu.com/ubuntu/dists/noble/Release || echo "   失败"
  echo "  -- 测试 mirrors.aliyun.com --"
  timeout 12 curl -sI -o /dev/null -w "   mirrors.aliyun.com: %{http_code} %{time_total}s\n" http://mirrors.aliyun.com/ubuntu/dists/noble/Release || echo "   失败"
}

step_install() {
  echo "== 2) 安装 PostgreSQL =="
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq || return 1
  apt-get install -y -qq postgresql postgresql-contrib >/dev/null || return 1
  V=$(pgver); echo "  已安装 PostgreSQL 版本: $V"
  systemctl enable --now postgresql >/dev/null 2>&1 || pg_ctlcluster "$V" main start
  systemctl is-active postgresql || true
  sudo -u postgres psql -tAc "select version()" | head -1
}

step_db() {
  echo "== 3) 建库 + 只读角色 =="
  sudo -u postgres psql -v ON_ERROR_STOP=1 <<'SQL'
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='reader') THEN
    CREATE ROLE reader LOGIN PASSWORD 'reader_local_change_me';
  END IF;
END $$;
SQL
  sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='fintech_db'" | grep -q 1 \
    || sudo -u postgres createdb fintech_db
  sudo -u postgres psql -d fintech_db -v ON_ERROR_STOP=1 <<'SQL'
CREATE TABLE IF NOT EXISTS hk_industry_plates (
    plate_code text PRIMARY KEY, plate_name text NOT NULL, stock_count int,
    updated_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS hk_industry_members (
    stock_code text PRIMARY KEY, stock_name text, plate_code text, plate_name text,
    updated_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS hk_quote_snapshot (
    stock_code text PRIMARY KEY, stock_name text, price numeric, pe numeric, pb numeric,
    dividend_yield numeric, market_cap numeric, high_52w numeric, low_52w numeric,
    beta numeric, data_date date, updated_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS hk_financials_futu (
    code text PRIMARY KEY, name text, fy int, period text, currency text, standards text,
    revenue numeric, net_profit numeric, operating_profit numeric, equity numeric,
    ocf numeric, capex numeric, fcf numeric, da numeric, ebitda numeric,
    updated_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS hk_daily_futu (
    code text NOT NULL, trade_date date NOT NULL,
    open numeric, high numeric, low numeric, close numeric,
    volume numeric, turnover numeric, pe_ratio numeric,
    PRIMARY KEY (code, trade_date));
CREATE TABLE IF NOT EXISTS hk_weekly_futu (
    code text NOT NULL, trade_date date NOT NULL,
    open numeric, high numeric, low numeric, close numeric,
    volume numeric, turnover numeric, pe_ratio numeric,
    PRIMARY KEY (code, trade_date));
GRANT SELECT ON ALL TABLES IN SCHEMA public TO reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO reader;
SQL
  echo "  表已建好"
}

step_import() {
  echo "== 4) 导入 6 份 CSV =="
  B=/mnt/d/Workspace/Obsidian_Vault/.tmp
  sudo -u postgres psql -d fintech_db -q -c "TRUNCATE hk_financials_futu, hk_daily_futu, hk_weekly_futu, hk_industry_plates, hk_industry_members, hk_quote_snapshot"
  imp() {
    sudo -u postgres psql -d fintech_db -q -v ON_ERROR_STOP=1 \
      -c "\copy $2 ($3) FROM '$B/$1' WITH (FORMAT csv, HEADER true, NULL '')" || { echo "  !! $1 失败"; return 1; }
    echo "  $2 ← $1 : $(sudo -u postgres psql -d fintech_db -tAc "select count(*) from $2") 行"
  }
  imp hk_industry_plates.csv  hk_industry_plates  "plate_code,plate_name,stock_count"
  imp hk_industry_members.csv hk_industry_members "stock_code,stock_name,plate_code,plate_name"
  imp hk_quote_snapshot.csv   hk_quote_snapshot   "stock_code,stock_name,price,pe,pb,dividend_yield,market_cap,high_52w,low_52w,beta,data_date"
  imp hk_financials_all.csv   hk_financials_futu  "code,name,fy,period,currency,standards,revenue,net_profit,operating_profit,equity,ocf,capex,fcf,da,ebitda"
  imp hk_daily_all.csv        hk_daily_futu       "code,trade_date,open,high,low,close,volume,turnover,pe_ratio"
  imp hk_weekly_all.csv       hk_weekly_futu      "code,trade_date,open,high,low,close,volume,turnover,pe_ratio"
}

V=$(pgver)
case "$STEP" in
  apt) step_apt ;;
  install) step_install ;;
  db) step_db ;;
  import) step_import ;;
  all) step_apt && step_install && step_db && step_import ;;
  *) echo "step 可选: apt|install|db|import|all"; exit 1 ;;
esac
echo "== 完成 ($STEP) =="
