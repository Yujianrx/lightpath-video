# 发布队列

先核对素材、授权与接收方。登记只写本机队列。每个任务都需要一次明确确认，到期后才能发送。默认没有平台连接、后台进程或外发行为。

## 先在本地交付

```powershell
$studio = 'scripts/studio.py'
python $studio publish work/episode --target-dir work/delivery
python $studio publish work/episode --status
```

检查输出中的目标、文件名、大小和校验值，记下任务编号。只有准备交付后，才把 `JOB` 换成对应编号执行下一步。

```powershell
python $studio publish work/episode --confirm JOB
python $studio publish work/episode --status JOB
```

未预约的任务立即执行。成功后在 `work/delivery/JOB/` 查看文件。`delivered` 表示本地交付完成。

## 选择文件

默认从工程的 `render/` 读取视频以及存在的字幕和两种封面。简介可能包含内部说明和资料来源，默认不发送。核对内容后可用 `--include video,captions,landscape,portrait,description` 明确加入简介。用 `--publish-dir work/episode/portrait/render` 更改素材目录，或用 `--include video,captions,portrait` 只选需要的素材。指定项缺失会停止登记。

| 选项 | 文件 |
| --- | --- |
| video | episode.mp4，必需 |
| captions | captions.srt |
| landscape | covers/landscape.png |
| portrait | covers/portrait.png |
| description | description.md，仅显式指定时发送 |

工程、配音候选、模型和队列不在素材清单中。登记时，如果目录内有 `edition.json`，每个选中文件都要与其中记录的相对路径和 SHA-256 一致。封面也须对应本次交付。缺失记录或校验失败时，请先执行 `python scripts/studio.py deliver work/episode`。没有交付记录的第三方目录仍可登记。

发送前重新核对交付记录，再复制选中的文件，逐项比对大小和 SHA-256，最后从该副本发送。删除已登记的交付记录、变更素材或更换接收地址都会阻止发送。需要交付新版本时，取消旧任务，重新登记和确认。

## HTTP 接收端与预约

仅对接实现下述协议的接收端。通过本机的安全环境配置设置 `LIGHTPATH_PUBLISH_URL` 和可选的 `LIGHTPATH_PUBLISH_TOKEN`，命令中只填写变量名。地址使用 HTTPS，本机模拟可用 HTTP 回环地址。认证信息请放在令牌中，避免将密钥写入主机名或目录名。

```powershell
python $studio publish work/episode --endpoint-env LIGHTPATH_PUBLISH_URL --token-env LIGHTPATH_PUBLISH_TOKEN --at 2027-01-02T09:00:00+08:00 --retries 2
python $studio publish work/episode --confirm JOB
python $studio publish work/episode --watch 30
```

预约时间须含时区，状态显示 UTC。确认未来任务会进入 `queued`。保持前台轮询，或让已有的系统调度器按需执行 `python $studio publish work/episode --run-due`。停止轮询不会取消任务，下次扫描时会处理逾期任务。仅在自己管理的本地工程运行队列，交付时排除 `.publish/`。不要运行他人提供的队列文件。

- 接收端使用 POST 和 multipart/form-data。首项 `manifest` 为 application/json，包含 `schema`（lightpath.publish.v1）、`idempotency_key` 以及 `files` 数组。每个文件条目含 `field`、`name`、`type`、`size`、`sha256`，后续文件字段名与上表选项一致。
- 请求头 `Idempotency-Key` 与任务编号一致，设置令牌后另附 `Authorization: Bearer …`。接收方需按任务编号去重，尤其在收到文件却未能回传响应的情况下。相同接收地址与同一批文件重复登记会返回原任务。
- HTTP 2xx 记为 `accepted`，表示接收端已受理。平台实际发布状态请在接收端核对。不会跟随重定向，也不记录响应正文。队列保存地址指纹、站点来源和环境变量名，不保存令牌及完整 URL。
- 临时连接错误和 HTTP 408、425、429、5xx 会按 30 秒、60 秒起的指数间隔重试，最长间隔一小时。默认最多追加两次。轮询或再次执行 `--run-due` 才会触发重试。
- `--cancel JOB` 取消尚未交付的待确认、排队或失败任务，无法撤回已发出的请求。失败或进程中断后，先核对接收方记录，再用 `--retry JOB` 手动重试，沿用原任务编号。终端进程异常中断可能保留 `sending` 状态，仍在发送的任务有进程锁保护。
