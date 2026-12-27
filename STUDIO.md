# ReelRinse 家庭工作台

工作台支持 MP4、MOV 和 M4V 短片，上传上限 50,000,000 字节，时长上限 60 秒。选好素材后先在本地预览，点击上传按钮才会发送视频。如果手机无法读取画面，工作台会先在本机重试。仍无法预览时，可对 9∶16 竖屏视频选择“跳过预览，上传并自动处理”。此方式保留片尾，后台仍检查格式、时长和尺寸。9∶16 竖屏可以使用 profiles/portrait.json 对应的 TikTok 双位置模板。水印固定时可以用手指框选一块区域，最多占画面 20%。自动检测可能漏检或误判。复杂背景、脸部或文字上可能有模糊痕迹，建议保存前播放确认。

默认保留片尾。勾选剪片尾后，仅在结尾检测到匹配模板的片尾时才剪短。导出 SDR、H.264、MP4，保留首条音轨并编码为 AAC。上限为 1080p、30 fps，支持手机旋转标记。HDR 输入会提示先转 SDR。iPhone 可先点“准备分享或存到相册”，再打开系统分享菜单。

## 运行方式

静态页面由 Cloudflare Workers Static Assets 提供。浏览器只访问同域的 /api 接口，Worker 经私有 VPC 服务和独立的 Cloudflare Tunnel 转到处理电脑 127.0.0.1 的 3003 端口。无需开放入站端口。上传和下载都经过 Cloudflare，应用不写 R2，不使用第三方 AI。Mac 需要登录用户、开机、联网、保持唤醒。合盖休眠时处理会暂停，页面仍能加载，可能提示电脑离线。

使用高熵小写家庭码。访问码保存在处理电脑，Cookie 只在同源 HTTPS 下使用。每个浏览器会话只能查看自己的任务，最多保留一个任务。其他会话可以排队，处理电脑同时执行一个视频。成功或失败约 30 分钟后清理，支持手动删除。停止或重启后端会清空任务和登录会话。请先保存成片。此版本用于信任的家庭成员。对公众开放前需额外设计滥用防护、媒体处理隔离、队列和存储。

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

## 部署到 Cloudflare

1. 在处理机上运行服务，使用独立的用户目录和随机访问码。由登录用户的 LaunchAgent 或 Docker 管理进程。不要把凭据放进代码、前端资源或构建上下文。
2. 创建专属远程管理的 [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/)，只在一台处理机上运行连接器。使用 token-file 指定权限受限的凭据文件。
3. 创建 [Workers VPC HTTP 服务](https://developers.cloudflare.com/workers-vpc/configuration/vpc-services/)，目标为该隧道内 127.0.0.1 的 3003 端口。无需隧道的公网路由。
4. 复制 deploy/worker.example.jsonc 到仓库根目录的 wrangler.local.jsonc，修改自定义域名、Worker 名称与 VPC 服务 ID。构建 studio 后在根目录执行 wrangler deploy -c wrangler.local.jsonc。只会上传 Worker 及 studio/dist。
5. 检查 /api/session 返回未登录状态。登录后用灯塔样片完成一次处理、下载并删除。部署后端时等待上一批任务结束再重启。

## 迁移

HP 的 Docker Desktop 部署和回退见 [迁移说明](deploy/HP.md)。Mac 可执行 zsh deploy/mac-service.command status 查看两个专用 LaunchAgent 是否已加载。使用 stop 或 start 切换。切换前先保存成片，确保另一台处理机的连接器已经停止。
