# 把处理服务从 Mac 转到 HP

现在网站由 Cloudflare 托管，视频处理和家庭登录由一台电脑负责。只在准备切换时使用此包。切换期间网站首页仍可访问，登录和上传会短暂中断。无需修改路由器、域名或 Worker。

1. HP 安装并启动 Docker Desktop，选择 Linux 容器。把此包解压至自己的本地用户目录，避开 OneDrive 等同步目录。端口 3003 需要空闲。
2. Mac 的 Finder 按 ⌘⇧G，前往 ~/Library/Application Support/ReelRinse/ 。用私人移动存储把 family.secret 和 tunnel.token 两个文件复制到 HP 解压目录下的 .private 文件夹，与 compose.yaml 同级。文件名保持不变。这两个文件分别控制家庭访问和隧道连接。不要发到聊天、公共网盘或 GitHub。
3. 如需启动后自动打开网页，可在 Windows 用户环境变量中设置 `REELRINSE_HOST`，值为自己的工作台域名，例如 `studio.example.org`。留空时请自行打开网页。在 HP 双击 Start-HP.cmd。使用完整源码时，启动和停止脚本在 deploy 目录下。先等待本机处理服务构建完成。看到是否已停用 Mac 的询问时，暂时停在这里。构建失败时 Mac 仍可正常使用。
4. 等现有任务结束并下载成片。Mac 上关闭两个专用服务，命令如下。关闭后即使重新登录 Mac 也不会自动连回。

   zsh ~/Projects/ReelRinse/deploy/mac-service.command stop

5. 在 HP 按 Y。等几秒后，打开自己的工作台网址，点“先用示例试试”，点击上传时输入原家庭访问码，检查上传、预览和下载。以后保持 Docker Desktop 在登录时启动，HP 需要开机、联网、保持唤醒。
6. 若要切回 Mac，先在 HP 双击 Stop-HP.cmd，确认容器已停止，再在 Mac 执行下方命令。

   zsh ~/Projects/ReelRinse/deploy/mac-service.command start

两台机器同时连接会令登录和任务随机落到不同电脑。处理目录、任务和登录会话均不迁移。该安装包仅包含处理服务及启动脚本，网页继续通过原有 Cloudflare 域名提供。此包未在 HP 实机测试。
