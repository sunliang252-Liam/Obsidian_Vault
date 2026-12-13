---
title: VPS IPv6 与 REALITY 改造日志（2026-12-12）
date: 2026-12-12
tags:
  - 基础设施
  - VPS
  - IPv6
  - REALITY
  - 工作日志
status: 阶段完成 · 有遗留
---

# 2026-12-12 工作日志：VPS IPv6 复核、数据库迁移核查、REALITY 出口改造

> 一条主线：**把「家宽 → 海外 VPS」这条路从"能用但不稳"改成"可验证、可自愈、加密"**。
> 结论先行：IPv6 通道确认可用且开机自启；数据库"迁了一半"（数据在本地、同步没迁）；出口已从明文 VLESS 换成 REALITY@443（伪装 www.apple.com），并加了 Tushare 直连例外规则。

---

## 0. 一句话结论

| 事项 | 结论 |
|---|---|
| VPS IPv6 | **已弄好**，6in4 隧道，重启后自启，SSH/端口实测通过 |
| 数据库迁移 | **迁了一半**：本地 WSL 有完整库（到 12-10），VPS 旧库停在 12-04 且 cron 仍每天空转 |
| 同步链路 | 公告日报同步已跑通（12-09～12-11 落盘）；行情同步缺 12-11，定时任务未生效 |
| 代理出口 | **REALITY@443 已上线**，伪装 www.apple.com，多 SNI 全部实测通过 |
| 模型服务地区 | US/洛杉矶，Gemini/Claude/OpenAI 的地区校验**全部通过** |

---

## 1. VPS 的 IPv6：从"未解决"到"已弄好"

### 1.1 背景
上一轮（12-12 早些时候）在备忘录 `20-本机IPv6配置过程.md` 附录 B 里留下的结论是「100% 超时、所有端口不通、未解决」。今天复核，**该结论已失效**。

### 1.2 实测（北京时间 12-12 17:0x）

| 探测 | 结果 |
|---|---|
| 本机 ping6 目标 | 166ms，2/2 收，0% 丢（对照 Cloudflare 78ms） |
| 本机 → `[2607:8700:5500:750d::2]:22` | 180ms，读到 `SSH-2.0-OpenSSH_8.9p1 Ubuntu-3ubuntu0.18` |
| SSH 登录 | 成功（hostname `valuable-pod-1.localdomain`） |
| VPS 出网 v6 | `curl -6 ifconfig/icanhazip` 返回自身 v6 |
| VPS → ping6 Cloudflare | 1.2ms，0% 丢 |
| IPv4 `67.216.201.237:22` | **连上即被 RST**（GFW 拦截），所以 v6 是唯一稳定入口 |

### 1.3 配置方式（关键）

```
方式        6in4 SIT 隧道（不是原生 v6）
接口        ipv6net（POINTOPOINT, NOARP, MTU 1480）
本端        local 67.216.201.237 → remote 45.32.66.87（Vultr 侧对端）
地址        2607:8700:5500:750d::2/64
路由        default dev ipv6net metric 1024
脚本        /etc/init_ipv6_tunnel（由 /etc/init.d/ipv6net 调用）
自启        systemctl is-enabled ipv6net → enabled（rc2~rc5 均有 S11ipv6net）
验证        12-12 08:18 UTC 重启后 journal 有 "Starting LSB: SIT IPv6 tunnel" → Link UP
```

> 判定口径：**出网通 + 入站通 + 重启存活**三件齐全才算弄好，只证明"地址在"不算。

### 1.4 附属发现
- 这台机器就是 `reports/vps/README.md` 里那台，**IP 已从 `67.209.191.213` 换成 `67.216.201.237`**（服务清单、内核、磁盘占用完全一致）。
- VPS 上 `/opt/fintech`、`/root/ann-daily`、`/opt/scan` 都在；`/root` 下有**两个 ann-daily 目录**（其一权限 777），待清理。

---

## 2. 数据库迁移核查：迁了一半

### 2.1 现状对照（12-12 17:05 实测）

| 项目 | 本机 WSL（127.0.0.1:18080） | VPS（v6） |
|---|---|---|
| 数据库 | PostgreSQL 16，`/var/lib/postgresql/16/main` | PostgreSQL 15 |
| `fintech_db` | **5.5 GB / 77 表** | 5.7 GB / 75 表 |
| `stock_daily_hist` | 5,119,029 行，最新 **20261210** | 5,096,712 行，停在 **20261204** |
| ro-sql | 跑着（18080，经 wslrelay 暴露） | 也还在跑（18080，仅 IPv4） |
| 每日同步 | 无 cron/timer；由 Windows 计划任务驱动 | 10 条 cron 全在，**全部失败** |

### 2.2 VPS 侧为什么停在 12-04

```
2026-12-10 09:00:04 [ERROR] 获取交易日历失败: api.waditu.com 连接超时
2026-12-11 09:00:04 [ERROR] 同上
2026-12-12 09:00:04 [ERROR] 同上
```

- 不是 token 失效，是**那台机器出网打不通 `api.waditu.com`**（实测 `curl -6/https` 均 000，而国内直连 200）。
- 连带副作用：08:45 的 token 巡检每天判「token 失效」并**给你 QQ 邮箱发一封误报邮件**。

### 2.3 本机侧缺口

- `daily_update.cmd`（计划任务 `VaultDailyUpdate`，每天 18:30）**上次结果 `0x800710e0`**，日志里只有 12-11 10:32 一次手工运行记录。
- 那次运行的结果：`adj_factor`/`stk_limit` 已到 **20261211**，`stk_daily_basic` 到 12-10，但 `stock_daily_hist` **缺 12-11**（12-11 是交易日）。
- WSL 里没有 cron/timer，`/opt/fintech` 只有 `ro_sql_server.py`（没有 repo 和同步脚本）——**同步链路没有真正迁到本机**。

### 2.4 公告日报同步（这条是通的）

`tools/sync_vps_daily.py` 走 v6 实跑一次，成功落盘：

| 日期 | 写入文件 | wikilinks |
|---|---|---|
| 2026-12-09 | `raw/daily/2026-12-09_公告机会日报-盘后.md` | 475 |
| 2026-12-10 | `raw/daily/2026-12-10_公告机会日报-盘后.md` | 268 |
| 2026-12-11 | `raw/daily/2026-12-11_公告机会日报-盘后.md` | 502 |

`failures: []`，`overview: true`。

---

## 3. 同步链路改造：把 v6 写死成入口

### 3.1 SSH 入口统一

`~/.ssh/config`（新建）：

```sshconfig
Host vps
    HostName 2607:8700:5500:750d::2
    User root
    Port 22
    AddressFamily inet6
    IdentityFile ~/.ssh/id_ed25519
    ConnectTimeout 10
    ServerAliveInterval 30
    ServerAliveCountMax 3
    StrictHostKeyChecking accept-new

Host vps4          # 旧 IPv4，仅排查用
    HostName 67.216.201.237
```

- 公钥已装到 VPS，**免密登录验证通过**。
- `~/.dsh/config/vps.txt` 改成 `host=2607:8700:5500:750d::2`，`password` 清空（保留注释说明）。

### 3.2 同步脚本加固

`tools/sync_vps_daily.py`：

- `ssh()` 增加 `-o AddressFamily=inet6`、`ServerAliveInterval=15`、`ServerAliveCountMax=3`；
- 失败**重试 3 次**（5s/10s 退避），最终失败抛错而不是静默返回空串（守住"不写空页"的红线）；
- 新增 `import time`。

### 3.3 探活脚本

`tools/vps_probe.py`：只认**真实 TCP + SSH banner**，不用 ping（本机 TUN 会伪造 ICMP）。

```
{"ts":"2026-12-12T17:09:46","target":"[2607:8700:5500:750d::2]:22",
 "tcp6_ok":true,"tcp6":"2.0 440ms","ssh_ok":true,"ssh":"ok","tunnel_ok":true,"ok":true}
```

---

## 4. 代理出口改造（今天耗时最多的一段）

### 4.1 先纠正两个事实

1. **真正的 v2rayN 在 `F:\360Downloads\Software\v2rayN\v2rayN-windows-64\v2rayN-windows-64\`**，`C:\Users\SYJ-LSS\OneDrive\v2rayN-windows-64` 是一份没在跑的旧副本（我一度改错，已用 `.bak` 还原）。
2. **家宽到 `67.216.201.237:22` 被 RST，但 `:8443` 可通**——所以旧的 VLESS@8443 一直能用，"v4 全封"的说法只对 SSH 端口成立。这里更正了之前的判断。

### 4.2 断网事故与根因（重要教训）

- 现象：强杀 v2rayN 后全机"没网"，模型 API 也断。
- 根因：系统代理 `ProxyEnable=1`、`ProxyServer=127.0.0.1:10808`。**v2rayN 正常退出会清掉这条设置，`taskkill /F` 不会**，注册表继续指向死端口 → 所有走系统代理的程序瞬间失联。
- 处置：把停机流程固化成工具（见 4.3），此后每次切换都先关代理、起不来也保证有网。

### 4.3 安全重启工具

`tools/v2ray_safe_restart.py`：

```
关系统代理 → 停 v2rayN →（--hook 改配置）→ 启动 → 等 10808 就绪 →
恢复系统代理 → 探测（出口 IP / google / waditu）
```

任一步失败都把系统代理留成"关闭"，保证机器不失去网络。

配套的一次性钩子：

| 脚本 | 作用 |
|---|---|
| `tools/v2ray_edit_v6.py` | 克隆现有档案改成 v6 地址；给当前路由插入 Tushare 直连规则 |
| `tools/v2ray_edit_reality.py` | 新增 REALITY 档案（443、SNI、pbk、shortId）并设为活动 |
| `tools/v2ray_port_443.py` / `v2ray_fix_port.py` | 端口 8444→443 / 误改 8443 后改回 443 |

### 4.4 REALITY 排障过程（结论比结果值钱）

| 尝试 | 现象 | 结论 |
|---|---|---|
| Xray 26 服务端 + 26 客户端，dest=microsoft | 服务端 `handshake did not complete successfully` | **伪装站不能选 www.microsoft.com** |
| Xray 1.8.24 服务端 + 26 客户端 | 客户端 `received real certificate (potential MITM)` | 26 与 1.8 的 REALITY **互不兼容** |
| 1.8 服务端 + 1.8 客户端，换 dest 逐个试 | apple/cloudflare/dl.google/bing/amazon **全部 200**；baidu 失败 | dest 是本机的胜负手 |
| 26 服务端 + 26 客户端，dest=apple，回环 | 200 | 组合成立 |
| 26 服务端 + 26 客户端，dest=apple，家宽 v6 | 200（1.4s） | 端到端成立 |

附带确认：Xray 26 的 VLESS 新增 `vlessenc`（`mlkem768x25519plus.native.<ttl>.<key>`），`decryption: none` 仍可用；`mldsa65Seed/Verify` 未启用时必须留空。

### 4.5 最终形态

| 项目 | 值 |
|---|---|
| 节点名 | `VPS-US-v6-REALITY` |
| 入口 | `[2607:8700:5500:750d::2]:443` |
| 协议 | VLESS + REALITY（tcp） |
| 伪装目标 | `www.apple.com:443`（serverNames 另含 `apple.com`、`www.apple.cn`） |
| 客户端参数 | fingerprint=chrome、pubkey=`7MtBm_b8…`、shortId=`a1b2c3d4e5f6a7b8`、spiderX=`/` |
| 服务端文件 | `/usr/local/etc/xray/reality-443.json` + `xray-reality.service` |
| 出口 | `67.216.201.237`（v4）/ `2607:8700:5500:750d::2`（v6），LA / AS25820 IT7 Networks |
| 伪装校验 | 无认证直连 443 → 返回 **Apple Inc. 真证书** |
| 连通性 | 6/6 连续成功：google 200（0.7–1.8s）、api.github 200、api.deepseek 401（=通） |

### 4.6 端口与暴露面

| 端口 | 服务 | 状态 |
|---|---|---|
| 443 | REALITY（伪装 apple） | 主用 |
| 8388 | Shadowsocks（chacha20-ietf-poly1305，双栈，已关 UDP） | 加密备用 |
| 22 | SSH | 必需（走 v6） |
| 54321 | x-ui 面板（0.3.2，对公网） | **待收紧**（建议改只听 127.0.0.1 + SSH 隧道） |
| 8443 | 原明文 VLESS（x-ui inbound #1） | 已 `enable=0` 停用，可一条 SQL 恢复 |

### 4.7 为什么是 443 而不是 8443

| 配置 | 观察者看到什么 | 判断 |
|---|---|---|
| REALITY @ 443 | TLS1.3 + SNI `www.apple.com`，与真访问 apple 一致 | 最不显眼 |
| REALITY @ 8443 | SNI 写 apple，但 apple 从不在 8443 提供 HTTPS | 端口与 SNI 矛盾，最易被规则命中 |
| 明文 VLESS @ 8443 | 裸 TCP，握手即暴露代理特征 | 最差（已停用） |

xray 自己也会警告：`REALITY: Listening on non-443 ports may get your IP blocked by the GFW`。

---

## 5. 出口地区与模型服务可用性

`tools/provider_check.py`（新增）实测：

```
代理: 127.0.0.1:10808
出口: v4=67.216.201.237  v6=2607:8700:5500:750d::2  geo=US/Los Angeles  org=AS25820 IT7 Networks

  Gemini API           ok             地区校验已通过（只差有效 key）
  Claude API           ok             端点可达（HTTP 405，只是没带 key）
  OpenAI API           ok             端点可达（HTTP 401）
  claude.ai            bot_check      风控/人机校验（不等于地区受限）
  gemini.google.com    ok
  chatgpt.com          ok

结论: 地区层面可用
```

判定逻辑：抓各家自己的地区报错（Gemini 的 `FAILED_PRECONDITION: User location is not supported`、Claude/OpenAI 的 `unsupported_country`），纯 Cloudflare 403 记为 `bot_check`，避免把风控误报成封锁。

**风险提醒**：这是**数据中心 IP**（IT7 Networks），Claude 网页端可能频繁人机校验；API 端不受影响。网页版还受"账号注册地"约束，换 IP 解决不了。

---

## 6. 今天的文件改动清单

### 6.1 新建

| 路径 | 用途 |
|---|---|
| `D:\Workspace\Obsidian_Vault\tools\vps_probe.py` | VPS v6 探活（TCP+SSH banner，禁用 ping） |
| `D:\Workspace\Obsidian_Vault\tools\v2ray_safe_restart.py` | 安全重启 v2rayN（先关系统代理） |
| `D:\Workspace\Obsidian_Vault\tools\v2ray_edit_v6.py` | 加 v6 档案 + Tushare 直连规则 |
| `D:\Workspace\Obsidian_Vault\tools\v2ray_edit_reality.py` | 加 REALITY 档案并置为活动 |
| `D:\Workspace\Obsidian_Vault\tools\v2ray_port_443.py` | 档案端口 8444→443 |
| `D:\Workspace\Obsidian_Vault\tools\v2ray_fix_port.py` | 误改 8443 后改回 443 |
| `D:\Workspace\Obsidian_Vault\tools\provider_check.py` | 出口地区 + 模型服务可用性自查 |
| `C:\Users\SYJ-LSS\.ssh\config` | `ssh vps` 别名（强制 inet6） |
| `C:\Users\SYJ-LSS\.ssh\askpass.sh` | 密码免交互（仅供一次性装公钥，可删） |
| VPS `/usr/local/etc/xray/reality-443.json` | REALITY 入站配置 |
| VPS `/etc/systemd/system/xray-reality.service` | REALITY 服务单元 |
| VPS `/usr/local/bin/xray-legacy` | Xray 1.8.24（排障用，现未使用） |

### 6.2 修改

| 路径 | 改动 |
|---|---|
| `D:\Workspace\Obsidian_Vault\tools\sync_vps_daily.py` | `ssh()` 强制 inet6 + 3 次重试；新增 `import time` |
| `C:\Users\SYJ-LSS\.dsh\config\vps.txt` | host → v6，password 清空 |
| VPS `/etc/shadowsocks-libev/config.json` | `server: "::"`（双栈）、`mode: tcp_only` |
| VPS `/etc/x-ui/x-ui.db` | inbound #1 `enable=0`（停用明文 8443） |
| VPS `/etc/systemd/system/xray-reality.service` | ExecStart → `reality-443.json` |

### 6.3 备份（可回滚）

- `~/.ssh/config.bak-*`、`~/.dsh/config/vps.txt.bak-*`
- `guiNDB.db.bak-*` / `guiNConfig.json.bak-*`（F: 与 OneDrive 两份都有）
- `/etc/x-ui/x-ui.db.bak-*`、`/etc/shadowsocks-libev/config.json.bak-*`
- `tools/sync_vps_daily.py.bak-*`

---

## 7. 遗留事项（按优先级）

1. **补 12-11 行情**：`stock_daily_hist` 缺 20261211（12-11 是交易日），不然周末复盘少一天。
2. **修本地定时任务**：`VaultDailyUpdate` 上次 `0x800710e0`，18:30 的自动运行没真正跑成；`daily_update.log` 只有一次手工记录。
3. **停 VPS 上空转的 10 条 fintech cron**，并把库降成只读冷备（顺带停掉误报邮件）。
4. **收紧 54321 面板**：老版 x-ui 0.3.2 直接对公网，建议改听 127.0.0.1 + `ssh -L` 隧道。
5. **更正台账**：`reports/vps/README.md` 4 处旧 IP（`67.209.191.213`）、ro-sql 端点已迁回本地；备忘录 `20-本机IPv6配置过程.md` 附录 B 需从"未解决"改为"已解决"并附今天的数据。
6. **清理 v2rayN 死档案**：`LSS`、`VPS-US-v6-LA`（8443 已停用）可删，只留 `VPS-US-v6-REALITY`（+ 需要时留一条 SS）。
7. **可选**：443 上再补 apple 系 serverNames 已做；若要多站点（cloudflare 等）需另开高端口，平时禁用。

---

## 8. 复用命令

```bash
# 探活（v6 SSH）
python D:/Workspace/Obsidian_Vault/tools/vps_probe.py

# 换节点/改配置后安全重启 v2rayN（不会断网）
python D:/Workspace/Obsidian_Vault/tools/v2ray_safe_restart.py \
  --exe "F:/360Downloads/Software/v2rayN/v2rayN-windows-64/v2rayN-windows-64/v2rayN.exe" \
  --hook "python D:/Workspace/Obsidian_Vault/tools/v2ray_edit_reality.py"

# 只看状态 / 应急关系统代理
python tools/v2ray_safe_restart.py --status
python tools/v2ray_safe_restart.py --proxy-off

# 出口地区与模型服务自查
python D:/Workspace/Obsidian_Vault/tools/provider_check.py
```

---

## 9. 经验条目（已写入 vps-diagnostics 技能）

1. REALITY 的伪装目标必须是**能完成 TLS 转发的站**，`www.microsoft.com` 会失败；换 `www.apple.com` 立刻通。
2. Xray 26.x 与 1.8.x 的 REALITY **客户端/服务端不兼容**，两端版本必须一致。
3. 服务端报 `handshake did not complete` 时，先换 dest，再怀疑密钥（密钥可用 `cryptography` 复算 X25519 公钥自证）。
4. 判断 REALITY 是否伪装成功：`openssl s_client -connect [v6]:443 -servername <伪装域>`，应拿到**伪装站真证书**。
5. **先关系统代理再杀 v2rayN**，否则全机断网——这是今天两次事故的根因。
