# 独立早盘 10 点采集（Ubuntu 22.04 / systemd）

GitHub schedule 可能延迟数小时；本方案在现有常开腾讯云服务器直接运行原有行情脚本，非通过 workflow_dispatch 排队。北京时间周一至周五 10:02 首次尝试、10:05 和 10:08 只重试未成功的 feed。节假日源时间不符合当日窗口时拒绝发布。不补造历史实时数据。

- morning-feed：沿用 scripts/morning_snapshot.py 的两指数、来源时间和判断规则。
- quote-feed：沿用原有主板筛选预检、最多120只候选及70%覆盖/60%新鲜度约束；额外要求真实来源及采集时间属于当天10:00—10:10。沿用现有盘中信号记录器。
- 只正常推送两个数据分支；并发冲突时重新读取远端，不覆盖已有今天的指数或更新的股票行情。不改 main、盘后任务、策略、成本或持仓。
- 运行时仅拉取 main 的指定小文件。无新增第三方付费 API。每个 feed 每天成功后停止重试。
- 服务器必须能访问 GitHub SSH 与腾讯行情接口；服务器时钟应同步 NTP。GitHub Actions 早盘原任务仍作为非准点备用。

## 安装（在腾讯云非 root 日常账户中操作）

先使用服务器已有的 GitHub 写入授权，或在服务器生成单独的 SSH 密钥，只把公钥添加到该仓库 Settings → Deploy keys，勾选 Allow write access。不要把私钥或 Token 粘贴进聊天、仓库或命令行。应核对 GitHub 官方 SSH host key 指纹后再接受连接。部署账户需能执行 git ls-remote 和向该仓库指定分支推送。

从仓库 main 获取本目录三个文件（run.py、ashare-morning.service、ashare-morning.timer），在该目录执行：

```sh
mkdir -p ~/.local/share/ashare-morning ~/.config/systemd/user
install -m 700 run.py ~/.local/share/ashare-morning/run.py
install -m 644 ashare-morning.service ashare-morning.timer ~/.config/systemd/user/
sudo loginctl enable-linger "$USER"
systemctl --user daemon-reload
systemctl --user enable --now ashare-morning.timer
systemctl --user list-timers ashare-morning.timer
```

非采集时间运行 service 只打印窗口外并安全退出，不伪造行情。真正验收必须在下一交易日 10:10 后检查日志及两个 feed 的源时间、覆盖率：

```sh
journalctl --user -u ashare-morning.service --since today --no-pager
git ls-remote git@github.com:gritechomepm-art/ashare-quant-personal.git refs/heads/morning-feed refs/heads/quote-feed
```

如果停用独立采集，仅执行 systemctl --user disable --now ashare-morning.timer；原盘后/早盘 GitHub 流程不受影响。仅提交代码不表示服务器已安装或下一交易日已验收。
