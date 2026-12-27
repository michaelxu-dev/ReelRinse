import { useEffect, useRef, useState, type PointerEvent } from "react";
import { Play, Pause, Volume2, VolumeX } from "lucide-react";
export type Rect = [number, number, number, number];
export type Info = { w: number; h: number; seconds: number };
export type Translator = (zh: string, en: string) => string;
const clamp = (n: number, max = 1) => Math.max(0, Math.min(n, max));
const pc = (v: number) => 100 * v + "%";
function clock(n: number) {
  return Math.floor(n / 60) + ":" + String(Math.floor(n % 60)).padStart(2, "0");
}
type Drag = {
  x: number;
  y: number;
  kind: string;
  prior: Rect | null;
  pointer: number;
};
export function Editor({
  url,
  t,
  box,
  update,
  manual,
  onInfo,
  onFail,
}: {
  url: string;
  t: Translator;
  box: Rect | null;
  update: (r: Rect | null) => void;
  manual: boolean;
  onInfo: (m: Info) => void;
  onFail: () => void;
}) {
  const video = useRef<HTMLVideoElement>(null);
  const [time, setTime] = useState(0);
  const [len, setLen] = useState(0);
  const [playing, play] = useState(false);
  const [muted, mute] = useState(true);
  const drag = useRef<Drag | null>(null);
  function xy(e: PointerEvent<HTMLDivElement>) {
    const r = e.currentTarget.getBoundingClientRect();
    return [
      clamp((e.clientX - r.left) / r.width),
      clamp((e.clientY - r.top) / r.height),
    ];
  }
  function down(e: PointerEvent<HTMLDivElement>) {
    if (!manual || !len || drag.current || e.button !== 0) return;
    e.preventDefault();
    video.current?.pause();
    const [x, y] = xy(e);
    drag.current = {
      x,
      y,
      kind: (e.target as HTMLElement).dataset.hit || "draw",
      prior: box,
      pointer: e.pointerId,
    };
    e.currentTarget.setPointerCapture(e.pointerId);
  }
  function move(e: PointerEvent<HTMLDivElement>) {
    const d = drag.current;
    if (!d || d.pointer !== e.pointerId) return;
    const [x, y] = xy(e);
    const [a, b, w, h] = d.prior || [0, 0, 0, 0];
    if (d.kind === "move") {
      update([clamp(a + x - d.x, 1 - w), clamp(b + y - d.y, 1 - h), w, h]);
      return;
    }
    let x1 = d.x,
      y1 = d.y,
      x2 = x,
      y2 = y;
    if (d.kind !== "draw") {
      const left = d.kind.includes("l"),
        top = d.kind.includes("t");
      x1 = left ? a + w : a;
      y1 = top ? b + h : b;
      x2 = clamp((left ? a : a + w) + x - d.x);
      y2 = clamp((top ? b : b + h) + y - d.y);
    }
    update([
      Math.min(x1, x2),
      Math.min(y1, y2),
      Math.abs(x2 - x1),
      Math.abs(y2 - y1),
    ]);
  }
  function finish(e: PointerEvent<HTMLDivElement>) {
    const d = drag.current;
    if (!d || d.pointer !== e.pointerId) return;
    if (e.type === "pointercancel" || !box || box[2] < 0.006 || box[3] < 0.006)
      update(d.prior);
    drag.current = null;
  }
  function toggle() {
    const el = video.current!;
    if (el.paused) el.play().catch(() => {});
    else el.pause();
  }
  useEffect(() => {
    drag.current = null;
  }, [manual]);
  return (
    <div className="viewer">
      <div className="stage">
        <div
          className={"canvas" + (manual ? " draw" : "")}
          onPointerDown={down}
          onPointerMove={move}
          onPointerUp={finish}
          onPointerCancel={finish}
          onClick={() => {
            if (!manual) toggle();
          }}
        >
          <video
            ref={video}
            src={url}
            preload="auto"
            muted={muted}
            playsInline
            onError={onFail}
            onLoadedMetadata={(e) => {
              const el = e.currentTarget;
              if (
                !Number.isFinite(el.duration) ||
                el.duration <= 0 ||
                !el.videoWidth ||
                !el.videoHeight
              ) {
                onFail();
                return;
              }
              setLen(el.duration);
              if (el.currentTime === 0 && el.duration > 0.1)
                el.currentTime = 0.001;
              onInfo({
                w: el.videoWidth,
                h: el.videoHeight,
                seconds: el.duration,
              });
            }}
            onTimeUpdate={(e) => setTime(e.currentTarget.currentTime)}
            onPause={() => play(false)}
            onPlay={() => play(true)}
          />
          {manual && box && (
            <div
              className="rect"
              data-hit="move"
              style={{
                left: pc(box[0]),
                top: pc(box[1]),
                width: pc(box[2]),
                height: pc(box[3]),
              }}
            >
              {["tl", "tr", "bl", "br"].map((c) => (
                <i key={c} className={c} data-hit={c} />
              ))}
            </div>
          )}
        </div>
      </div>
      <div className="controls">
        <button aria-label={t("播放或暂停", "Play or pause")} onClick={toggle}>
          {playing ? <Pause /> : <Play />}
        </button>
        <span>{clock(time)}</span>
        <input
          aria-label={t("播放位置", "Seek")}
          type="range"
          min="0"
          max={len || 1}
          step=".01"
          value={time}
          onChange={(e) => {
            video.current!.currentTime = +e.target.value;
            setTime(+e.target.value);
          }}
        />
        <span>{clock(len)}</span>
        <button
          aria-label={t("切换声音", "Toggle sound")}
          onClick={() => mute(!muted)}
        >
          {muted ? <VolumeX /> : <Volume2 />}
        </button>
      </div>
    </div>
  );
}
