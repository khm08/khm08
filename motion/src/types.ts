export type FontSpec = { family: string; file: string; weight: number };

export type StyleConfig = {
  brand: {
    name: string;
    handle: string;
    logo: string;
    colors: Record<string, string>;
    fonts: { heading: FontSpec; body: FontSpec; mono: FontSpec; monoBold: FontSpec };
  };
  output: { width: number; height: number; fps: number; videoCodec: string; crf: number; audioCodec: string; audioBitrate: string };
  safeZones: { top: number; bottom: number; left: number; right: number };
  captions: {
    wordsPerGroup: number; fontSizePx: number; centerYFrac: number; maxWidthFrac: number;
    textColor: string; highlightColor: string; activeWordScale: number; inactiveOpacity: number;
    background: string; cornerRadius: number; strokePx: number; uppercase: boolean;
  };
  zoom: { base: number; punchIn: number; minGapSec: number; maxGapSec: number; easeFrames: number };
  cuts: Record<string, unknown>;
  audio: Record<string, unknown>;
  hook: { durationSec: number; fontSizePx: number; accentWordColor: string };
  lowerThird: { name: string; sub: string; showAtSec: number; durationSec: number };
  callouts: { enabled: boolean; maxCount: number; durationSec: number; fontSizePx: number };
  progressBar: { enabled: boolean; heightPx: number; color: string; track: string; position: string };
  endCard: { durationSec: number; cta: string; sub: string; showLogo: boolean };
  transitions: { fadeInSec: number; fadeOutSec: number; audioFadeOutSec: number };
  transcription: Record<string, unknown>;
};

export type CaptionToken = { text: string; fromMs: number; toMs: number; keyword: boolean };
export type CaptionPage = { startMs: number; endMs: number; tokens: CaptionToken[] };
export type ZoomEvent = { atSec: number; scale: number };
export type Callout = { atSec: number; durationSec: number; text: string };

export type ReelProps = {
  videoFile: string;
  videoDurationSec: number;
  faceFrac: number[];
  style: StyleConfig;
  pages: CaptionPage[];
  zooms: ZoomEvent[];
  callouts: Callout[];
  hook: { text: string; accentWord: string };
};
