import { useEffect, useRef, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Eye,
  EyeOff,
  Film,
  Globe2,
  KeyRound,
  LogOut,
  MonitorSmartphone,
  RefreshCw,
  ShieldCheck,
  SquareMousePointer,
} from "lucide-react";
import mark from "../../docs/assets/mark.svg";
import "./admin.css";

type Auth = { setup: boolean; authenticated: boolean; expires: number };
type View = "ips" | "events";
type Query = { days: number; view: View; page: number };
type Report = Query & {
  now: number;
  since: number;
  start: number;
  step: number;
  views: number;
  unique: number;
  total: number;
  processed: number;
  trend: number[];
  regions: { country: string; views: number; unique: number }[];
  records: {
    opened: number;
    country: string;
    ip: string | null;
    hits: number;
  }[];
  pages: number;
  rows: number;
};
const empty: Auth = { authenticated: false, setup: false, expires: 0 };
const labels: Record<string, string> = {
  disabled: "暂未启用管理登录，请在处理电脑上生成设置码。",
  expired_setup: "设置码已过期，请在处理电脑上重新生成。",
  busy: "正在验证，请稍后再试。",
  slow: "尝试次数过多，请在 10 分钟后重试。",
  weak: "请用至少 12 个字符，首尾不留空格，且与家庭码、设置码不同。",
  invalid: "输入格式有误，请重新检查。",
  offline: "暂时无法连接处理电脑，请稍后重试。",
  auth: "密码或设置码不正确，请重试。",
  cookie: "请允许此网站使用 Cookie，再重新登录。",
};
function message(e: unknown) {
  return (e instanceof Error && labels[e.message]) || labels.offline;
}
async function api<T>(path: string, method = "GET", data?: object): Promise<T> {
  const response = await fetch("/api/admin/" + path, {
    method,
    headers: {
      "X-ReelRinse": "1",
      ...(data ? { "Content-Type": "application/json" } : {}),
    },
    credentials: "same-origin",
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(15000),
    body: data ? JSON.stringify(data) : undefined,
  });
  const json = await response.json();
  if (!response.ok) throw Error(json.detail || "offline");
  return json;
}
function Brand() {
  return (
    <div className="brand">
      <img src={mark} width="33" height="33" alt="" />
      ReelRinse <span>Admin</span>
    </div>
  );
}
function Password({
  title,
  name,
  auto,
  placeholder,
}: {
  title: string;
  name: string;
  auto: string;
  placeholder: string;
}) {
  const [show, setShow] = useState(false);
  return (
    <div className="field">
      <label htmlFor={name}>{title}</label>
      <div className="entry">
        <input
          id={name}
          name={name}
          type={show ? "text" : "password"}
          autoComplete={auto}
          autoCapitalize="none"
          spellCheck={false}
          maxLength={128}
          required
          placeholder={placeholder}
        />
        <button
          type="button"
          aria-label={(show ? "隐藏" : "显示") + title}
          onClick={() => setShow(!show)}
        >
          {show ? <EyeOff /> : <Eye />}
        </button>
      </div>
    </div>
  );
}
function Login({
  setup,
  onSuccess,
  notice,
}: {
  setup: boolean;
  onSuccess: (a: Auth) => void;
  notice: string;
}) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    const form = e.currentTarget;
    const fields = new FormData(form);
    const password = String(fields.get("password"));
    const newPassword = String(fields.get("newPassword") || "");
    if (
      setup &&
      (newPassword.trim().length < 12 || newPassword !== newPassword.trim())
    )
      return setError(labels.weak);
    if (setup && newPassword !== fields.get("confirm"))
      return setError("两次输入的密码不一致。");
    setBusy(true);
    setError("");
    try {
      await api<Auth>("session", "POST", {
        password: setup ? password.trim() : password,
        newPassword,
      });
      form.reset();
      const auth = await api<Auth>("session");
      if (!auth.authenticated) throw Error("cookie");
      onSuccess(auth);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="auth">
      <Brand />
      <form className="card login" method="post" onSubmit={submit}>
        <div className="key">
          <KeyRound />
        </div>
        <h1>{setup ? "设置管理员密码" : "管理员登录"}</h1>
        <p>
          {setup
            ? "用一次性设置码创建密码，以后就能直接登录。"
            : "输入管理员密码，查看访问数据和日志。"}
        </p>
        <input
          type="text"
          hidden
          readOnly
          value="admin"
          name="username"
          autoComplete="username"
        />
        <Password
          title={setup ? "一次性设置码" : "管理员密码"}
          name="password"
          auto={setup ? "one-time-code" : "current-password"}
          placeholder={setup ? "粘贴设置码" : "输入密码"}
        />
        {setup && (
          <>
            <Password
              name="newPassword"
              title="新密码"
              auto="new-password"
              placeholder="至少 12 个字符，与家庭码不同"
            />
            <Password
              name="confirm"
              title="确认密码"
              auto="new-password"
              placeholder="再输入一次新密码"
            />
          </>
        )}
        {(error || notice) && <div role="alert">{error || notice}</div>}
        <button className="primary" disabled={busy}>
          {busy ? "正在验证…" : setup ? "设置密码并登录" : "登录"}
          <ArrowRight />
        </button>
      </form>
      <div className="footnote">
        <ShieldCheck />
        仅限管理员使用 · 登录有效期 30 分钟
      </div>
    </main>
  );
}
const num = (v: number) => v.toLocaleString("zh-CN");
const date = (t: number, format: Intl.DateTimeFormatOptions) =>
  new Date(t * 1000).toLocaleString("zh-CN", { hour12: false, ...format });
const calendar = (t: number) => date(t, { month: "2-digit", day: "2-digit" });
const clock = (t: number) => date(t, { hour: "2-digit", minute: "2-digit" });
const countryNames = new Intl.DisplayNames(["zh-CN"], { type: "region" });
function region(code: string) {
  if (!/^[A-Z]{2}$/.test(code) || code === "XX") return "未知地区";
  return countryNames.of(code) || code;
}
const ranges = [
  [1, "24 小时"],
  [7, "7 天"],
  [30, "30 天"],
] as const;
function Trend({ r }: { r: Report }) {
  const [index, select] = useState<number | null>(null);
  const max = Math.max(...r.trend, 1);
  const timeAt = (i: number) => r.start + i * r.step;
  const label = (i: number) =>
    r.days === 1 ? clock(timeAt(i)) : calendar(timeAt(i));
  const stamp = (i: number) => calendar(timeAt(i)) + " " + clock(timeAt(i));
  return (
    <section className="card trend">
      <div className="row">
        <h2>
          <Activity />
          访问趋势
        </h2>
        <span className="sub">{r.days === 1 ? "每小时" : "每 24 小时"}</span>
      </div>
      <div className="reading" aria-live="polite">
        {index === null ? (
          r.views ? (
            "点按柱形查看时段明细"
          ) : (
            "该时段暂无访问"
          )
        ) : (
          <>
            {stamp(index)} – {stamp(index + 1)}{" "}
            <strong>{num(r.trend[index])} 次</strong>
          </>
        )}
      </div>
      <div className="chart">
        {r.trend.map((count, i) => (
          <button
            key={i}
            type="button"
            className={index === i ? "chosen" : ""}
            aria-label={
              stamp(i) + " 至 " + stamp(i + 1) + " · " + count + " 次"
            }
            aria-pressed={index === i}
            onClick={() => select(index === i ? null : i)}
          >
            <i
              className={count ? "" : "zero"}
              style={{
                height: count ? Math.max(4, (100 * count) / max) + "%" : "2px",
              }}
            />
          </button>
        ))}
      </div>
      <div className="row axis">
        <span>{label(0)}</span>
        <span>{label(Math.floor(r.trend.length / 2))}</span>
        <span>现在</span>
      </div>
    </section>
  );
}
function Regions({ r }: { r: Report }) {
  const [more, expand] = useState(false);
  return (
    <section className="card regions">
      <h2>
        <Globe2 />
        来源地区
      </h2>
      <div className="region names">
        <span>国家或地区</span>
        <span>访问</span>
        <span>独立 IP</span>
      </div>
      {!r.regions.length && <p className="nothing">暂无来源记录</p>}
      {r.regions.slice(0, more ? undefined : 5).map((item) => (
        <div key={item.country} className="region">
          <span>
            {region(item.country)} <small>{item.country}</small>
            <i style={{ width: (100 * item.views) / r.views + "%" }} />
          </span>
          <b>{num(item.views)}</b>
          <span>{num(item.unique)}</span>
        </div>
      ))}
      {r.regions.length > 5 && (
        <button className="more" onClick={() => expand(!more)}>
          {more ? "收起" : "查看全部地区"}
        </button>
      )}
    </section>
  );
}
function Logs({
  r,
  change,
}: {
  r: Report;
  change: (q: Partial<Query>) => void;
}) {
  const [visible, show] = useState(false);
  const grouped = r.view === "ips";
  const section = useRef<HTMLElement>(null);
  const flip = (page: number) => {
    change({ page });
    section.current?.scrollIntoView({ block: "start" });
  };
  return (
    <section ref={section} className="card logs">
      <div className="row">
        <h2>
          <MonitorSmartphone />
          访问日志
        </h2>
        <button className="reveal" onClick={() => show(!visible)}>
          {visible ? <EyeOff /> : <Eye />}
          {visible ? "隐藏 IP" : "显示 IP"}
        </button>
      </div>
      <div className="row modes">
        <div className="seg">
          {(["ips", "events"] as View[]).map((v) => (
            <button
              key={v}
              aria-pressed={v === r.view}
              onClick={() => change({ view: v, page: 1 })}
            >
              {v === "ips" ? "按 IP 汇总" : "逐条明细"}
            </button>
          ))}
        </div>
        <span className="sub">共 {num(r.rows)} 条</span>
      </div>
      <div className="log names">
        <span>IP 地址</span>
        <span>地区</span>
        <span>{grouped ? "最近访问" : "访问时间"}</span>
        {grouped && <span>次数</span>}
      </div>
      {!r.records.length && <p className="nothing">暂无访问记录</p>}
      {r.records.map((entry, i) => {
        const ip = entry.ip;
        const masked = !ip
          ? "未知 IP"
          : ip.includes(":")
            ? ip.split(":").slice(0, 2).join(":") + ":••••"
            : ip.split(".").slice(0, 2).join(".") + ".•••.•••";
        return (
          <div className="log" key={i}>
            <span className="ip">{visible && ip ? ip : masked}</span>
            <span>{region(entry.country)}</span>
            <time dateTime={new Date(entry.opened * 1000).toISOString()}>
              {calendar(entry.opened)}{" "}
              {date(entry.opened, {
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit",
              })}
            </time>
            {grouped && <b>{num(entry.hits)}</b>}
          </div>
        );
      })}
      {r.pages > 1 && (
        <div className="row paging">
          <button disabled={r.page === 1} onClick={() => flip(r.page - 1)}>
            <ChevronLeft />
            上一页
          </button>
          <span className="sub">
            {r.page} / {r.pages}
          </span>
          <button
            disabled={r.page === r.pages}
            onClick={() => flip(r.page + 1)}
          >
            下一页
            <ChevronRight />
          </button>
        </div>
      )}
    </section>
  );
}
function Dashboard({ lock }: { lock: (notice: string) => void }) {
  const [query, setQuery] = useState<Query>({ days: 1, view: "ips", page: 1 });
  const [report, setReport] = useState<Report | null>(null);
  const [busy, loading] = useState(true);
  const [error, setError] = useState("");
  const [leaving, setLeaving] = useState(false);
  function change(q: Partial<Query>) {
    setQuery((old) => ({ ...old, ...q }));
  }
  useEffect(() => {
    let stopped = false;
    async function refresh() {
      loading(true);
      setError("");
      try {
        const data = await api<Report>(
          "report?days=" +
            query.days +
            "&view=" +
            query.view +
            "&page=" +
            query.page,
        );
        if (!stopped) setReport(data);
      } catch (e) {
        if (!stopped) {
          if (e instanceof Error && e.message === "auth")
            lock("登录已过期，请重新登录。");
          else setError(message(e));
        }
      } finally {
        if (!stopped) loading(false);
      }
    }
    void refresh();
    return () => {
      stopped = true;
    };
  }, [query]);
  async function logout() {
    setLeaving(true);
    try {
      await api("session", "DELETE");
      lock("");
    } catch {
      setError("退出未完成，请检查网络后重试。");
      setLeaving(false);
    }
  }
  const r = report;
  return (
    <div className="shell">
      <header className="row">
        <Brand />
        <button disabled={leaving} className="logout" onClick={logout}>
          <LogOut />
          退出
        </button>
      </header>
      <main>
        <div className="heading row">
          <div>
            <h1>访问概览</h1>
            <p>
              {r
                ? "更新于 " + clock(r.now) + " · 设备本地时间"
                : "读取访问统计"}
            </p>
          </div>
          <button
            className="refresh"
            disabled={busy}
            onClick={() => change({})}
          >
            <RefreshCw className={busy ? "spin" : ""} />
            刷新
          </button>
        </div>
        <div className="seg periods" aria-label="统计时段">
          {ranges.map(([days, label]) => (
            <button
              key={days}
              aria-pressed={(r?.days ?? query.days) === days}
              onClick={() => change({ days, page: 1 })}
            >
              近 {label}
            </button>
          ))}
        </div>
        {error && <p role="alert">{error}</p>}
        {r && (
          <>
            <section className="numbers" aria-label="访问及处理数据">
              <div className="card metric emphasis">
                <span>
                  <SquareMousePointer />
                  访问次数
                </span>
                <strong>{num(r.views)}</strong>
              </div>
              <div className="card metric">
                <span>
                  <MonitorSmartphone />
                  独立 IP
                </span>
                <strong>{num(r.unique)}</strong>
              </div>
              <div className="card metric">
                <span>
                  <Globe2 />
                  累计访问
                </span>
                <strong>{num(r.total)}</strong>
              </div>
              <div className="card metric">
                <span>
                  <Film />
                  累计处理视频
                </span>
                <strong>{num(r.processed)}</strong>
              </div>
            </section>
            <p className="note">
              累计数据从{" "}
              {date(r.since, {
                year: "numeric",
                month: "long",
                day: "numeric",
              })}{" "}
              起统计。刷新首页会重复计次，独立 IP 仅供估算人数。
            </p>
            <div className="charts">
              <Trend r={r} key={r.now + "-" + r.days} />
              <Regions r={r} key={r.days} />
            </div>
            <Logs r={r} change={change} />
            <p className="note bottom">
              访问明细保留 30 天。地区由 IP 估算，使用 VPN
              或移动网络可能影响结果。
            </p>
          </>
        )}
      </main>
    </div>
  );
}
function App() {
  const [auth, setAuth] = useState<Auth | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const version = useRef(0);
  function lock(text: string) {
    version.current++;
    setAuth(empty);
    setNotice(text);
  }
  async function check() {
    const v = ++version.current;
    setError("");
    try {
      const next = await api<Auth>("session");
      if (v === version.current) setAuth(next);
    } catch (e) {
      if (v === version.current) {
        setAuth(null);
        setError(message(e));
      }
    }
  }
  useEffect(() => {
    void check();
    function hide() {
      if (document.hidden) document.body.classList.add("covered");
      else document.body.classList.remove("covered");
    }
    function reset() {
      version.current++;
      setAuth(null);
      document.body.classList.add("covered");
    }
    function restore(e: PageTransitionEvent) {
      if (e.persisted) {
        void check().then(hide);
      }
    }
    window.addEventListener("pagehide", reset);
    window.addEventListener("pageshow", restore);
    document.addEventListener("visibilitychange", hide);
    return () => {
      window.removeEventListener("pagehide", reset);
      window.removeEventListener("pageshow", restore);
      document.removeEventListener("visibilitychange", hide);
    };
  }, []);
  useEffect(() => {
    if (!auth?.authenticated) return;
    const end = () => lock("登录已过期，请重新登录。");
    const timer = window.setTimeout(
      end,
      Math.max(0, auth.expires * 1000 - Date.now()),
    );
    function recheck() {
      if (!document.hidden) {
        // Drop the old report before resuming a tab that might have been signed out.
        setAuth(null);
        void check();
      }
    }
    document.addEventListener("visibilitychange", recheck);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", recheck);
    };
  }, [auth]);
  if (!auth)
    return (
      <main className="auth">
        <Brand />
        <div className="card login">
          <p>{error || "正在连接…"}</p>
          {error && (
            <button className="primary" onClick={check}>
              重试
            </button>
          )}
        </div>
      </main>
    );
  return auth.authenticated ? (
    <Dashboard lock={lock} />
  ) : (
    <Login
      setup={auth.setup}
      notice={notice}
      onSuccess={(next) => {
        setNotice("");
        setAuth(next);
      }}
    />
  );
}
createRoot(document.getElementById("root")!).render(<App />);
