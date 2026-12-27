# ReelRinse 家庭工作台

打开网页即可选择视频、预览、框选或试用灯塔示例。首次点击“上传并处理”时输入家庭访问码，验证通过后视频才会上传。关闭弹窗或输错访问码时，已选的视频和选区会保留。跳过预览时同样需要验证。

默认勾选“记住此浏览器 90 天”。在同一浏览器下次上传时无需再输码。共用设备可取消勾选，此时只设置会话 Cookie，服务端最多保留 12 小时。退出、清除网站数据、切换浏览器或授权到期后，需要重新验证。若要忘记此浏览器，请先下载并删除成片，再点击右上角退出图标。

工作台支持 MP4、MOV 和 M4V 短片，上传上限 50,000,000 字节，时长上限 60 秒。如果手机无法读取画面，工作台会先在本机重试。仍无法预览时，可对 9∶16 竖屏视频选择“跳过预览，上传并自动处理”。此方式保留片尾，后台仍检查格式、时长和尺寸。9∶16 竖屏可以使用 profiles/portrait.json 对应的 TikTok 双位置模板。水印固定时可以用手指框选一块区域，最多占画面 20%。自动检测可能漏检或误判。复杂背景、脸部或文字上可能有模糊痕迹，建议保存前播放确认。

默认保留片尾。勾选剪片尾后，仅在结尾检测到匹配模板的片尾时才剪短。导出 SDR、H.264、MP4，保留首条音轨并编码为 AAC。上限为 1080p、30 fps，支持手机旋转标记。HDR 输入会提示先转 SDR。iPhone 可先点“准备分享或存到相册”，再打开系统分享菜单。

## 运行方式

静态页面由 Cloudflare Workers Static Assets 提供。浏览器只访问同域的 /api 接口，Worker 经私有 VPC 服务和独立的 Cloudflare Tunnel 转到处理电脑 127.0.0.1 的 3003 端口。无需开放入站端口。上传和下载都经过 Cloudflare，应用不写 R2，不使用第三方 AI。Mac 需要登录用户、开机、联网、保持唤醒。合盖休眠时处理会暂停，页面仍能加载，可能提示电脑离线。

使用高熵小写家庭码。访问码保存在处理电脑，Cookie 只在同源 HTTPS 下使用。每个浏览器会话只能查看自己的任务，最多保留一个任务。其他会话可以排队，处理电脑同时执行一个视频。成功或失败约 30 分钟后清理，支持手动删除。停止或重启后端会清空任务，请先保存成片。浏览器授权与视频分开保存，后端重启后仍有效。服务端只在 SQLite 中保存随机令牌的指纹、随机会话标识和过期时间。默认目录是 `RR_STORAGE/access`，可用 `RR_AUTH_DIR` 指定独立持久目录。Docker Compose 使用 `device_data` 卷。不要提交或分享授权数据库。更换家庭码并重启后端会让旧码签发的授权失效。此版本用于信任的家庭成员。对公众开放前需额外设计滥用防护、媒体处理隔离、队列和存储。

## 视频计数与访问日志

页面底部显示统计启用的月份和累计处理成功数。每个任务完成成片校验后计一次，含实际处理的灯塔示例。取消、失败、预览、下载和重复查询不会增加计数。同一视频重新处理成功会另计一次。计数在任务清理和服务重启后保留，不推算历史任务。公开的 `GET /api/stats` 仅返回起始时间和处理总数。

网页首次可见时向 `POST /api/visits` 发送一次无正文请求，刷新会再记一次。会话检查、定时查询、切换语言和切回标签页不增加访问量。处理电脑离线或浏览器拦截请求时会漏记。独立 IP 仅供估算，共用网络、移动网络和 VPN 都会影响统计。Worker 采用 Cloudflare 提供的 [连接 IP](https://developers.cloudflare.com/fundamentals/reference/http-headers/#cf-connecting-ip) 和 [国家或地区代码](https://developers.cloudflare.com/workers/runtime-apis/request/)，不要把后端端口直接暴露到公网。

私有日志位于 `RR_AUTH_DIR/usage.sqlite3`，和登录数据库分开。每条只保存时间、IP 和地区代码，明细保留 30 天，启动时及运行期间每小时清理一次。累计打开次数和处理成功数长期保留。请勿分享数据库或带有访客 IP 的截图。在线读取报表需要独立的管理员登录，家庭码无法读取这些数据。

Mac 双击 `deploy/mac-stats.command` 查看汇总，回车刷新，输入 `d` 查看逐条明细，`s` 返回汇总，`q` 退出。默认读取 `~/Library/Application Support/ReelRinse/jobs/access`。报告按电脑本地时间显示，提供近 24 小时、7 天和 30 天的打开次数、独立 IP 数及按地区统计。默认列出最近 30 条。以下命令可指定时间范围及条数，或在 Docker 中查看。

~~~sh
zsh deploy/mac-stats.command --days 7 --detail --limit 100
docker compose exec processor python -m backend.usage
~~~

### 管理员登录

管理页与工作台分别加载，管理页不会计入访问次数。默认关闭在线报表。需要时在处理电脑本机运行 `.venv/bin/python -m backend.admin`，Docker 使用 `docker compose exec processor python -m backend.admin`。路径规则与本地报表相同。请通过 HTTPS 访问管理页，妥善保管生成的 24 小时一次性设置码，首次用它设置独立密码。密码至少 12 个字符，不能使用家庭码。管理员凭据文件 `RR_AUTH_DIR/admin.secret` 仅保存加盐校验值和设置状态。管理登录有效期为 30 分钟，退出或重启处理服务会结束相应会话。忘记密码或设置码过期时，在本机为上述命令加上 `--reset` 生成新码，原密码和所有管理会话随即失效。

报表按最近 24 小时、7 天、30 天滚动统计，柱形图以一小时或 24 小时为一段。切换时段不会改变累计数。时间按查看设备的时区显示。按 IP 汇总时显示最后一次的地区，未知 IP 不计入独立 IP。列表默认遮挡地址，已登录管理员可点“显示 IP”查看。管理员数据只读，接口不提供下载视频、修改访问历史或管理其他设备的能力。

## 开发与测试

使用 Python 3.12、带 libx264 的 FFmpeg 和 ffprobe、Node.js 22.12 以上版本。以下命令在仓库根目录执行。为独立测试准备新的测试密钥和临时目录，不要复用正在运行的家庭服务的数据目录。

~~~sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-web.txt httpx
.venv/bin/python -m unittest test_clean backend.test_web
npm --prefix studio ci
npm --prefix studio run build
sandbox="$(mktemp -d)"
.venv/bin/python -c 'import secrets; print(secrets.token_hex(20))' > "$sandbox/family.secret"
RR_KEY_FILE="$sandbox/family.secret" RR_STORAGE="$sandbox/jobs" .venv/bin/python -m uvicorn backend.app:app --host 127.0.0.1 --port 3013 --no-access-log
~~~

打开 http://localhost:3013 查看本地页面。测试访问码在上一步的临时目录。处理服务只启动一个进程。生产环境使用 HTTPS。手机与电脑端分别测试“先用示例试试”、手动框选、播放和下载。

浏览器回归测试使用公开灯塔样片和模拟的接口，无需家庭码，也不会发送真实上传请求。安装前端依赖后，在仓库根目录执行以下命令。

~~~sh
(cd studio && npx playwright install webkit && npm test)
~~~

## 部署到 Cloudflare

1. 在处理机上运行服务，使用独立的用户目录和随机访问码。由登录用户的 LaunchAgent 或 Docker 管理进程。不要把凭据放进代码、前端资源或构建上下文。
2. 创建专属远程管理的 [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/)，只在一台处理机上运行连接器。使用 token-file 指定权限受限的凭据文件。
3. 创建 [Workers VPC HTTP 服务](https://developers.cloudflare.com/workers-vpc/configuration/vpc-services/)，目标为该隧道内 127.0.0.1 的 3003 端口。无需隧道的公网路由。
4. 复制 deploy/worker.example.jsonc 到仓库根目录的 wrangler.local.jsonc，修改自定义域名、Worker 名称与 VPC 服务 ID。构建 studio 后在根目录执行 wrangler deploy -c wrangler.local.jsonc。只会上传 Worker 及 studio/dist。
5. 检查 /api/session 返回未登录状态。选择灯塔示例，点击处理时验证家庭码，再下载并删除成片。部署后端时等待上一批任务结束再重启。

## 迁移

HP 的 Docker Desktop 部署和回退见 [迁移说明](deploy/HP.md)。Mac 可执行 zsh deploy/mac-service.command status 查看两个专用 LaunchAgent 是否已加载。使用 stop 或 start 切换。切换前先保存成片，确保另一台处理机的连接器已经停止。
