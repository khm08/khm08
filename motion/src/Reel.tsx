import { Video } from "@remotion/media";
import React from "react";
import {
  AbsoluteFill,
  Easing,
  Img,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { useBrandFonts } from "./load-fonts";
import type { CaptionPage, ReelProps, StyleConfig, ZoomEvent } from "./types";

const HEAD = "Space Grotesk";
const MONO = "JetBrains Mono";

const zoomScaleAt = (
  frame: number,
  zooms: ZoomEvent[],
  fps: number,
  base: number,
  ease: number,
): number => {
  let prev = base;
  let val = base;
  for (const z of zooms) {
    const zf = Math.round(z.atSec * fps);
    if (frame < zf) break;
    val =
      frame < zf + ease
        ? interpolate(frame, [zf, zf + ease], [prev, z.scale], {
            easing: Easing.out(Easing.cubic),
          })
        : z.scale;
    prev = z.scale;
  }
  return val;
};

// ---- caption pages, word-by-word ------------------------------------------
const Captions: React.FC<{ pages: CaptionPage[]; style: StyleConfig }> = ({
  pages,
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const c = style.captions;
  const tMs = (frame / fps) * 1000;
  const page = pages.find((p) => tMs >= p.startMs && tMs < p.endMs);
  if (!page) return null;

  return (
    <div
      style={{
        position: "absolute",
        top: height * c.centerYFrac,
        left: 0,
        right: 0,
        margin: "0 auto",
        width: "fit-content",
        transform: "translateY(-50%)",
        maxWidth: width * c.maxWidthFrac,
        background: c.background,
        borderRadius: c.cornerRadius,
        padding: "20px 30px",
        textAlign: "center",
        fontFamily: HEAD,
        fontWeight: 700,
        fontSize: c.fontSizePx,
        lineHeight: 1.22,
        color: c.textColor,
      }}
    >
      {page.tokens.map((tok, i) => {
        const spoken = tMs >= tok.fromMs;
        // scale only the word being spoken right now; a settled spring would
        // leave every past word enlarged and visually swallow the spaces
        const current = spoken && tMs <= tok.toMs + 150;
        const since = frame - Math.round((tok.fromMs / 1000) * fps);
        const pop = current
          ? spring({ frame: since, fps, config: { stiffness: 220, damping: 18, mass: 0.6 } })
          : 0;
        const scale = 1 + (c.activeWordScale - 1) * pop;
        return (
          <span
            key={i}
            style={{
              display: "inline-block",
              whiteSpace: "pre",
              margin: "0 0.045em",  // absorbs the pop scale so spaces never vanish
              color: tok.keyword ? c.highlightColor : c.textColor,
              opacity: spoken ? 1 : c.inactiveOpacity,
              transform: `scale(${scale})`,
            }}
          >
            {(c.uppercase ? tok.text.toUpperCase() : tok.text) || " "}
          </span>
        );
      })}
    </div>
  );
};

// ---- hook title (first ~2.4s) ----------------------------------------------
const Hook: React.FC<{ text: string; accentWord: string; style: StyleConfig }> = ({
  text,
  accentWord,
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps, width } = useVideoConfig();
  const hookFrames = Math.round(style.hook.durationSec * fps);
  const inPop = spring({ frame, fps, config: { stiffness: 140, damping: 16 } });
  const out = interpolate(frame, [hookFrames - 8, hookFrames], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const norm = (w: string) => w.toLowerCase().replace(/[^\w%$]/g, "");
  return (
    <div
      style={{
        position: "absolute",
        top: style.safeZones.top + 60,
        left: style.safeZones.left,
        width: width - style.safeZones.left - style.safeZones.right,
        textAlign: "center",
        fontFamily: HEAD,
        fontWeight: 700,
        fontSize: style.hook.fontSizePx,
        lineHeight: 1.1,
        color: style.brand.colors.paper,
        background: "rgba(15,18,22,0.55)",
        borderRadius: 22,
        padding: "26px 30px",
        opacity: out * interpolate(inPop, [0, 1], [0, 1]),
        transform: `scale(${0.94 + 0.06 * inPop})`,
      }}
    >
      {text.split(" ").map((w, i) => (
        <span
          key={i}
          style={{
            color:
              norm(w) === norm(accentWord)
                ? style.hook.accentWordColor
                : style.brand.colors.paper,
          }}
        >
          {i === 0 ? w : ` ${w}`}
        </span>
      ))}
    </div>
  );
};

// ---- lower third ------------------------------------------------------------
const LowerThird: React.FC<{ style: StyleConfig }> = ({ style }) => {
  const frame = useCurrentFrame();
  const { fps, height } = useVideoConfig();
  const durF = Math.round(style.lowerThird.durationSec * fps);
  const slide = spring({ frame, fps, config: { stiffness: 160, damping: 20 } });
  const out = interpolate(frame, [durF - 10, durF], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  return (
    <div
      style={{
        position: "absolute",
        left: style.safeZones.left,
        top: height * 0.805,
        display: "flex",
        alignItems: "stretch",
        gap: 18,
        opacity: slide * out,
        transform: `translateX(${(1 - slide) * -40}px)`,
      }}
    >
      <div style={{ width: 7, borderRadius: 4, background: style.brand.colors.violet }} />
      <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
        <div
          style={{
            fontFamily: HEAD,
            fontWeight: 700,
            fontSize: 42,
            color: style.brand.colors.paper,
          }}
        >
          {style.lowerThird.name}
        </div>
        <div
          style={{
            fontFamily: MONO,
            fontWeight: 500,
            fontSize: 28,
            color: style.brand.colors.lime,
          }}
        >
          {style.lowerThird.sub}
        </div>
      </div>
    </div>
  );
};

// ---- number callout chip -----------------------------------------------------
const CalloutChip: React.FC<{ text: string; style: StyleConfig }> = ({ text, style }) => {
  const frame = useCurrentFrame();
  const { fps, height } = useVideoConfig();
  const durF = Math.round(style.callouts.durationSec * fps);
  const pop = spring({ frame, fps, config: { stiffness: 200, damping: 15 } });
  const out = interpolate(frame, [durF - 8, durF], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  return (
    <div
      style={{
        position: "absolute",
        top: height * 0.3,
        left: 0,
        right: 0,
        margin: "0 auto",
        width: "fit-content",
        transform: `scale(${0.8 + 0.2 * pop}) translateY(${(1 - out) * -14}px)`,
        background: style.brand.colors.graphite,
        border: `2px solid ${style.brand.colors.slate}44`,
        borderRadius: 26,
        padding: "18px 42px",
        fontFamily: MONO,
        fontWeight: 700,
        fontSize: style.callouts.fontSizePx,
        color: style.brand.colors.lime,
        opacity: pop * out,
        whiteSpace: "nowrap",
      }}
    >
      {text}
    </div>
  );
};

// ---- end card ----------------------------------------------------------------
const EndCard: React.FC<{ style: StyleConfig }> = ({ style }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const rise = spring({ frame, fps, config: { stiffness: 120, damping: 18 } });
  return (
    <AbsoluteFill
      style={{
        backgroundColor: style.brand.colors.ink,
        justifyContent: "center",
        alignItems: "center",
        flexDirection: "column",
        gap: 34,
        opacity: interpolate(rise, [0, 1], [0, 1]),
        transform: `translateY(${(1 - rise) * 26}px)`,
      }}
    >
      {style.endCard.showLogo ? (
        <Img src={staticFile("brand/datametrician-logo-dark-theme.png")} style={{ width: 460 }} />
      ) : null}
      <div
        style={{
          fontFamily: HEAD,
          fontWeight: 700,
          fontSize: 72,
          textAlign: "center",
          color: style.brand.colors.paper,
          padding: "0 80px",
          lineHeight: 1.15,
        }}
      >
        {style.endCard.cta.split(" ").map((w, i) => (
          <span
            key={i}
            style={{ color: w.startsWith("@") ? style.brand.colors.lime : undefined }}
          >
            {i === 0 ? w : ` ${w}`}
          </span>
        ))}
      </div>
      <div
        style={{
          fontFamily: MONO,
          fontWeight: 500,
          fontSize: 32,
          color: style.brand.colors.slate,
        }}
      >
        {style.endCard.sub}
      </div>
    </AbsoluteFill>
  );
};

// ---- main composition ---------------------------------------------------------
export const Reel: React.FC<ReelProps> = ({
  videoFile,
  videoDurationSec,
  faceFrac,
  style,
  pages,
  zooms,
  callouts,
  hook,
}) => {
  useBrandFonts();
  const frame = useCurrentFrame();
  const { fps, width } = useVideoConfig();

  const videoFrames = Math.max(1, Math.round(videoDurationSec * fps));
  const fadeInF = Math.round(style.transitions.fadeInSec * fps);
  const fadeOutF = Math.round(style.transitions.fadeOutSec * fps);
  const audioFadeF = Math.round(style.transitions.audioFadeOutSec * fps);
  const hookFrames = Math.round(style.hook.durationSec * fps);

  const scale = zoomScaleAt(frame, zooms, fps, style.zoom.base, style.zoom.easeFrames);
  const videoFadeOut = interpolate(
    frame,
    [videoFrames - fadeOutF, videoFrames],
    [1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
  );

  return (
    <AbsoluteFill style={{ backgroundColor: style.brand.colors.ink }}>
      <Sequence durationInFrames={videoFrames} name="Main video">
        <AbsoluteFill
          style={{
            opacity: videoFadeOut,
            transform: `scale(${scale})`,
            transformOrigin: `${(faceFrac[0] ?? 0.5) * 100}% ${(faceFrac[1] ?? 0.4) * 100}%`,
          }}
        >
          {videoFile ? (
            <Video
              src={staticFile(videoFile)}
              volume={(f) =>
                interpolate(
                  f,
                  [0, 4, videoFrames - audioFadeF, videoFrames],
                  [0, 1, 1, 0],
                  { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
                )
              }
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
            />
          ) : null}
        </AbsoluteFill>
        <Captions pages={pages} style={style} />
        <Sequence durationInFrames={hookFrames} name="Hook">
          <Hook text={hook.text} accentWord={hook.accentWord} style={style} />
        </Sequence>
        <Sequence
          from={Math.round(style.lowerThird.showAtSec * fps)}
          durationInFrames={Math.round(style.lowerThird.durationSec * fps)}
          name="Lower third"
        >
          <LowerThird style={style} />
        </Sequence>
        {style.callouts.enabled
          ? callouts.map((co, i) => (
              <Sequence
                key={i}
                from={Math.round(co.atSec * fps)}
                durationInFrames={Math.round(co.durationSec * fps)}
                name={`Callout ${co.text}`}
              >
                <CalloutChip text={co.text} style={style} />
              </Sequence>
            ))
          : null}
        <Img
          src={staticFile("brand/datametrician-logo-dark-theme.png")}
          style={{
            position: "absolute",
            top: 100,
            left: style.safeZones.left,
            height: 48,
            opacity: 0.92,
          }}
        />
      </Sequence>

      <Sequence
        from={videoFrames}
        durationInFrames={Math.round(style.endCard.durationSec * fps)}
        name="End card"
      >
        <EndCard style={style} />
      </Sequence>

      {style.progressBar.enabled ? (
        <>
          <div
            style={{
              position: "absolute",
              top: 0,
              left: 0,
              right: 0,
              height: style.progressBar.heightPx,
              background: style.progressBar.track,
            }}
          />
          <div
            style={{
              position: "absolute",
              top: 0,
              left: 0,
              height: style.progressBar.heightPx,
              width: Math.min(1, frame / videoFrames) * width,
              background: style.progressBar.color,
            }}
          />
        </>
      ) : null}

      <AbsoluteFill
        style={{
          backgroundColor: style.brand.colors.ink,
          opacity: interpolate(frame, [0, fadeInF], [1, 0], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          }),
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};
