import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  ArrowRight,
  Eye,
  EyeOff,
  KeyRound,
  LoaderCircle,
  X,
} from "lucide-react";
import type { Translator } from "./Editor";

type Props = {
  t: Translator;
  busy: boolean;
  message: string;
  cancel: () => void;
  confirm: (code: string, remember: boolean) => void;
};

export function AccessDialog({ t, busy, message, cancel, confirm }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const pass = useRef<HTMLInputElement>(null);
  const [show, reveal] = useState(false);
  useEffect(() => {
    const el = dialog.current!;
    el.showModal();
    pass.current?.focus({ preventScroll: true });
    return () => el.close();
  }, []);
  useEffect(() => {
    if (message && !busy) {
      pass.current?.focus();
      pass.current?.select();
    }
  }, [message, busy]);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = new FormData(event.currentTarget);
    confirm(
      String(form.get("pass") || "")
        .trim()
        .toLowerCase(),
      form.has("remember"),
    );
  }
  return (
    <dialog
      ref={dialog}
      aria-labelledby="verify-title"
      aria-describedby="verify-detail"
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) cancel();
      }}
      onClick={(e) => {
        if (e.target === dialog.current && !busy) cancel();
      }}
    >
      <form className="access" onSubmit={submit}>
        <div className="access-top">
          <div className="tile">
            <KeyRound />
          </div>
          <button
            className="close"
            type="button"
            onClick={cancel}
            disabled={busy}
            aria-label={t("关闭", "Close")}
          >
            <X />
          </button>
        </div>
        <h2 id="verify-title">
          {t("输入家庭访问码", "Enter your family code")}
        </h2>
        <p id="verify-detail">
          {t(
            "验证通过后，将自动上传并处理这段视频。",
            "Once verified, this video will upload and processing will start.",
          )}
        </p>
        <div className="password">
          <input
            ref={pass}
            id="pass"
            type={show ? "text" : "password"}
            required
            name="pass"
            aria-label={t("家庭访问码", "Family access code")}
            autoCapitalize="none"
            spellCheck={false}
            autoCorrect="off"
            autoComplete="current-password"
            maxLength={128}
            disabled={busy}
            placeholder={t("输入访问码", "Access code")}
          />
          <button
            type="button"
            onClick={() => reveal(!show)}
            aria-label={t("显示或隐藏访问码", "Show or hide code")}
          >
            {show ? <EyeOff /> : <Eye />}
          </button>
        </div>
        {message && <div role="alert">{message}</div>}
        <label className="remember">
          <input
            type="checkbox"
            name="remember"
            defaultChecked
            disabled={busy}
          />
          {t("记住此浏览器 90 天", "Remember this browser for 90 days")}
        </label>
        <button type="submit" className="cta" disabled={busy}>
          {busy
            ? t("正在验证…", "Verifying…")
            : t("验证并上传", "Verify & upload")}
          {busy ? <LoaderCircle className="spin" /> : <ArrowRight />}
        </button>
        <button
          className="link center"
          type="button"
          onClick={cancel}
          disabled={busy}
        >
          {t("返回编辑", "Back to editing")}
        </button>
      </form>
    </dialog>
  );
}
