import { useState, useRef, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowRight,
  ArrowUpFromLine,
  ArrowLeft,
  ArrowUpRight,
  Eye,
  EyeOff,
  LockKeyhole,
  ShieldCheck,
  KeyRound,
  LogOut,
  ChevronLeft,
  ChevronRight,
  Film,
  Scan,
  ScanLine,
  Download,
  Check,
  Share,
  Trash2,
  LoaderCircle,
  RefreshCw,
  X,
  Clock3,
  Play,
  Scissors,
  Languages,
} from "lucide-react";
import { AccessDialog } from "./AccessDialog";
import { Editor, type Translator, type Rect, type Info } from "./Editor";
import mark from "../../docs/assets/mark.svg";
import example from "../../docs/assets/lighthouse.mp4";
import "./style.css";

type Job = {
  id: string;
  stage: string;
  progress: number;
  error?: string;
  size: number;
  duration: number;
  trimmed: number;
  expires: number;
  width: number;
  height: number;
};
const header = { "X-ReelRinse": "1" };
async function api(path: string, method = "GET", body?: string) {
  const req = await fetch("/api/" + path, {
    method,
    headers: header,
    body,
    signal: AbortSignal.timeout(15000),
  }).catch(() => null);
  if (!req) throw Error("offline");
  const data = await req.json().catch(() => ({ detail: "offline" }));
  if (!req.ok || data.detail)
    throw Error(typeof data.detail === "string" ? data.detail : "process");
  return data;
}
function msg(err: string, t: Translator) {
  const map: Record<string, string> = {
    code: t(
      "访问码不对，请再试一次。",
      "Check your access code and try again.",
    ),
    auth: t(
      "授权已过期，上传时请重新验证。",
      "Access expired. Verify again on upload.",
    ),
    cookie: t(
      "请允许此网站使用 Cookie，再试一次。",
      "Allow cookies for this site, then try again.",
    ),
    slow: t(
      "尝试次数过多，请 5 分钟后再试。",
      "Too many attempts. Try again in 5 minutes.",
    ),
    offline: t(
      "暂时连不上处理电脑，请确认电脑已唤醒、网络正常。",
      "Cannot reach the processing computer. Check its connection and wake it if asleep.",
    ),
    origin: t("请刷新页面，再试一次。", "Reload this page and try again."),
    format: t(
      "无法读取这个视频。请换用 H.264 或 HEVC 编码的 MP4、MOV 文件。",
      "Use an MP4 or MOV file with H.264 or HEVC video.",
    ),
    read: t(
      "手机没有读到文件。请将视频存到“文件”后重新选择。",
      "Save the video to Files, then choose it again.",
    ),
    size: t("请选择 50 MB 以内的视频。", "Choose a video up to 50 MB."),
    duration: t(
      "请先把视频剪到 60 秒以内。",
      "Please trim the clip to 60 seconds or less.",
    ),
    dimensions: t("仅支持 4K 以内的视频。", "Choose a video up to 4K."),
    hdr: t(
      "暂不支持 HDR，请导出 SDR 视频再试。",
      "Export an SDR clip first. HDR is not supported yet.",
    ),
    rate: t("请选择 120 fps 以内的视频。", "Select a video up to 120 fps."),
    manual: t(
      "没有识别到匹配的水印，请手动框选。",
      "No matching watermark found. Select the area manually.",
    ),
    box: t(
      "请框紧水印，选区最多占画面的 20%。",
      "Draw a tighter box covering up to 20% of the frame.",
    ),
    busy: t(
      "处理队列已满，请稍后重试。",
      "The queue is full. Try again shortly.",
    ),
    expired: t(
      "文件已过期或已删除，请重新选择视频。",
      "This file expired or was deleted. Choose a clip again.",
    ),
    process: t(
      "处理没有完成，请换一个视频再试。",
      "Processing failed. Please try another clip.",
    ),
    share: t(
      "请下载视频，再从文件中分享。",
      "Download the clip first and share it from Files.",
    ),
  };
  return map[err] || map.process;
}
const mb = (n: number) => (n / 1e6).toFixed(1) + " MB";

function ProcessedCount({ en, done }: { en: boolean; done: boolean }) {
  const [stats, setStats] = useState<{
    since: number;
    processed: number;
  } | null>(null);
  useEffect(() => {
    let stale = false;
    async function refresh() {
      if (document.hidden) return;
      try {
        const data = await api("stats");
        if (
          !stale &&
          Number.isSafeInteger(data.processed) &&
          data.processed >= 0 &&
          Number.isSafeInteger(data.since) &&
          data.since > 0
        ) {
          setStats(data);
        }
      } catch {
        // The counter is optional. Never interrupt editing or show a fake zero.
      }
    }
    void refresh();
    const timer = window.setInterval(refresh, 60000);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      stale = true;
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [done]);
  if (!stats) return null;
  const since = new Date(stats.since * 1000).toLocaleDateString(
    en ? "en-US" : "zh-CN",
    {
      year: "numeric",
      month: "short",
      timeZone: "UTC",
    },
  );
  const count = stats.processed.toLocaleString(en ? "en-US" : "zh-CN");
  return (
    <p className="processed-count">
      {en ? (
        <>
          <strong>{count}</strong> {stats.processed === 1 ? "video" : "videos"}{" "}
          processed since {since}
        </>
      ) : (
        <>
          自 {since} 起，已处理 <strong>{count}</strong> 个视频
        </>
      )}
    </p>
  );
}

function Compare({ t }: { t: Translator }) {
  const [split, setSplit] = useState(45);
  return (
    <div className="compare">
      <div
        className="before"
        style={{ clipPath: `inset(0 ${100 - split}% 0 0)` }}
      />
      {split > 0 && split < 100 && (
        <div className="handle" style={{ left: split + "%" }}>
          <div>
            <ChevronLeft />
            <ChevronRight />
          </div>
        </div>
      )}
      <input
        aria-label={t("拖动对比效果", "Slide to compare")}
        aria-valuetext={t(`原片 ${split}%`, `${split}% original`)}
        type="range"
        min="0"
        max="100"
        value={split}
        onChange={(e) => setSplit(e.target.valueAsNumber)}
      />
      <button
        type="button"
        className="stamp"
        aria-pressed={split === 100}
        onClick={() => setSplit(100)}
      >
        {t("原片", "Before")}
      </button>
      <button
        type="button"
        className="stamp after"
        aria-pressed={split === 0}
        onClick={() => setSplit(0)}
      >
        {t("处理后", "After")}
      </button>
    </div>
  );
}

function App() {
  const [en, lang] = useState(localStorage.rrLang === "en");
  const t: Translator = (cn, english) => (en ? english : cn);
  const [session, auth] = useState<"loading" | "guest" | "in">("loading");
  const [offline, setOffline] = useState(false);
  const [error, setError] = useState("");
  // null means no pending upload. true is the explicit skip-preview action.
  const [pending, promptAccess] = useState<boolean | null>(null);
  const [accessError, showAccessError] = useState("");
  const [checking, setChecking] = useState(false);
  const verifying = useRef(false);
  const activity = useRef(0);
  const authVersion = useRef(0);
  const [loading, wait] = useState(false);
  const [f, file] = useState<File | null>(null);
  const [url, src] = useState("");
  const [preview, previewState] = useState<
    "initial" | "retry" | "ready" | "failed"
  >("initial");
  // Ignore stale media events and file reads after switching clips.
  const currentURL = useRef("");
  const retrying = useRef(false);
  function setSource(next: string) {
    currentURL.current = next;
    src(next);
  }
  const [info, meta] = useState<Info | null>(null);
  const [box, select] = useState<Rect | null>(null);
  const [manual, mode] = useState(true);
  const [trim, cut] = useState(false);
  const [drag, over] = useState(false);
  const [job, result] = useState<Job | null>(null);
  const [percent, upload] = useState<number | null>(null);
  const [now, tick] = useState(Date.now());
  const [shareFile, prepare] = useState<File | null>(null);
  const xhr = useRef<XMLHttpRequest | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const forceManual = useRef(false);
  const uploadId = useRef("");
  const done = job?.stage === "done",
    failed = job?.stage === "failed";
  const active = !!job && !done && !failed;
  useEffect(() => {
    // Log one visible page load, independent of sessions, jobs and stats polling.
    function opened() {
      if (document.hidden) return;
      document.removeEventListener("visibilitychange", opened);
      void fetch("/api/visits", {
        method: "POST",
        headers: header,
        credentials: "omit",
        keepalive: true,
      }).catch(() => {});
    }
    document.addEventListener("visibilitychange", opened);
    opened();
    return () => document.removeEventListener("visibilitychange", opened);
  }, []);
  const path = job ? "jobs/" + job.id : "";
  const output = "/api/" + path + "/file";
  function reset(keepPicker = false) {
    activity.current++;
    promptAccess(null);
    showAccessError("");
    forceManual.current = false;
    result(null);
    file(null);
    setSource("");
    previewState("initial");
    retrying.current = false;
    if (input.current && !keepPicker) input.current.value = "";
    select(null);
    meta(null);
    cut(false);
    mode(true);
    setError("");
    upload(null);
    prepare(null);
  }
  function fault(e: unknown) {
    const text = e instanceof Error ? e.message : "offline";
    if (text === "auth") {
      authVersion.current++;
      auth("guest");
      result(null);
      prepare(null);
    }
    if (text === "expired") reset();
    setOffline(text === "offline");
    setError(text);
  }
  // Initial session lookup never gates the picker. Ignore a late task
  // restore if the visitor has already started editing a different clip.
  useEffect(() => {
    let stale = false;
    const initial = activity.current;
    const version = authVersion.current;
    async function restore() {
      try {
        const data = await api("session");
        if (stale || verifying.current || version !== authVersion.current)
          return;
        auth(data.authenticated ? "in" : "guest");
        if (data.authenticated && initial === activity.current) {
          const jobs = await api("jobs");
          if (!stale && initial === activity.current && jobs[0])
            result(jobs[0]);
        }
      } catch (e) {
        if (stale || verifying.current || version !== authVersion.current)
          return;
        auth("guest");
        setOffline(!(e instanceof Error && e.message === "auth"));
      }
    }
    void restore();
    return () => {
      stale = true;
    };
  }, []);
  useEffect(() => {
    document.documentElement.lang = en ? "en" : "zh-Hans";
    document.title = en
      ? "ReelRinse · Video watermark remover"
      : "ReelRinse · 视频去水印";
    localStorage.rrLang = en ? "en" : "zh";
  }, [en]);
  useEffect(
    () => () => {
      if (url) URL.revokeObjectURL(url);
    },
    [url],
  );
  useEffect(() => {
    if (
      !f ||
      job ||
      percent !== null ||
      !url ||
      preview === "ready" ||
      preview === "failed"
    )
      return;
    // Some file providers never dispatch an error or loadedmetadata.
    const id = window.setTimeout(() => void recoverPreview(), 10000);
    return () => window.clearTimeout(id);
  }, [url, preview, f, job, percent]);
  useEffect(() => {
    if (!active) return;
    let stale = false,
      timer: number;
    async function poll() {
      try {
        const next = await api(path);
        if (stale) return;
        result(next);
        setOffline(false);
        setError("");
        if (next.stage === "failed" && next.error === "manual") mode(true);
      } catch (e) {
        if (!stale) fault(e);
      }
      if (!stale) timer = window.setTimeout(poll, offline ? 4500 : 1250);
    }
    timer = window.setTimeout(poll, 900);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
  }, [path, active, offline]);
  useEffect(() => {
    if (!job?.expires) return;
    const expires = job.expires;
    function clock() {
      tick(Date.now());
      if (Date.now() >= expires * 1000) {
        result(null);
        setError("expired");
        prepare(null);
        forceManual.current = manual;
      }
    }
    clock();
    const timer = setInterval(clock, 5000);
    return () => clearInterval(timer);
  }, [job?.expires]);
  function askForCode(skipPreview: boolean) {
    showAccessError("");
    auth("guest");
    promptAccess(skipPreview);
  }
  async function login(code: string, remember: boolean) {
    if (pending === null || verifying.current) return;
    const skip = pending;
    authVersion.current++;
    verifying.current = true;
    setChecking(true);
    showAccessError("");
    try {
      await api("session?remember=" + remember, "POST", code);
      const state = await api("session");
      if (!state.authenticated) throw Error("cookie");
      auth("in");
      setOffline(false);
      promptAccess(null);
      sendClip(skip);
    } catch (err) {
      const detail = err instanceof Error ? err.message : "offline";
      showAccessError(detail);
      setOffline(detail === "offline");
    } finally {
      verifying.current = false;
      setChecking(false);
    }
  }
  async function leave() {
    if (verifying.current || loading || job || xhr.current) return;
    activity.current++;
    authVersion.current++;
    wait(true);
    try {
      await api("session", "DELETE");
      auth("guest");
      setError("");
      setOffline(false);
    } catch (e) {
      fault(e);
    } finally {
      wait(false);
    }
  }
  async function discard(again = false) {
    if (xhr.current) {
      await cancelUpload();
      return;
    }
    try {
      if (job) await api(path, "DELETE");
      if (again && f) {
        forceManual.current = manual || job?.error === "manual";
        if (preview === "failed") retryPreview();
        result(null);
        setError("");
        prepare(null);
      } else reset();
    } catch (e) {
      fault(e);
    }
  }
  function choose(v: File, sample = false) {
    reset(true);
    if (
      !v.size ||
      (!/\.(mp4|mov|m4v)$/i.test(v.name) &&
        !["video/mp4", "video/quicktime"].includes(v.type))
    ) {
      setError("format");
      return;
    }
    if (v.size > 50_000_000) {
      setError("size");
      return;
    }
    file(v);
    setSource(URL.createObjectURL(v));
    if (sample) select([272 / 1152, 116 / 720, 214 / 1152, 44 / 720]);
  }
  async function recoverPreview() {
    if (
      !f ||
      !url ||
      currentURL.current !== url ||
      retrying.current ||
      preview === "failed"
    )
      return;
    if (error === "duration") return;
    if (preview === "retry" || preview === "ready") {
      previewState("failed");
      return;
    }
    retrying.current = true;
    previewState("retry");
    let timer: number | undefined;
    try {
      const bytes = await Promise.race([
        f.arrayBuffer(),
        new Promise<never>((_, reject) => {
          timer = window.setTimeout(reject, 8000);
        }),
      ]);
      if (currentURL.current !== url) return;
      if (bytes.byteLength !== f.size) throw Error("read");
      // Recreate a self-contained media source without the picker MIME type.
      const copy = new File([bytes], f.name, {
        type: "video/mp4",
        lastModified: f.lastModified,
      });
      retrying.current = false;
      file(copy);
      setSource(URL.createObjectURL(copy));
    } catch {
      if (currentURL.current === url) {
        retrying.current = false;
        previewState("failed");
      }
    } finally {
      window.clearTimeout(timer);
    }
  }
  function retryPreview() {
    if (!f) return;
    setError("");
    meta(null);
    previewState("initial");
    retrying.current = false;
    setSource(URL.createObjectURL(f));
  }
  function report(m: Info) {
    if (currentURL.current !== url || retrying.current) return;
    if (!m.w || !m.h || !Number.isFinite(m.seconds) || m.seconds <= 0) {
      void recoverPreview();
      return;
    }
    previewState("ready");
    if (m.seconds > 60.05) {
      meta(null);
      setError("duration");
      return;
    }
    meta(m);
    mode(forceManual.current || Math.abs(m.w / m.h - 9 / 16) > 0.025);
  }
  async function demo() {
    wait(true);
    try {
      const initial = activity.current;
      const res = await fetch(example);
      if (!res.ok) throw Error("offline");
      const clip = await res.blob();
      if (activity.current === initial)
        choose(new File([clip], "Lighthouse.mp4", { type: "video/mp4" }), true);
    } catch (e) {
      fault(e);
    } finally {
      wait(false);
    }
  }
  async function cancelUpload() {
    if (!xhr.current) return;
    wait(true);
    const cancelled = uploadId.current;
    xhr.current.abort();
    await new Promise((r) => setTimeout(r, 350));
    try {
      const pending = await api("jobs");
      if (pending[0]?.upload === cancelled)
        await api("jobs/" + pending[0].id, "DELETE");
    } catch (e) {
      if ((e as Error).message !== "expired") fault(e);
    } finally {
      wait(false);
    }
  }
  async function start(skipPreview = false) {
    if (!f || xhr.current || loading || verifying.current || pending !== null)
      return;
    if (skipPreview ? preview !== "failed" : !info || !valid) return;
    setError("");
    authVersion.current++;
    // Check expiry before sending any video bytes. A stale tab might have
    // been signed out in a different window.
    const attempt = ++activity.current;
    document.querySelector<HTMLVideoElement>(".viewer video")?.pause();
    verifying.current = true;
    setChecking(true);
    try {
      const state = await api("session");
      if (activity.current !== attempt) return;
      setOffline(false);
      if (!state.authenticated) {
        askForCode(skipPreview);
        return;
      }
      auth("in");
      sendClip(skipPreview);
    } catch (e) {
      if (activity.current === attempt) fault(e);
    } finally {
      verifying.current = false;
      setChecking(false);
    }
  }
  function sendClip(skipPreview: boolean) {
    if (!f || xhr.current || currentURL.current !== url) return;
    setError("");
    upload(0);
    const req = (xhr.current = new XMLHttpRequest());
    const params = new URLSearchParams({
      mode: !skipPreview && manual ? "box" : "auto",
      trim: String(!skipPreview && trim),
    });
    if (!skipPreview && manual && box) params.set("box", box.join(","));
    req.open("POST", "/api/jobs?" + params);
    req.setRequestHeader("X-ReelRinse", "1");
    uploadId.current = crypto.randomUUID();
    req.setRequestHeader("X-RR-Upload", uploadId.current);
    req.responseType = "json";
    req.timeout = 245000;
    req.upload.onprogress = (e) => {
      if (e.lengthComputable) upload(Math.floor((e.loaded / e.total) * 100));
    };
    req.onload = () => {
      if (req.status === 202 && req.response?.id) {
        result(req.response);
        setOffline(false);
      } else if (req.status === 401) {
        forceManual.current = manual;
        askForCode(skipPreview);
      } else if (req.status === 409) {
        api("jobs")
          .then((jobs) => {
            if (jobs[0]) {
              file(null);
              setSource("");
              result(jobs[0]);
            } else setError("busy");
          })
          .catch(fault);
      } else fault(Error(req.response?.detail || "offline"));
    };
    req.onerror = req.ontimeout = () => fault(Error("offline"));
    req.onloadend = () => {
      xhr.current = null;
      upload(null);
    };
    try {
      req.send(f);
    } catch {
      xhr.current = null;
      upload(null);
      setError("read");
    }
  }
  async function share() {
    if (shareFile) {
      try {
        await navigator.share({ files: [shareFile] });
      } catch (e) {
        if ((e as Error).name !== "AbortError") setError("share");
      }
      return;
    }
    wait(true);
    try {
      const res = await fetch(output);
      if (!res.ok) throw Error("share");
      const v = new File([await res.blob()], "ReelRinse.mp4", {
        type: "video/mp4",
      });
      if (!navigator.canShare?.({ files: [v] })) throw Error("share");
      prepare(v);
    } catch (e) {
      fault(e);
    } finally {
      wait(false);
    }
  }
  const stages: Record<string, string> = {
    uploading: t("正在上传", "Uploading"),
    queued: t("正在排队", "In queue"),
    checking: t("检查视频", "Checking video"),
    preparing: t("准备视频", "Preparing clip"),
    detecting: t("定位水印", "Locating marks"),
    repairing: t("修复画面", "Repairing frames"),
    verifying: t("检查成片", "Checking output"),
    verified: t("正在打包", "Finishing up"),
  };
  const problem = error || job?.error || "";
  const warn = problem ? <div role="alert">{msg(problem, t)}</div> : null;
  const loadingIcon = <LoaderCircle className="spin" />;
  const logged = session === "in";
  const tooBig = box && box[2] * box[3] > 0.2;
  const canAuto = info && Math.abs(info.w / info.h - 9 / 16) <= 0.025;
  const valid =
    !!info &&
    (!manual ||
      (box && !tooBig && box[2] * info.w >= 4 && box[3] * info.h >= 4));
  const content = () => {
    if (active || percent !== null) {
      const p = percent ?? job?.progress ?? 0;
      return (
        <section className="card progress">
          <div className="tile">{loadingIcon}</div>
          <h2>{percent !== null ? stages.uploading : stages[job!.stage]}</h2>
          <strong>{p}%</strong>
          <progress value={p} max={100} />
          <p>
            {percent !== null
              ? t(
                  "上传完成前，请保持本页打开。",
                  "Keep this page open until upload finishes.",
                )
              : t(
                  "处理完成后，可以在这个浏览器查看和下载。",
                  "Return in this browser to see and download your result.",
                )}
          </p>
          {warn}
          <button className="link center" onClick={() => discard()}>
            <X />
            {t("取消任务", "Cancel task")}
          </button>
        </section>
      );
    }
    if (done && job)
      return (
        <div className="desk">
          <div className="workspace">
            <video
              className="output"
              src={output + "?preview=1#t=0.001"}
              playsInline
              controls
              preload="metadata"
            />
          </div>
          <section className="card panel">
            <div className="tile good">
              <Check />
            </div>
            <h2>{t("处理完成", "Your clip is ready")}</h2>
            <p>
              {job.width} × {job.height} · {job.duration} s · {mb(job.size)}
            </p>
            <p>
              {job.trimmed
                ? t("已剪掉片尾 ", "Trimmed ") +
                  job.trimmed +
                  t(" 秒", " s from the end")
                : t("已保留片尾", "Ending preserved")}
            </p>
            <a className="cta" href={output} download>
              <Download />
              {t("下载视频", "Download MP4")}
            </a>
            {typeof navigator.share === "function" && (
              <button
                className="outline full"
                onClick={share}
                disabled={loading}
              >
                {loading ? loadingIcon : <Share />}
                {shareFile
                  ? t("打开分享菜单", "Open share sheet")
                  : t("准备分享或存到相册", "Prepare to share or save")}
              </button>
            )}
            <div className="hint">
              <Clock3 />
              {Math.max(1, Math.ceil((job.expires - now / 1000) / 60))}
              {t(" 分钟后自动删除", " min until deletion")}
            </div>
            {warn}
            <button className="link center" onClick={() => discard()}>
              <Trash2 />
              {t("删除成片，继续处理", "Delete result and start over")}
            </button>
          </section>
        </div>
      );
    if (failed)
      return (
        <section className="card progress">
          <h2>{t("需要调整一下", "Try a different selection")}</h2>
          {warn}
          <button className="cta" onClick={() => discard(true)}>
            <ArrowLeft />
            {f
              ? t("返回调整", "Back to editor")
              : t("重新选择视频", "Choose another clip")}
          </button>
        </section>
      );
    if (!f)
      return (
        <section className="start">
          <div className="kicker">
            <span /> {t("视频去水印", "Video watermark remover")}
          </div>
          <h1>
            {t("留住画面，", "Keep the scene. ")}
            <em>{t("去掉水印。", "Lose the mark.")}</em>
          </h1>
          <div className="card grid">
            <div
              className={"drop" + (drag ? " over" : "")}
              onDragOver={(e) => {
                e.preventDefault();
                over(true);
              }}
              onDragLeave={() => over(false)}
              onDrop={(e) => {
                e.preventDefault();
                over(false);
                if (e.dataTransfer.files[0]) choose(e.dataTransfer.files[0]);
              }}
            >
              <div className="tile">
                <ArrowUpFromLine />
              </div>
              <button
                className="cta"
                onClick={() => {
                  if (input.current) {
                    input.current.value = "";
                    input.current.click();
                  }
                }}
              >
                <Film />
                {t("选择视频", "Select video")}
              </button>
              <p>{t("也可以拖放到这里", "Or drop your clip here")}</p>
              <div className="sub">
                MP4 / MOV · 50 MB · {t("最长 60 秒", "60 s max")}
              </div>
            </div>
            <div className="sample">
              <Compare t={t} />
              <button
                className="outline full"
                onClick={demo}
                disabled={loading}
              >
                {loading ? loadingIcon : <Play />}
                {t("先用示例试试", "Try a sample clip")}
                <ArrowUpRight />
              </button>
            </div>
          </div>
          {warn}
          <div className="hint">
            <ShieldCheck />
            {logged
              ? t(
                  "点击上传后才会发送视频，成片保留 30 分钟。",
                  "Results are available for 30 minutes after processing.",
                )
              : t(
                  "可直接预览和框选，首次上传需家庭访问码。",
                  "Preview and select an area now. Your first upload needs a family code.",
                )}
          </div>
        </section>
      );
    if (preview === "failed")
      return (
        <section className="card progress fallback">
          <div className="tile">
            <Film />
          </div>
          <h2>{t("手机暂时无法预览", "Preview unavailable")}</h2>
          <div className="filename">
            {f.name} · {mb(f.size)}
          </div>
          <p>
            {t(
              "如果是 9∶16 的 TikTok 竖屏视频，可以直接上传到处理电脑，自动识别水印并保留片尾。",
              "For a 9:16 TikTok video, upload it to the processing computer for automatic detection. The ending will be kept.",
            )}
          </p>
          {warn}
          <button
            className="cta"
            disabled={loading || checking}
            onClick={() => start(true)}
          >
            <ArrowUpFromLine />
            {t("跳过预览，上传并自动处理", "Skip preview & upload")}
          </button>
          <button
            className="outline full"
            onClick={retryPreview}
            disabled={loading || checking}
          >
            <RefreshCw />
            {t("重新预览", "Retry preview")}
          </button>
          <button className="back link center" onClick={() => reset()}>
            <ArrowLeft />
            {t("更换视频", "Change video")}
          </button>
        </section>
      );
    return (
      <div className="desk">
        <div className="workspace">
          <button className="back" onClick={() => reset()}>
            <ArrowLeft />
            {t("更换视频", "Change video")}
          </button>
          <Editor
            key={url}
            url={url}
            t={t}
            box={box}
            update={select}
            manual={manual}
            onInfo={report}
            onFail={recoverPreview}
          />
          <p className="caption">
            <span className="clipname">{f.name}</span>
            {info && (
              <span>
                {info.w} × {info.h} · {info.seconds.toFixed(1)} s ·{" "}
              </span>
            )}
            {mb(f.size)}
          </p>
        </div>
        <section className="card panel">
          <h2>{t("去除水印", "Remove watermark")}</h2>
          {preview !== "ready" ? (
            <p className="preview-status" role="status">
              {loadingIcon}
              {preview === "retry"
                ? t("正在重新读取视频…", "Retrying preview…")
                : t("正在读取视频…", "Opening video…")}
            </p>
          ) : (
            <>
              <div className="seg">
                <button
                  className={manual ? "on" : ""}
                  onClick={() => mode(true)}
                >
                  <Scan />
                  {t("手动框选", "Manual")}
                </button>
                <button
                  className={!manual ? "on" : ""}
                  disabled={!canAuto}
                  onClick={() => mode(false)}
                >
                  <ScanLine />
                  {t("自动识别", "Auto")}
                </button>
              </div>
              {manual ? (
                <>
                  <p>
                    {t(
                      "在画面上拖动，框住固定水印。拖动边角调整大小。",
                      "Draw around a fixed watermark. Drag a corner to resize.",
                    )}
                  </p>
                  <div className="row">
                    <span>
                      {box && info
                        ? Math.round(box[2] * info.w) +
                          " × " +
                          Math.round(box[3] * info.h) +
                          " px"
                        : t("尚未框选", "No selection")}
                    </span>
                    <button
                      className="link"
                      disabled={!box}
                      onClick={() => select(null)}
                    >
                      {t("清除选区", "Clear")}
                    </button>
                  </div>
                  {tooBig && <div role="alert">{msg("box", t)}</div>}
                  {!canAuto && (
                    <p className="sub">
                      {t(
                        "自动识别仅适用于 9∶16 竖屏。",
                        "Auto is available for 9:16 portrait video.",
                      )}
                    </p>
                  )}
                </>
              ) : (
                <p>
                  {t(
                    "适用于水印在左侧中部和右下角交替出现的 TikTok 竖屏视频。",
                    "For portrait TikTok clips with a mark that moves between mid-left and lower right.",
                  )}
                </p>
              )}
              {canAuto && (
                <label className="cut">
                  <Scissors />
                  {t("剪掉识别到的 TikTok 片尾", "Trim detected TikTok outro")}
                  <input
                    type="checkbox"
                    checked={trim}
                    onChange={(e) => cut(e.target.checked)}
                  />
                </label>
              )}
            </>
          )}
          {warn}
          <button
            className="cta"
            onClick={() => start()}
            disabled={!valid || loading || checking || preview !== "ready"}
          >
            {checking && pending === null ? (
              <>
                {loadingIcon}
                {t("正在连接…", "Connecting…")}
              </>
            ) : (
              <>
                {t("上传并处理", "Upload & process")}
                <ArrowRight />
              </>
            )}
          </button>
          <div className="hint">
            MP4 · {t("最高 1080p", "Up to 1080p")} · 30 fps
          </div>
        </section>
      </div>
    );
  };
  return (
    <div className="shell">
      <header>
        <div className="brand">
          <img src={mark} alt="" />
          ReelRinse
        </div>
        <div className="nav">
          <span className={offline ? "offline" : "online"}>
            <i />
            {offline
              ? t("电脑离线", "Offline")
              : session === "loading"
                ? t("连接中", "Connecting")
                : t("服务在线", "Online")}
          </span>
          <button onClick={() => lang(!en)}>
            <Languages />
            {en ? "中文" : "EN"}
          </button>
          {logged && (
            <button
              disabled={!!job || percent !== null || loading || checking}
              onClick={leave}
              title={t("退出登录", "Sign out")}
              aria-label={t("退出登录", "Sign out")}
            >
              <LogOut />
            </button>
          )}
        </div>
      </header>
      {/* Keep the picker mounted while a phone is providing the selected file. */}
      <input
        hidden
        ref={input}
        type="file"
        accept=".mov,.mp4,.m4v,video/mp4,video/quicktime"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) choose(f);
          else e.target.value = "";
        }}
      />
      <main>{content()}</main>
      {pending !== null && (
        <AccessDialog
          t={t}
          busy={checking}
          message={accessError ? msg(accessError, t) : ""}
          cancel={() => {
            if (!verifying.current) {
              promptAccess(null);
              showAccessError("");
            }
          }}
          confirm={login}
        />
      )}
      <ProcessedCount en={en} done={done} />
      <footer>
        <span>ReelRinse</span>
        <span>
          {t(
            "仅处理你拥有或已获授权的视频",
            "Only edit clips you own or have permission to use.",
          )}
        </span>
        <details className="privacy">
          <summary>{t("访问隐私", "Privacy")}</summary>
          <p>
            {t(
              "为统计访问量，处理电脑会记录打开页面的时间、IP 地址和大致国家或地区。明细保留 30 天，累计次数长期保留。访问日志不含视频内容、文件名或家庭码。",
              "For traffic statistics, the processing computer logs the time, IP address and approximate country or region of each page view for 30 days. Aggregate totals are kept. The access log excludes video content, file names and family codes.",
            )}
          </p>
        </details>
      </footer>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
